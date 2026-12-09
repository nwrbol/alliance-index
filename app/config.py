"""Загрузка config.yaml. Все веса и пороги читаются только отсюда."""
import os
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


@lru_cache(maxsize=1)
def load() -> dict:
    path = Path(os.environ.get("ALLIANCE_CONFIG", ROOT / "config.yaml"))
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def reload() -> dict:
    load.cache_clear()
    return load()


def path(key: str) -> Path:
    """Абсолютный путь из раздела paths. Ключ «db» зависит от режима: demo → app_demo.db, live → app_live.db (данные не смешиваются)."""
    if key == "db":
        key = "db_live" if load()["mode"] == "live" else "db_demo"
    return ROOT / load()["paths"][key]
