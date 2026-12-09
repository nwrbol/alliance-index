"""Демо-режим: проигрывает data/demo_news.csv по датам и загружает историю показателей. Данные помечены как демо.
Новости ставятся в очередь оценки: всё, что уже есть в кэше ответов модели (data/llm_cache.jsonl), оценивается мгновенно без сервера;
остальное оценит фоновая очередь, как только модель ответит (на CPU — десятки секунд на новость)."""
import csv

from . import config, db, digest, index, indicators, pipeline, scoring_queue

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
    scored = scoring_queue.drain_cached(scorer)
    with db.session() as con:
        indicators.load_seed(con, upto=cfg["end"])
        days = index.rebuild(con, cfg["start"], cfg["end"])
        db.set_meta(con, "demo_loaded", "1")
        db.set_meta(con, "demo_scored_with", version)
        db.set_meta(con, "as_of", cfg["end"])
        digest.write_files(con)
    return {"news": n, "days": days, "scored_from_cache": scored}
