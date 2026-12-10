"""Приём новостей: адрес → дубли → отсев явного шума → экстренный флаг → очередь на оценку моделью.
Саму оценку делает фоновая очередь (scoring_queue.py): сбор и сайт не ждут модель.
Используется сборщиками, демо-режимом; запись оценки — save_score."""
import json
from datetime import datetime, timedelta

from . import assessment, config, dedup, prefilter
from .llm_core import emergency_flag, flat
from .preprocess import clean_text, detect_lang, norm_url


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def save_score(con, news_id: int, res: dict) -> None:
    """Записывает оценку, примеры из эталона и метаданные модели; новость получает статус scored."""
    f = flat(res)
    llm = res.get("llm") or {}
    prev = con.execute("SELECT * FROM scores WHERE news_id=?", (news_id,)).fetchone()
    old = assessment.snapshot(prev) if prev else None   # ручная правка лежит в другой таблице и переоценкой не затрагивается
    con.execute("DELETE FROM scores WHERE news_id=?", (news_id,))
    con.execute(
        "INSERT INTO scores(news_id,relevant,impact,tone,cat_econ,cat_polit,cat_social,cat_tech,cat_nature,main_category,"
        "departments,explanation,confidence,needs_review,method,scored_at,details,llm_model,llm_build,llm_latency_ms,llm_raw,"
        "prompt_version,llm_status,departments_detail) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (news_id, f["relevant"], f["impact"], f["tone"], f["cat_econ"], f["cat_polit"], f["cat_social"], f["cat_tech"],
         f["cat_nature"], f["main_category"], f["departments"], f["explanation"], f["confidence"], f["needs_review"],
         f["method"], now_iso(), json.dumps(res["details"], ensure_ascii=False), llm.get("model"), llm.get("build"),
         llm.get("latency_ms"), llm.get("raw"), llm.get("prompt_version"), llm.get("status"),
         json.dumps(res.get("departments_detail", []), ensure_ascii=False)))
    con.execute("DELETE FROM prompt_examples WHERE news_id=?", (news_id,))
    con.executemany("INSERT INTO prompt_examples(news_id,ref_id,bm25_score,rank,source) VALUES(?,?,?,?,?)",
                    [(news_id, e["ref_id"], e["bm25"], e["rank"], e.get("source", "bm25")) for e in res.get("examples", [])])
    con.execute("UPDATE news SET score_status='scored', queue_error='' WHERE id=?", (news_id,))
    assessment.on_model_rescore(con, news_id, old, con.execute("SELECT * FROM scores WHERE news_id=?", (news_id,)).fetchone())


def noise_result(reason: str) -> dict:
    """Оценка для явного шума, отсеянного до модели: не касается, все нули."""
    return {"relevant": 0, "impact": 0, "tone": "neutral", "cats": {c: 0 for c in ("econ", "polit", "social", "tech", "nature")},
            "main_category": "", "departments": "", "method": "prefilter", "confidence": "high", "needs_review": 0,
            "explanation": f"0. Не касается компании: {reason}. Модель не запускалась.",
            "details": {"review_reasons": [], "prefilter": reason, "rules": {"applied": None}}, "examples": [], "llm": {}}


def find_duplicate(con, title: str, text: str, published_at: str):
    """Дубль: заголовок похож не меньше title_ratio % или тексты близки по шинглам; за последние дни (window_days)."""
    cfg = config.load()["dedup"]
    d = datetime.fromisoformat(published_at[:10])
    lo = (d - timedelta(days=cfg["window_days"])).date().isoformat()
    hi = (d + timedelta(days=cfg["window_days"])).date().isoformat() + "T99"
    for r in con.execute("SELECT id,title,text FROM news WHERE published_at>=? AND published_at<=? AND dup_of IS NULL", (lo, hi)):
        if dedup.compare(title, text, r["title"], r["text"])["duplicate"]:
            return r["id"]
    return None


def ingest(con, item: dict, is_demo: int = 0) -> dict | None:
    """item: title, text, source, url, published_at. Возвращает {news_id, dup, score, status} или None, если адрес уже есть.
    score — оценка, если новость оценена сразу (отсев шума); иначе None, новость стоит в очереди (status = queued)."""
    url = norm_url(item.get("url") or "")
    if url and con.execute("SELECT 1 FROM news WHERE url=?", (url,)).fetchone():
        return None
    title, text = clean_text(item.get("title", "")), item.get("text", "") or ""
    pub = item.get("published_at") or datetime.now().date().isoformat()
    dup = find_duplicate(con, title, text, pub)
    lang = item.get("lang") or detect_lang(title + " " + text)
    pf = None if dup else prefilter.check(title, text, url)
    emerg = ""
    if not dup and not pf:
        flag = emergency_flag(title, text)
        emerg = json.dumps(flag, ensure_ascii=False) if flag else ""
    cur = con.execute("INSERT INTO news(source,url,title,text,lang,published_at,collected_at,dup_of,is_demo,score_status,queued_at,emergency) "
                      "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                      (item.get("source", ""), url or f"nourl:{now_iso()}:{title[:30]}", title, text, lang, pub, now_iso(),
                       dup, is_demo, "scored" if dup else "queued", now_iso(), emerg))
    nid = cur.lastrowid
    if dup:  # то же событие: увеличиваем счётчик источников оригинала; оценка оригинала не меняется
        con.execute("UPDATE news SET src_count=src_count+1 WHERE id=?", (dup,))
        return {"news_id": nid, "dup": dup, "score": None, "status": "duplicate"}
    if pf:
        res = noise_result(pf["reason"])
        save_score(con, nid, res)
        return {"news_id": nid, "dup": None, "score": res, "status": "scored"}
    return {"news_id": nid, "dup": None, "score": None, "status": "queued"}
