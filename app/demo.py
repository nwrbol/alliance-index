"""Демо-режим: проигрывает data/demo_news.csv по датам и загружает историю показателей. Данные помечены как демо.
Новости ставятся в очередь оценки: всё, что уже есть в кэше ответов модели (data/llm_cache.jsonl), оценивается мгновенно без сервера;
остальное оценит фоновая очередь, как только модель ответит (на CPU — десятки секунд на новость)."""
import csv
from datetime import date, timedelta

from . import assessment, config, db, digest, index, indicators, live, pipeline, scoring_queue

csv.field_size_limit(10**9)


def load(scorer, force: bool = False) -> dict:
    cfg = config.load()["demo"]
    c = config.load()["llm_core"]
    version = f"{c['model_file']}|{c['prompt_version']}"      # демо оценено другой моделью или подсказкой (в том числе прежней системой) — перезагружаем
    if not force:
        with db.session() as con:
            loaded = db.get_meta(con, "demo_loaded") == "1" and db.get_meta(con, "demo_scored_with") == version
        if loaded:
            scoring_queue.drain_cached(scorer)   # то, что успело попасть в кэш ответов, оценивается сразу
            with db.session() as con:
                index.rebuild(con, cfg["start"], cfg["end"])  # веса/масштаб могли измениться в config.yaml
                seed_journal(con)
                digest.write_files(con)
            return {"skipped": True}
    with db.session() as con:
        con.executescript("DELETE FROM contributions; DELETE FROM index_history; DELETE FROM indicators; "
                          "DELETE FROM prompt_examples; DELETE FROM scores; DELETE FROM news;")
        rows = [r for r in csv.DictReader(open(config.path("demo_news"), encoding="utf-8"))
                if cfg["start"] <= r["date"] <= cfg["end"]]
        rows.sort(key=lambda r: r["date"])
        n = 0
        for r in rows:
            out = pipeline.ingest(con, {"title": r["title"], "text": r["text"], "source": r["source"], "url": r["url"],
                                        "published_at": r["date"], "lang": r.get("lang")}, is_demo=1)
            n += 1 if out else 0
        assessment.relink(con)   # ручные правки переживают перезагрузку демо: привязка к новостям по ссылке
    scored = scoring_queue.drain_cached(scorer)
    with db.session() as con:
        indicators.load_seed(con, upto=cfg["end"])
        days = index.rebuild(con, cfg["start"], cfg["end"])
        seed_journal(con)
        db.set_meta(con, "demo_loaded", "1")
        db.set_meta(con, "demo_scored_with", version)
        db.set_meta(con, "as_of", cfg["end"])
        digest.write_files(con)
    return {"news": n, "days": days, "scored_from_cache": scored}


def seed_journal(con, indicator_days: int = 60) -> dict:
    """Тестовые данные журнала для демо-режима (живого сбора нет): «Материалы» — по строке на каждую демо-новость со статусом и оценкой,
    «Показатели» — запросы значений за последние indicator_days дней из data/indicators_seed.csv. Пересобираются при каждой загрузке демо."""
    cfg = config.load()
    end = date.fromisoformat(cfg["demo"]["end"])
    groups = {s["name"].lower(): s["group"] for s in live.sources() if live.is_news(s)}
    con.execute("DELETE FROM fetch_items")
    con.execute("DELETE FROM indicator_runs")
    n = 0
    for r in con.execute("SELECT n.id, n.source, n.url, n.title, n.published_at, n.dup_of, n.score_status, s.relevant, s.impact "
                         "FROM news n LEFT JOIN scores s ON s.news_id=n.id ORDER BY n.published_at, n.id").fetchall():
        status = ("duplicate" if r["dup_of"] else "queued" if r["score_status"] == "queued" else "model_error" if r["score_status"] == "model_error"
                  else "scored" if r["relevant"] else "not_relevant")
        collected = f"{r['published_at'][:10]}T{8 + r['id'] % 10:02d}:{(r['id'] * 7) % 60:02d}:00"
        con.execute("INSERT INTO fetch_items(collected_at,published_at,source_name,source_group,url,title,status,news_id,dup_of,relevant,impact,note) "
                    "VALUES(?,?,?,?,?,?,?,?,?,?,?,'')",
                    (collected, r["published_at"][:10], r["source"], groups.get((r["source"] or "").lower(), "Новости КР"), r["url"], r["title"], status,
                     r["id"], r["dup_of"], r["relevant"], r["impact"]))
        n += 1
    srcs = {s["indicator"]: s for s in live.sources() if s.get("indicator")}
    units = cfg["indicators"]["units"]
    since = (end - timedelta(days=indicator_days)).isoformat()
    m = 0
    for r in con.execute("SELECT name, ts, value FROM indicators WHERE ts>=? AND ts<=? ORDER BY ts, name", (since, end.isoformat() + "T99")).fetchall():
        src = srcs.get(r["name"], {"name": r["name"], "url": "", "type": "api"})
        manual = src.get("type") == "csv"
        con.execute("INSERT INTO indicator_runs(ts,indicator,source_name,request_url,status,value,unit,value_date,error_message) VALUES(?,?,?,?,?,?,?,?,?)",
                    (f"{r['ts'][:10]}T09:00:00", r["name"], src["name"], src["url"], "manual" if manual else "ok", r["value"], units.get(r["name"], ""),
                     r["ts"][:10], "ручной ввод" if manual else ""))
        m += 1
    return {"items": n, "indicator_runs": m}
