"""Блок для корпоративного дайджеста: индекс, изменение за сутки, 3 главных события с объяснениями."""
import json
from datetime import datetime, timedelta

from . import config, db, index


def build(con, as_of: str | None = None) -> dict:
    as_of = as_of or db.get_meta(con, "as_of") or datetime.now().date().isoformat()
    cur = con.execute("SELECT * FROM index_history WHERE ts<=? ORDER BY ts DESC LIMIT 2", (as_of,)).fetchall()
    value = cur[0]["value"] if cur else 0.0
    delta = value - cur[1]["value"] if len(cur) > 1 else 0.0
    rows = con.execute(
        "SELECT c.ref_id, c.label, c.value, s.explanation, s.impact, n.published_at, n.url FROM contributions c "
        "JOIN v_assessment s ON s.news_id=CAST(c.ref_id AS INTEGER) JOIN v_news n ON n.id=s.news_id "
        "WHERE c.ts=? AND c.kind='news' ORDER BY ABS(c.value) DESC LIMIT 3", (cur[0]["ts"] if cur else as_of,)).fetchall()
    events = [{"title": r["label"], "impact": r["impact"], "contribution": round(r["value"], 2), "date": r["published_at"],
               "explanation": r["explanation"], "url": r["url"]} for r in rows]
    return {"date": as_of, "index": round(value, 2), "zone": index.zone(value), "delta_day": round(delta, 2), "top_events": events}


def to_markdown(d: dict) -> str:
    zones = {"good": "зелёная", "neutral": "нейтральная", "warn": "жёлтая", "bad": "красная"}
    lines = [f"**Индекс влияния внешней среды на «Альянс Алтын» на {d['date']}: {d['index']:+.2f}** "
             f"({zones[d['zone']]} зона), за сутки {d['delta_day']:+.2f}.", "", "Главные события:"]
    for e in d["top_events"]:
        lines.append(f"- {e['date']}: {e['title']} (влияние {e['impact']:+d}, вклад {e['contribution']:+.2f}). {e['explanation']}")
    return "\n".join(lines) + "\n"


def write_files(con) -> dict:
    d = build(con)
    out = config.ROOT / "data"
    (out / "digest.json").write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "digest.md").write_text(to_markdown(d), encoding="utf-8")
    return d
