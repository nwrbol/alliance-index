"""Показатели: золото, погода на перевалах, дизель, тариф, USD/KGS. Нормализация в шкалу −5…+5.
Если источник недоступен — берётся последнее сохранённое значение (на сайте пометка «данные от …»)."""
import csv
import math
import statistics
from datetime import date, datetime, timedelta

import httpx

from . import config

NAMES = ["gold", "weather", "diesel", "tariff", "usdkgs"]


def zscore_to_score(x: float, history: list[float]) -> float:
    """z = (x − среднее_30д) / std_30д; score = clip(gain × направление × z, −5, 5). Направление применяется снаружи."""
    cfg = config.load()["indicators"]
    if len(history) < 3:
        return 0.0
    mean = statistics.fmean(history)
    std = max(statistics.pstdev(history), cfg["min_std"])
    return (x - mean) / std


def to_score(name: str, x: float, history: list[float]) -> float:
    cfg = config.load()["indicators"]
    z = zscore_to_score(x, history)
    return max(-5.0, min(5.0, cfg["zscore_gain"] * cfg["direction"][name] * z))


def upsert(con, name: str, ts: str, value: float, is_demo: int = 0) -> None:
    """Сохраняет значение и считает оценку по предыдущим 30 дням."""
    win = config.load()["indicators"]["zscore_window_days"]
    d0 = (datetime.fromisoformat(ts[:10]) - timedelta(days=win)).date().isoformat()
    hist = [r["value"] for r in con.execute(
        "SELECT value FROM indicators WHERE name=? AND ts>=? AND ts<? ORDER BY ts", (name, d0, ts[:10]))]
    sc = to_score(name, value, hist)
    con.execute("INSERT INTO indicators(name,ts,value,score,is_demo) VALUES(?,?,?,?,?) "
                "ON CONFLICT(name,ts) DO UPDATE SET value=excluded.value, score=excluded.score, is_demo=excluded.is_demo",
                (name, ts[:10], value, sc, is_demo))


def load_seed(con, upto: str | None = None) -> int:
    """Демо-история показателей из data/indicators_seed.csv (name,ts,value,is_demo)."""
    p = config.path("indicators_seed")
    if not p.exists():
        return 0
    rows = list(csv.DictReader(open(p, encoding="utf-8")))
    rows.sort(key=lambda r: (r["name"], r["ts"]))
    n = 0
    for r in rows:
        if upto and r["ts"] > upto:
            continue
        upsert(con, r["name"], r["ts"], float(r["value"]), int(r.get("is_demo", 1)))
        n += 1
    return n


# ---------------- живые источники (все необязательны)
def _get(url, **kw):
    cfg = config.load()["live"]
    return httpx.get(url, timeout=cfg["timeout_seconds"], headers={"User-Agent": cfg["user_agent"]}, **kw)


def fetch_gold() -> float:
    r = _get(config.load()["indicators"]["gold_api"])
    r.raise_for_status()
    return float(r.json()["price"])


def fetch_usdkgs() -> float:
    import re
    r = _get(config.load()["indicators"]["nbkr_url"])
    r.raise_for_status()
    m = re.search(r'ISOCode="USD".*?<Value>([\d.,]+)</Value>', r.text, re.S)
    return float(m.group(1).replace(",", "."))


def fetch_weather() -> float:
    """Индекс плохой погоды: по каждой точке сумма превышений порогов (снег, мороз, ветер), среднее по точкам."""
    cfg = config.load()["indicators"]
    th = cfg["weather_penalty"]
    vals = []
    for p in cfg["weather_points"]:
        r = _get(cfg["weather_url"], params={"latitude": p["lat"], "longitude": p["lon"], "forecast_days": 2,
                                             "daily": "snowfall_sum,temperature_2m_min,wind_speed_10m_max", "wind_speed_unit": "ms"})
        r.raise_for_status()
        d = r.json()["daily"]
        snow, tmin, wind = d["snowfall_sum"][0] or 0, d["temperature_2m_min"][0], d["wind_speed_10m_max"][0] or 0
        vals.append(snow / th["snow_cm_per_day"] + (1.0 if tmin is not None and tmin <= th["cold_c"] else 0.0) + wind / th["wind_ms"])
    return sum(vals) / len(vals)


def read_csv_last(name: str):
    p = config.ROOT / config.load()["indicators"]["csv_fallback_dir"] / f"{name}.csv"
    if not p.exists():
        return None
    rows = list(csv.DictReader(open(p, encoding="utf-8")))
    if not rows:
        return None
    r = max(rows, key=lambda x: x["ts"])
    return r["ts"][:10], float(r["value"])


def refresh_live(con) -> dict:
    """Обновляет показатели из интернета; при ошибке остаётся последнее сохранённое значение."""
    today = date.today().isoformat()
    status = {}
    for name, fn in (("gold", fetch_gold), ("usdkgs", fetch_usdkgs), ("weather", fetch_weather)):
        try:
            upsert(con, name, today, fn(), 0)
            status[name] = "ok"
        except Exception as e:  # источник недоступен — не ломаем цикл
            status[name] = f"error: {type(e).__name__}"
    for name in ("diesel", "tariff"):
        last = read_csv_last(name)
        if last:
            upsert(con, name, last[0], last[1], 0)
            status[name] = "csv"
        else:
            status[name] = "no data"
    return status


def latest(con, as_of: str | None = None) -> list[dict]:
    """Последнее значение каждого показателя на дату as_of (для плиток и расчёта индекса)."""
    cfg = config.load()["indicators"]
    ref_day = as_of or date.today().isoformat()
    out = []
    for name in NAMES:
        q = "SELECT * FROM indicators WHERE name=?" + (" AND ts<=?" if as_of else "") + " ORDER BY ts DESC LIMIT 2"
        rows = con.execute(q, (name, as_of[:10]) if as_of else (name,)).fetchall()
        if not rows:
            out.append({"name": name, "label": cfg["labels"][name], "unit": cfg["units"][name], "value": None,
                        "score": 0.0, "ts": None, "stale": True, "weight": cfg["weights"][name], "is_demo": 0, "delta": None})
            continue
        r = rows[0]
        age = (datetime.fromisoformat(ref_day[:10]) - datetime.fromisoformat(r["ts"])).days
        out.append({"name": name, "label": cfg["labels"][name], "unit": cfg["units"][name], "value": r["value"],
                    "score": r["score"], "ts": r["ts"], "stale": age > cfg["stale_days"], "weight": cfg["weights"][name],
                    "is_demo": r["is_demo"], "delta": (r["value"] - rows[1]["value"]) if len(rows) > 1 else None})
    return out


def part(con, as_of: str | None = None) -> tuple[float, list[dict]]:
    """P(t) = Σ v_k·score_k / Σ v_k, плюс вклад каждого показателя (до умножения на вес индекса)."""
    items = latest(con, as_of)
    vs = sum(i["weight"] for i in items) or 1e-9
    for i in items:
        i["share"] = i["weight"] * i["score"] / vs
    return sum(i["share"] for i in items), items
