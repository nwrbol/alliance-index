"""Приём новостей: дубли → вектор → оценка → запись в БД. Используется сборщиками, демо и страницей /check."""
import json
from datetime import datetime, timedelta

import numpy as np

from . import config, embedder
from .preprocess import model_text, detect_lang, norm_url, is_duplicate, clean_text
from .scorer import Scorer, flat


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def save_score(con, news_id: int, res: dict) -> None:
    f = flat(res)
    con.execute("DELETE FROM scores WHERE news_id=?", (news_id,))
    con.execute(
        "INSERT INTO scores(news_id,relevant,impact,tone,cat_econ,cat_polit,cat_social,cat_tech,cat_nature,main_category,"
        "departments,explanation,confidence,needs_review,method,scored_at,details) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (news_id, f["relevant"], f["impact"], f["tone"], f["cat_econ"], f["cat_polit"], f["cat_social"], f["cat_tech"],
         f["cat_nature"], f["main_category"], f["departments"], f["explanation"], f["confidence"], f["needs_review"],
         f["method"], now_iso(), json.dumps(res["details"], ensure_ascii=False)))
    con.execute("DELETE FROM neighbors WHERE news_id=?", (news_id,))
    con.executemany("INSERT INTO neighbors(news_id,ref_id,similarity,rank) VALUES(?,?,?,?)",
                    [(news_id, n["ref_id"], n["similarity"], n["rank"]) for n in res["neighbors"]])


def find_duplicate(con, title: str, published_at: str, vec: np.ndarray):
    """Дубль: заголовок похож ≥ 90 % или вектор почти совпадает (перевод той же новости), в пределах нескольких дней."""
    cfg = config.load()["dedupe"]
    d = datetime.fromisoformat(published_at[:10])
    lo = (d - timedelta(days=cfg["window_days"])).date().isoformat()
    hi = (d + timedelta(days=cfg["window_days"])).date().isoformat() + "T99"
    for r in con.execute("SELECT id,title,vec,dup_of FROM news WHERE published_at>=? AND published_at<=? AND dup_of IS NULL",
                         (lo, hi)):
        if is_duplicate(title, r["title"], cfg["title_ratio"]):
            return r["id"]
        if r["vec"] is not None and float(np.frombuffer(r["vec"], dtype="float32") @ vec) >= cfg["embed_similarity"]:
            return r["id"]
    return None


def ingest(con, scorer: Scorer, item: dict, is_demo: int = 0, loo: bool = False) -> dict | None:
    """item: title, text, source, url, published_at. Возвращает {news_id, dup, score} или None, если URL уже есть."""
    url = norm_url(item.get("url") or "")
    if url and con.execute("SELECT 1 FROM news WHERE url=?", (url,)).fetchone():
        return None
    title, text = clean_text(item.get("title", "")), item.get("text", "") or ""
    pub = item.get("published_at") or datetime.now().date().isoformat()
    vec = embedder.embed(model_text(title, text))[0]
    dup = find_duplicate(con, title, pub, vec)
    lang = item.get("lang") or detect_lang(title + " " + text)
    cur = con.execute("INSERT INTO news(source,url,title,text,lang,published_at,collected_at,dup_of,is_demo,vec) VALUES(?,?,?,?,?,?,?,?,?,?)",
                      (item.get("source", ""), url or f"nourl:{now_iso()}:{title[:30]}", title, text, lang, pub, now_iso(),
                       dup, is_demo, vec.tobytes()))
    nid = cur.lastrowid
    if dup:  # то же событие: увеличиваем счётчик источников и пересчитываем оценку оригинала (модификатор источников)
        con.execute("UPDATE news SET src_count=src_count+1 WHERE id=?", (dup,))
        o = con.execute("SELECT * FROM news WHERE id=?", (dup,)).fetchone()
        res = scorer.score(o["title"], o["text"], o["source"], o["url"], o["published_at"], extra_sources=o["src_count"] - 1,
                           exclude_urls={o["url"]} if loo else ())
        save_score(con, dup, res)
        return {"news_id": nid, "dup": dup, "score": res}
    res = scorer.score(title, text, item.get("source", ""), url, pub, extra_sources=0, qvec=vec,
                       exclude_urls={url} if loo else ())
    save_score(con, nid, res)
    return {"news_id": nid, "dup": None, "score": res}
