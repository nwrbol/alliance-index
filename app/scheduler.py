"""Планировщик: отдельная задача на каждый включённый источник со своим интервалом (APScheduler, max_instances=1, coalesce=True).
Сбой одного источника не влияет на остальные. В demo-режиме задач нет."""
from datetime import datetime, timedelta

from apscheduler.schedulers.background import BackgroundScheduler

from . import config, live

_scheduler: BackgroundScheduler | None = None
JOB_PREFIX = "src:"


def job_id(src: dict) -> str:
    return JOB_PREFIX + src["name"]


def build(scorer=None) -> BackgroundScheduler:
    """Собирает планировщик (ещё не запущен): по задаче на каждый включённый источник, интервал — из config.yaml."""
    cfg = config.load()
    sch = BackgroundScheduler(daemon=True)
    if cfg["mode"] == "live":
        collector = live.Collector()   # оценку делает фоновая очередь (scoring_queue), сбор модель не ждёт
        stagger = cfg["scheduler"]["stagger_seconds"]
        t = datetime.now() + timedelta(seconds=3)
        for i, src in enumerate(live.sources(only_enabled=True)):
            sch.add_job(collector.run, "interval", minutes=src["interval_minutes"], args=[src], id=job_id(src),
                        max_instances=1, coalesce=True, misfire_grace_time=300,
                        next_run_time=t + timedelta(seconds=i * stagger))
    return sch


def start(scorer=None) -> BackgroundScheduler:
    global _scheduler
    if config.load()["mode"] == "live":
        live.mark_interrupted()
        live.log_disabled_sources()
    _scheduler = build(scorer)
    _scheduler.start()
    return _scheduler


def next_run(src: dict) -> str | None:
    """Когда источник будет запущен в следующий раз (None — не запланирован)."""
    if _scheduler is None:
        return None
    job = _scheduler.get_job(job_id(src))
    return job.next_run_time.replace(tzinfo=None).isoformat(timespec="seconds") if job and job.next_run_time else None
