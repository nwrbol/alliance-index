"""Демо-режим: проигрывает data/demo_news.csv по датам и загружает историю показателей. Данные помечены как демо."""
import csv

from . import config, db, digest, index, indicators, pipeline
from .scorer import Scorer

csv.field_size_limit(10**9)


def load(scorer: Scorer, force: bool = False) -> dict:
    cfg = config.load()["demo"]
    with db.session() as con:
        if not force and db.get_meta(con, "demo_loaded") == "1":
            index.rebuild(con, cfg["start"], cfg["end"])  # веса/масштаб могли измениться в config.yaml
            digest.write_files(con)
            return {"skipped": True}
        con.executescript("DELETE FROM contributions; DELETE FROM index_history; DELETE FROM indicators; "
                          "DELETE FROM neighbors; DELETE FROM scores; DELETE FROM news;")
        rows = [r for r in csv.DictReader(open(config.path("demo_news"), encoding="utf-8"))
                if cfg["start"] <= r["date"] <= cfg["end"]]
        rows.sort(key=lambda r: r["date"])
        n = 0
        for r in rows:  # leave-one-out: новость не должна находить саму себя в эталоне
            out = pipeline.ingest(con, scorer, {"title": r["title"], "text": r["text"], "source": r["source"], "url": r["url"],
                                                "published_at": r["date"], "lang": r.get("lang")}, is_demo=1, loo=True)
            n += 1 if out else 0
        indicators.load_seed(con, upto=cfg["end"])
        days = index.rebuild(con, cfg["start"], cfg["end"])
        db.set_meta(con, "demo_loaded", "1")
        db.set_meta(con, "as_of", cfg["end"])
        digest.write_files(con)
        return {"news": n, "days": days}
