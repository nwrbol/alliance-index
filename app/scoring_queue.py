"""Фоновая очередь оценки: один поток, одна новость за раз. Сбор и сайт модель не ждут.
queued → scored. Модель недоступна — новость остаётся в очереди и обрабатывается, как только сервер снова отвечает.
Невалидный ответ модели несколько раз подряд — статус model_error (текст ошибки виден в журнале).
Неоценённые новости в индекс не входят: индекс считается только по оценённым событиям."""
import json
import threading
import time

from . import config, db, digest, index, live, pipeline
from .llm_client import ModelBadOutput, ModelUnavailable

_state = {"available": None, "last_error": "", "last_ok": None}


# ----------------------------------------------------------------------------- состояние
def stats(con) -> dict:
    q = con.execute("SELECT COUNT(*) FROM news WHERE score_status='queued' AND dup_of IS NULL").fetchone()[0]
    err = con.execute("SELECT COUNT(*) FROM news WHERE score_status='model_error' AND dup_of IS NULL").fetchone()[0]
    crit = con.execute("SELECT COUNT(*) FROM news WHERE score_status='queued' AND dup_of IS NULL AND emergency!=''").fetchone()[0]
    return {"queued": q, "model_errors": err, "queued_critical": crit}


def model_state() -> dict:
    return dict(_state)


def pending_critical(con, today: str, limit: int = 20) -> list[dict]:
    """Экстренный флаг без модели: маркеры критического события есть, оценки ещё нет. Число влияния не выдумываем."""
    out = []
    for r in con.execute("SELECT id,title,source,url,published_at,is_demo,emergency FROM news WHERE score_status='queued' AND dup_of IS NULL "
                         "AND emergency!='' AND published_at<=? ORDER BY published_at DESC LIMIT ?", (today + "T99", limit)):
        d = dict(r)
        d["emergency"] = json.loads(d["emergency"] or "{}")
        out.append(d)
    return out


# ----------------------------------------------------------------------------- обработка
def _next(con, only_ids=None):
    max_attempts = config.load()["llm_core"]["queue"]["max_attempts"]
    return con.execute("SELECT * FROM news WHERE score_status='queued' AND dup_of IS NULL AND attempts<? "
                       "ORDER BY (emergency!='') DESC, published_at DESC, id LIMIT 1", (max_attempts,)).fetchone()


def refresh() -> None:
    """После новых оценок: индекс и дайджест (в демо — по всему окну демо)."""
    cfg = config.load()
    with live.WRITE_LOCK, db.session() as con:
        if cfg["mode"] == "demo":
            d = cfg["demo"]
            index.rebuild(con, d["start"], d["end"])
            digest.write_files(con)
        else:
            res = index.compute(con, time.strftime("%Y-%m-%d"))
            index.save(con, res)
            digest.write_files(con)
            db.set_meta(con, "last_index_update", pipeline.now_iso())


def process_one(scorer, cached_only: bool = False) -> str:
    """Оценивает одну новость из очереди. Возвращает: scored | empty | unavailable | error | skipped."""
    with live.WRITE_LOCK, db.session() as con:
        row = _next(con)
        if not row:
            return "empty"
        row = dict(row)
    if cached_only and not scorer.is_cached(row["title"], row["text"], row["source"], row["published_at"],
                                            exclude_urls={row["url"]} if row["is_demo"] else ()):
        return "skipped"
    try:   # модель считает вне блокировки БД: сбор и сайт не ждут
        res = scorer.score(row["title"], row["text"], row["source"], row["url"], row["published_at"],
                           exclude_urls={row["url"]} if row["is_demo"] else ())
    except ModelUnavailable as e:
        _state.update(available=False, last_error=str(e))
        return "unavailable"
    except ModelBadOutput as e:
        _state.update(available=True)
        max_attempts = config.load()["llm_core"]["queue"]["max_attempts"]
        with live.WRITE_LOCK, db.session() as con:
            att = row["attempts"] + 1
            status = "model_error" if att >= max_attempts else "queued"
            con.execute("UPDATE news SET attempts=?, queue_error=?, score_status=? WHERE id=?", (att, str(e)[:500], status, row["id"]))
            if status == "model_error":
                con.execute("UPDATE fetch_items SET status='model_error', note=? WHERE news_id=? AND status='queued'", (str(e)[:300], row["id"]))
        return "error"
    _state.update(available=True, last_ok=pipeline.now_iso(), last_error="")
    with live.WRITE_LOCK, db.session() as con:
        pipeline.save_score(con, row["id"], res)
        con.execute("UPDATE fetch_items SET status=?, relevant=?, impact=? WHERE news_id=? AND status IN ('queued','model_error')",
                    ("scored" if res["relevant"] else "not_relevant", res["relevant"], res["impact"], row["id"]))
    return "scored"


def drain_cached(scorer, limit: int = 100000) -> int:
    """Оценивает всё, что уже есть в кэше ответов (мгновенно, без сервера модели). Остальное остаётся в очереди."""
    n = 0
    while n < limit:
        r = process_one(scorer, cached_only=True)
        if r != "scored":
            break
        n += 1
    return n


def process_all(scorer, max_items: int | None = None) -> int:
    """Синхронно обрабатывает очередь (для CLI и тестов): до пустой очереди или недоступности модели."""
    n = 0
    while max_items is None or n < max_items:
        r = process_one(scorer)
        if r in ("empty", "unavailable"):
            break
        n += 1 if r == "scored" else 0
    return n


# ----------------------------------------------------------------------------- фоновый поток
class Worker(threading.Thread):
    def __init__(self, scorer):
        super().__init__(daemon=True, name="scoring-queue")
        self.scorer, self.stop_flag = scorer, threading.Event()

    def run(self):
        poll = config.load()["llm_core"]["queue"]["poll_seconds"]
        since_refresh = 0
        while not self.stop_flag.is_set():
            try:
                r = process_one(self.scorer)
            except Exception as e:   # сбой одной новости не должен останавливать очередь
                _state["last_error"] = f"{type(e).__name__}: {str(e)[:160]}"
                r = "error"
            if r == "scored":
                since_refresh += 1
                if since_refresh >= 5:
                    since_refresh = 0
                    self._refresh()
                continue
            if since_refresh:     # очередь опустела или модель ушла: показываем, что успели
                since_refresh = 0
                self._refresh()
            self.stop_flag.wait(poll if r in ("empty", "error") else max(poll, 10))

    @staticmethod
    def _refresh():
        try:
            refresh()
        except Exception:
            pass


_worker: Worker | None = None


def start(scorer) -> Worker:
    global _worker
    if _worker is None or not _worker.is_alive():
        _worker = Worker(scorer)
        _worker.start()
    return _worker


def stop() -> None:
    if _worker:
        _worker.stop_flag.set()
