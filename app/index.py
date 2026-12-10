"""Индекс компании: I(t) = 0.6·N(t) + 0.4·P(t). Вклады событий и показателей сохраняются, их сумма = индексу."""
import json
import math
from datetime import datetime, timedelta

from . import config, indicators


def zone(v: float) -> str:
    z = config.load()["index"]["zones"]
    return "good" if v >= z["good"] else "neutral" if v >= z["warn"] else "warn" if v >= z["bad"] else "bad"


def _t(s: str, end_of_day: bool = False) -> datetime:
    """Дата без времени: новость — полдень, момент расчёта индекса — конец дня."""
    s = str(s)
    if len(s) <= 10:
        return datetime.fromisoformat(s + ("T23:59:59" if end_of_day else "T12:00:00"))
    return datetime.fromisoformat(s)


def event_rows(con, t: datetime):
    """Оценённые новости окна: касаются компании, не дубли, не позже t, не старше window_days."""
    win = config.load()["index"]["window_days"]
    d0 = (t - timedelta(days=win)).date().isoformat()
    return con.execute(
        "SELECT n.id, n.title, n.published_at, n.src_count, s.impact, s.main_category, s.details "
        "FROM v_news n JOIN v_assessment s ON s.news_id=n.id "
        "WHERE s.relevant=1 AND s.impact!=0 AND n.dup_of IS NULL AND n.published_at>=? AND n.published_at<=?",
        (d0, t.date().isoformat() + "T99")).fetchall()


def event_weight(impact: int, cat: str, age_days: float) -> float:
    cfg = config.load()["index"]["categories"][cat]
    return cfg["w"] * impact * 0.5 ** (max(age_days, 0.0) / cfg["half_life_days"])


def compute(con, ts: str, as_of_indicators: str | None = None, S: float | None = None) -> dict:
    """Считает индекс на момент ts (YYYY-MM-DD или ISO) без записи в БД."""
    icfg = config.load()["index"]
    S = S or icfg["scale_S"]
    t = _t(ts, end_of_day=True)
    items, total = [], 0.0
    for r in event_rows(con, t):
        det = json.loads(r["details"] or "{}")
        if det.get("is_gold_price_news"):  # цена золота учитывается через показатель — дважды не считаем
            continue
        cat = r["main_category"] or "econ"
        x = event_weight(r["impact"], cat, (t - _t(r["published_at"])).total_seconds() / 86400)
        total += x
        items.append({"id": r["id"], "label": r["title"], "x": x, "impact": r["impact"], "cat": cat,
                      "published_at": r["published_at"]})
    N = 5 * math.tanh(total / S)
    P, inds = indicators.part(con, as_of_indicators or ts[:10])
    nw, iw = icfg["news_weight"], icfg["indicators_weight"]
    contribs = []
    for it in items:  # вклад события = доля N, пропорциональная его x (так сумма вкладов = индексу)
        it["value"] = nw * N * it["x"] / total if total else 0.0
        contribs.append({"kind": "news", "ref_id": str(it["id"]), "label": it["label"], "value": it["value"]})
    for i in inds:
        contribs.append({"kind": "indicator", "ref_id": i["name"], "label": i["label"], "value": iw * i["share"]})
    value = nw * N + iw * P
    return {"ts": ts, "value": value, "news_part": N, "ind_part": P, "contributions": contribs, "zone": zone(value),
            "raw_sum": total}


def save(con, res: dict) -> None:
    con.execute("INSERT INTO index_history(ts,value,news_part,ind_part) VALUES(?,?,?,?) "
                "ON CONFLICT(ts) DO UPDATE SET value=excluded.value, news_part=excluded.news_part, ind_part=excluded.ind_part",
                (res["ts"], res["value"], res["news_part"], res["ind_part"]))
    con.execute("DELETE FROM contributions WHERE ts=?", (res["ts"],))
    con.executemany("INSERT INTO contributions(ts,kind,ref_id,label,value) VALUES(?,?,?,?,?)",
                    [(res["ts"], c["kind"], c["ref_id"], c["label"], c["value"]) for c in res["contributions"]])


def rebuild(con, start: str, end: str) -> int:
    """Пересчёт индекса по дням (ts = дата) в диапазоне [start, end]."""
    d, n = datetime.fromisoformat(start), 0
    last = datetime.fromisoformat(end)
    while d <= last:
        save(con, compute(con, d.date().isoformat()))
        d += timedelta(days=1)
        n += 1
    return n
