#!/usr/bin/env python3
"""Прогон индекса по истории демо и подбор масштаба S: p95 модуля N(t) приводится к целевому значению из config.yaml."""
import argparse
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app import config, db, index  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true", help="записать лучший S в config.yaml")
    a = ap.parse_args()
    cfg = config.load()
    bt = cfg["index"]["backtest"]
    start, end = cfg["demo"]["start"], cfg["demo"]["end"]
    with db.session() as con:
        d, sums = datetime.fromisoformat(start), []
        while d <= datetime.fromisoformat(end):
            sums.append(index.compute(con, d.date().isoformat())["raw_sum"])
            d += timedelta(days=1)
    sums = np.array(sums)
    print(f"Дней: {len(sums)}; |Σx|: p50={np.percentile(abs(sums), 50):.1f}, p95={np.percentile(abs(sums), 95):.1f}, max={abs(sums).max():.1f}")
    best, best_gap = None, 1e9
    for S in bt["s_grid"]:
        p95 = float(np.percentile(abs(5 * np.tanh(sums / S)), 95))
        gap = abs(p95 - bt["target_abs_p95"])
        print(f"S={S:>3}: p95|N|={p95:.2f}")
        if gap < best_gap:
            best, best_gap = S, gap
    print("Рекомендуемый S:", best, "(сейчас", cfg["index"]["scale_S"], ")")
    if a.write:
        p = ROOT / "config.yaml"
        p.write_text(re.sub(r"(scale_S: )\d+(\.\d+)?", rf"\g<1>{best}", p.read_text(encoding="utf-8"), count=1), encoding="utf-8")
        print("config.yaml обновлён")


if __name__ == "__main__":
    main()
