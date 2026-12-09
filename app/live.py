"""Живой сбор: источник из config.yaml → список материалов → отсев → полный текст → дубли → оценка → журнал.
Каждый запуск источника записывается в fetch_runs, каждый материал — в fetch_items, каждый показатель — в indicator_runs.
Сеть работает вне блокировки БД; запись и оценка — под WRITE_LOCK (SQLite пишет по одному, модель считает по одной новости)."""
import csv
import json
import re
import threading
import time
from datetime import date, datetime, timezone

import feedparser
from bs4 import BeautifulSoup
from urllib.parse import urljoin

from . import config, db, digest, index, indicators, pipeline
from .collectors import common
from .preprocess import clean_text, norm_url

WRITE_LOCK = threading.RLock()
csv.field_size_limit(10**9)

# ---------------------------------------------------------------- конфиг и справочники
def sources(only_enabled: bool = False) -> list[dict]:
    out = []
    for s in config.load().get("sources", []):
        s = dict(s)
        s.setdefault("enabled", True)
        s.setdefault("interval_minutes", 60)
        if s["enabled"] or not only_enabled:
            out.append(s)
    return out


def is_news(src: dict) -> bool:
    return src["type"] in ("rss", "list_page")


_ref_cache: dict = {}


def reference_last_date() -> str:
    """Последняя дата в эталоне (или явное значение live.reference_last_date). Всё, что не новее, живой сбор не оценивает."""
    fixed = config.load()["live"].get("reference_last_date")
    if fixed:
        return str(fixed)[:10]
    if "last" not in _ref_cache:
        p = config.path("reference")
        dates = [r["date"][:10] for r in csv.DictReader(open(p, encoding="utf-8")) if r.get("date")]
        _ref_cache["last"] = max(dates) if dates else "1970-01-01"
    return _ref_cache["last"]


def reference_urls() -> set[str]:
    if "urls" not in _ref_cache:
        urls = set()
        for key in ("reference", "test"):
            p = config.path(key)
            if p.exists():
                urls |= {norm_url(r["url"]) for r in csv.DictReader(open(p, encoding="utf-8")) if r.get("url")}
        _ref_cache["urls"] = urls
    return _ref_cache["urls"]


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


# ---------------------------------------------------------------- разбор списков материалов
def _strip_html(s: str) -> str:
    return clean_text(BeautifulSoup(s or "", "lxml").get_text(" ", strip=True))


def parse_rss(text: str) -> list[dict]:
    feed = feedparser.parse(text)
    out = []
    for e in feed.entries:
        pub, pub_time = "", ""
        for key in ("published_parsed", "updated_parsed"):
            if getattr(e, key, None):
                t = getattr(e, key)   # feedparser отдаёт UTC
                dt = datetime(*t[:6], tzinfo=timezone.utc)
                pub_time = common.to_local_iso(dt)   # время в Бишкеке
                pub = pub_time[:10]
                break
        link = e.get("link", "")
        if link:
            out.append({"url": link, "title": clean_text(e.get("title", "")), "summary": _strip_html(e.get("summary", "")),
                        "published_at": pub, "published_time": pub_time})
    return out


def parse_list_page(html: str, base_url: str, selector: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out, seen = [], set()
    base = norm_url(base_url)
    for a in soup.select(selector):
        href = urljoin(base_url, a.get("href", "").strip())
        if not href.startswith("http") or "#" in href or "?" in href or norm_url(href) == base or href.rstrip("/").endswith("/news"):
            continue
        key = norm_url(href)
        if key in seen:
            continue
        seen.add(key)
        title = clean_text(a.get_text(" ", strip=True))
        out.append({"url": href, "title": title if len(title) > 8 else "", "summary": "", "published_at": "", "published_time": ""})
    return out


def keyword_ok(src: dict, *texts: str) -> bool:
    kws = src.get("keywords") or []
    if not kws:
        return True
    low = " ".join(texts).lower()
    return any(re.search(k, low, re.I) for k in kws)


# ---------------------------------------------------------------- журнал
def _seen_urls(con, urls: list[str]) -> set[str]:
    """Какие из адресов уже известны: в таблице новостей, в журнале или в эталоне."""
    known = set(u for u in urls if u in reference_urls())
    for chunk in (urls[i:i + 400] for i in range(0, len(urls), 400)):
        q = ",".join("?" * len(chunk))
        known |= {r[0] for r in con.execute(f"SELECT url FROM news WHERE url IN ({q})", chunk)}
        known |= {r[0] for r in con.execute(f"SELECT url FROM fetch_items WHERE url IN ({q})", chunk)}
    return known


def log_item(con, run_id, src, status, url, title="", published_at="", news_id=None, dup_of=None, relevant=None, impact=None, note="",
             published_time=""):
    con.execute("INSERT INTO fetch_items(run_id,collected_at,published_at,published_time,source_name,source_group,url,title,status,news_id,dup_of,relevant,impact,note) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (run_id, now_iso(), published_at, published_time or "", src["name"], src["group"], url, title, status, news_id, dup_of, relevant, impact, note))


def start_run(src: dict) -> int:
    with WRITE_LOCK, db.session() as con:
        cur = con.execute("INSERT INTO fetch_runs(started_at,source_name,source_group,request_url,status) VALUES(?,?,?,?,?)",
                          (now_iso(), src["name"], src["group"], src["url"], "running"))
        return cur.lastrowid


def finish_run(run_id: int, status: str, t0: float, **kw) -> None:
    cols = {"http_code": None, "items_found": 0, "items_new": 0, "items_duplicate": 0, "items_relevant": 0, "error_message": ""}
    cols.update(kw)
    with WRITE_LOCK, db.session() as con:
        con.execute("UPDATE fetch_runs SET finished_at=?, status=?, http_code=?, items_found=?, items_new=?, items_duplicate=?, "
                    "items_relevant=?, duration_ms=?, error_message=? WHERE id=?",
                    (now_iso(), status, cols["http_code"], cols["items_found"], cols["items_new"], cols["items_duplicate"],
                     cols["items_relevant"], int((time.time() - t0) * 1000), cols["error_message"], run_id))


def log_disabled_sources() -> None:
    """Выключенные источники видны в журнале со статусом «выключен» (или «нет доступа») и причиной. Запись обновляется только при смене причины."""
    with WRITE_LOCK, db.session() as con:
        for src in sources():
            if src["enabled"]:
                continue
            note = src.get("note", "причина не указана")
            status = "no_access" if note.lower().startswith("нет доступа") else "disabled"
            last = con.execute("SELECT status,error_message FROM fetch_runs WHERE source_name=? ORDER BY id DESC LIMIT 1", (src["name"],)).fetchone()
            if last and last["status"] == status and last["error_message"] == note:
                continue
            con.execute("INSERT INTO fetch_runs(started_at,finished_at,source_name,source_group,request_url,status,error_message,duration_ms) "
                        "VALUES(?,?,?,?,?,?,?,0)", (now_iso(), now_iso(), src["name"], src["group"], src["url"], status, note))


def mark_interrupted() -> None:
    """Запуски, оборванные остановкой сервера, помечаем ошибкой (иначе они навсегда «выполняются»)."""
    with WRITE_LOCK, db.session() as con:
        con.execute("UPDATE fetch_runs SET status='error', finished_at=?, error_message='прервано остановкой сервера' WHERE status='running'", (now_iso(),))


def refresh_index() -> float:
    """После новых оценённых событий или показателей: индекс и дайджест."""
    with WRITE_LOCK, db.session() as con:
        res = index.compute(con, date.today().isoformat())
        index.save(con, res)
        digest.write_files(con)
        db.set_meta(con, "last_index_update", now_iso())
        return res["value"]


# ---------------------------------------------------------------- сбор новостей
class Collector:
    """Сбор: скачивает, отсеивает, склеивает дубли и ставит новости в очередь на оценку. Саму оценку делает scoring_queue (фоном)."""

    def __init__(self, fetcher=common.fetch):
        self.fetch = fetcher

    # --- один источник новостей
    def run_news(self, src: dict) -> dict:
        t0 = time.time()
        run_id = start_run(src)
        stats = {"found": 0, "new": 0, "dup": 0, "relevant": 0, "failed": 0, "processed": 0}
        try:
            f = self.fetch(src["url"])
            if f.status != "ok":
                finish_run(run_id, f.status, t0, http_code=f.http_code, error_message=f.error)
                return {"source": src["name"], "status": f.status, "error": f.error}
            cands = parse_rss(f.text) if src["type"] == "rss" else parse_list_page(f.text, f.url, src["link_selector"])
            for c in cands:
                c["key"] = norm_url(c["url"])
            stats["found"] = len(cands)
            if not cands:
                finish_run(run_id, "partial", t0, http_code=f.http_code, error_message="в ленте не найдено материалов (структура страницы могла измениться)")
                return {"source": src["name"], "status": "partial", "error": "пусто"}
            with db.session() as con:
                known = _seen_urls(con, [c["key"] for c in cands])
            # известные адреса: из эталона один раз пишем в журнал «уже было»; повторные показы ленты не плодят строк
            fresh = []
            for c in cands:
                if c["key"] in known:
                    if c["key"] in reference_urls():
                        with WRITE_LOCK, db.session() as con:
                            if not con.execute("SELECT 1 FROM fetch_items WHERE url=?", (c["key"],)).fetchone():
                                log_item(con, run_id, src, "already_seen", c["key"], c["title"], c["published_at"], note="адрес уже есть в эталоне",
                                         published_time=c.get("published_time", ""))
                else:
                    fresh.append(c)
            limit = config.load()["live"]["max_per_source"]
            prepared = []
            for c in fresh[:limit]:
                prepared.append(self._prepare(src, c))
            with WRITE_LOCK, db.session() as con:
                for p in prepared:
                    self._store(con, run_id, src, p, stats)
            stats["processed"] = len(prepared)
        except Exception as e:  # сбой одного источника не должен влиять на остальные
            finish_run(run_id, "error", t0, items_found=stats["found"], items_new=stats["new"], items_duplicate=stats["dup"],
                       items_relevant=stats["relevant"], error_message=f"{type(e).__name__}: {str(e)[:200]}")
            return {"source": src["name"], "status": "error", "error": str(e)}
        status = "partial" if stats["failed"] and stats["failed"] < max(stats["processed"], 1) else ("error" if stats["processed"] and stats["failed"] == stats["processed"] else "ok")
        finish_run(run_id, status, t0, http_code=200, items_found=stats["found"], items_new=stats["new"], items_duplicate=stats["dup"],
                   items_relevant=stats["relevant"],
                   error_message=f"не удалось извлечь текст у {stats['failed']} из {stats['processed']}" if stats["failed"] else "")
        if stats["new"]:
            with WRITE_LOCK, db.session() as con:
                db.set_meta(con, "last_collect", now_iso())
        return {"source": src["name"], "status": status, **stats}

    # --- сеть: полный текст статьи (вне блокировки БД)
    def _prepare(self, src: dict, c: dict) -> dict:
        p = {"cand": c, "status": None, "note": ""}
        ref_last = reference_last_date()
        if c["published_at"] and c["published_at"] <= ref_last:   # дата из ленты уже говорит, что это старьё: статью не качаем
            p["status"] = "older_than_reference"
            return p
        a = self.fetch(c["url"])
        if a.status != "ok":
            p.update(status="extract_failed", note={"robots_denied": "robots.txt запрещает статью"}.get(a.status, a.error))
            return p
        title, text, pub = common_extract(a.text, c["url"])
        ptime = common.extract_published_time(a.text) or c.get("published_time", "")
        p["ptime"] = ptime
        if len(text) < 80:
            p.update(status="extract_failed", note="из страницы не удалось извлечь текст статьи")
            return p
        date_note = ""
        if ptime:
            pub = ptime[:10]
        if not pub:
            pub = c["published_at"]
        if not pub:
            pub, date_note = date.today().isoformat(), "date_from_collect"   # дата сбора вместо даты публикации: так и помечается в журнале
        if pub <= ref_last:
            p.update(status="older_than_reference", pub=pub)
            return p
        title = c["title"] or title
        if not keyword_ok(src, title, c["summary"], text[:400]):
            p.update(status="not_relevant", pub=pub, title=title, note="не прошёл фильтр по ключевым словам")
            return p
        p.update(status="ready", pub=pub, title=title, text=text, note=date_note)
        return p

    # --- запись и оценка (под блокировкой)
    def _store(self, con, run_id: int, src: dict, p: dict, stats: dict) -> None:
        c = p["cand"]
        url, title = c["key"], p.get("title") or c["title"]
        pub = p.get("pub") or c["published_at"]
        ptime = p.get("ptime") or c.get("published_time", "")
        st = p["status"]
        if st in ("older_than_reference", "extract_failed", "not_relevant"):
            if st == "extract_failed":
                stats["failed"] += 1
            log_item(con, run_id, src, st, url, title, pub, relevant=0 if st == "not_relevant" else None, note=p["note"], published_time=ptime)
            return
        out = pipeline.ingest(con, {"title": title, "text": p["text"], "source": src["name"], "url": url, "published_at": pub})
        if out is None:
            log_item(con, run_id, src, "already_seen", url, title, pub, note="адрес уже есть в базе", published_time=ptime)
            return
        if out["dup"]:
            stats["dup"] += 1
            log_item(con, run_id, src, "duplicate", url, title, pub, news_id=out["news_id"], dup_of=out["dup"], note=p["note"], published_time=ptime)
            return
        stats["new"] += 1
        sc = out["score"]
        if sc is None:   # ждёт модель: оценит фоновая очередь (queued → scored)
            note = p["note"]
            em = con.execute("SELECT emergency FROM news WHERE id=?", (out["news_id"],)).fetchone()
            if em and em["emergency"]:
                note = (note + "; " if note else "") + "критично, ожидает оценки модели"
            log_item(con, run_id, src, "queued", url, title, pub, news_id=out["news_id"], note=note, published_time=ptime)
            return
        stats["relevant"] += 1 if sc["relevant"] else 0
        log_item(con, run_id, src, "scored" if sc["relevant"] else "not_relevant", url, title, pub, news_id=out["news_id"],
                 relevant=sc["relevant"], impact=sc["impact"], note=(p["note"] + "; " if p["note"] else "") + "отсеяно до модели",
                 published_time=ptime)

    # --- показатель
    def run_indicator(self, src: dict) -> dict:
        name, unit = src["indicator"], config.load()["indicators"]["units"][src["indicator"]]
        t0 = time.time()
        run_id = start_run(src)
        value, vdate, status, err = None, None, "ok", ""
        try:
            if src["type"] == "csv":
                last = indicators.read_csv_last(name)
                if not last:
                    status, err = "error", f"нет данных: файл {src['url']} не найден или пуст (ручной ввод не выполнен)"
                else:
                    vdate, value = last
                    age = (date.today() - date.fromisoformat(vdate)).days
                    status = "stale" if age > config.load()["indicators"]["stale_days"] else "manual"
                    err = "ручной ввод" + (f"; значение устарело ({age} дн.)" if status == "stale" else "")
            else:
                fn = {"gold": indicators.fetch_gold, "usdkgs": indicators.fetch_usdkgs, "weather": indicators.fetch_weather}[name]
                value, vdate = fn()
        except Exception as e:
            code = getattr(getattr(e, "response", None), "status_code", None)
            status = "no_access" if code in (401, 403, 429) else "error"
            err = f"{type(e).__name__}: {str(e)[:160]}"
        with WRITE_LOCK, db.session() as con:
            con.execute("INSERT INTO indicator_runs(ts,indicator,source_name,request_url,status,value,unit,value_date,error_message) VALUES(?,?,?,?,?,?,?,?,?)",
                        (now_iso(), name, src["name"], src["url"], status, value, unit, vdate, err))
            if value is not None:
                # дата записи значения: сегодня для живых API, для ручного ввода — его собственная дата
                indicators.upsert(con, name, vdate if src["type"] == "csv" else date.today().isoformat(), value, 0)
        run_status = {"ok": "ok", "manual": "ok", "stale": "partial", "no_access": "no_access"}.get(status, "error")
        code = 200 if value is not None else None
        finish_run(run_id, run_status, t0, http_code=code, items_found=1 if value is not None else 0, items_new=1 if value is not None else 0,
                   error_message=err)
        if value is not None:
            refresh_index()
            with WRITE_LOCK, db.session() as con:
                db.set_meta(con, "last_indicators", now_iso())
        return {"source": src["name"], "status": status, "value": value, "error": err, "ms": int((time.time() - t0) * 1000)}

    def run(self, src: dict) -> dict:
        return self.run_news(src) if is_news(src) else self.run_indicator(src)


def common_extract(html: str, url: str):
    return common.extract_article(html, url)


# ---------------------------------------------------------------- состояние для сайта
def status_summary(con) -> dict:
    """Режим, время последнего сбора, сколько источников работает, признак «нет связи»."""
    cfg = config.load()
    srcs = sources()
    enabled = [s for s in srcs if s["enabled"]]
    last = {}
    for s in enabled:
        r = con.execute("SELECT status,http_code,finished_at FROM fetch_runs WHERE source_name=? AND status!='running' ORDER BY id DESC LIMIT 1", (s["name"],)).fetchone()
        last[s["name"]] = r
    working = sum(1 for r in last.values() if r and r["status"] in ("ok", "partial"))
    ok_row = con.execute("SELECT MAX(finished_at) AS t FROM fetch_runs WHERE status IN ('ok','partial')").fetchone()
    last_ok = ok_row["t"] if ok_row else None
    # «нет связи»: последние запуски ВСЕХ включённых сетевых источников — сетевые ошибки (кода ответа нет), и таких запусков не меньше N
    net = [s["name"] for s in enabled if s["type"] != "csv"]
    offline = False
    if cfg["mode"] == "live" and net:
        latest = [last.get(n) for n in net]
        done = [r for r in latest if r]
        offline = (len(done) >= min(len(net), cfg["live"]["offline_after_failures"])
                   and all(r["status"] == "error" and r["http_code"] is None for r in done))
    return {"mode": cfg["mode"], "sources_total": len(srcs), "sources_enabled": len(enabled), "sources_working": working,
            "last_collect": db.get_meta(con, "last_collect"), "last_success": last_ok, "offline": bool(offline),
            "reference_last_date": reference_last_date()}
