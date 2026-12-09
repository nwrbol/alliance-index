#!/usr/bin/env python3
"""Готовит демо-данные.
demo_news.csv — РЕАЛЬНЫЕ новости из собранного набора (без оценок), окно из config.yaml; помечены is_demo=1.
indicators_seed.csv — СИНТЕТИЧЕСКИЕ ряды показателей (псевдослучайные, фиксированное зерно), is_demo=1: это не реальные котировки."""
import csv
import math
import random
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app import config  # noqa: E402

csv.field_size_limit(10**9)
SRC = ROOT.parent / "data" / "news_clean.csv"   # собранные новости (проект «эталонные данные»)


def main():
    cfg = config.load()["demo"]
    rows = [r for r in csv.DictReader(open(SRC, encoding="utf-8")) if cfg["start"] <= r["date"] <= cfg["end"]]
    rows.sort(key=lambda r: (r["date"], r["url"]))
    out = config.path("demo_news")
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, quoting=csv.QUOTE_ALL)
        w.writerow(["date", "source", "url", "title", "text", "lang", "is_demo"])
        for r in rows:
            w.writerow([r["date"], r["source"], r["url"], r["title"], r["text"], r["lang"], 1])
    print("demo_news:", len(rows), "->", out)

    rnd = random.Random(2021)
    d0, d1 = date.fromisoformat(cfg["indicators_from"]), date.fromisoformat(cfg["end"])
    gold, diesel, usd = 1850.0, 58.0, 84.2
    with open(config.path("indicators_seed"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["name", "ts", "value", "is_demo"])
        d, i = d0, 0
        while d <= d1:
            gold += rnd.gauss(-1.5, 14)
            diesel += rnd.gauss(0.05, 0.12)
            usd += rnd.gauss(0.02, 0.15)
            weather = max(0.0, 0.8 + 0.7 * math.sin(i / 6.0) + rnd.gauss(0, 0.3))   # индекс плохой погоды
            tariff = 0.77 if d < date(2021, 2, 1) else 0.82                           # ступенька тарифа
            for name, v in (("gold", gold), ("weather", weather), ("diesel", diesel), ("tariff", tariff), ("usdkgs", usd)):
                w.writerow([name, d.isoformat(), round(v, 3), 1])
            d += timedelta(days=1)
            i += 1
    print("indicators_seed:", i, "дней (СИНТЕТИКА) ->", config.path("indicators_seed"))


if __name__ == "__main__":
    main()
