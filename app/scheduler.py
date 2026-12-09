"""Цикл каждые 15 минут: сбор → оценка → показатели → индекс. В demo-режиме живой сбор не выполняется."""
import json
from datetime import datetime

from apscheduler.schedulers.background import BackgroundScheduler

from . import config, db, digest, index, indicators, pipeline
from .collectors import rss, sites

_scheduler = None


def run_cycle(scorer) -> dict:
    cfg = config.load()
    status = {"started": pipeline.now_iso(), "mode": cfg["mode"]}
    with db.session() as con:
        if cfg["mode"] == "demo":
            status["note"] = "демо-режим: живой сбор отключён"
            db.set_meta(con, "last_cycle", json.dumps(status, ensure_ascii=False))
            return status
        items, src_status = [], {}
        for mod in (rss, sites):
            try:
                it, st = mod.collect()
                items += it
                src_status.update(st)
            except Exception as e:  # падение одного типа источников не ломает цикл
                src_status[mod.__name__] = f"ошибка: {type(e).__name__}"
        new = 0
        for item in items:
            try:
                if pipeline.ingest(con, scorer, item):
                    new += 1
            except Exception as e:
                src_status.setdefault("ingest", f"ошибка: {type(e).__name__}")
        status.update(new_news=new, sources=src_status)
        try:
            status["indicators"] = indicators.refresh_live(con)
        except Exception as e:
            status["indicators"] = f"ошибка: {type(e).__name__}"
        res = index.compute(con, datetime.now().date().isoformat())
        index.save(con, res)
        status["index"] = round(res["value"], 2)
        digest.write_files(con)  # data/digest.md и data/digest.json для корпоративного дайджеста
        db.set_meta(con, "last_collect", pipeline.now_iso())
        db.set_meta(con, "last_cycle", json.dumps(status, ensure_ascii=False))
    return status


def start(scorer):
    global _scheduler
    _scheduler = BackgroundScheduler(daemon=True)
    _scheduler.add_job(lambda: run_cycle(scorer), "interval", minutes=config.load()["scheduler"]["interval_minutes"],
                       id="cycle", max_instances=1, coalesce=True)
    _scheduler.start()
    return _scheduler
