#!/usr/bin/env python3
"""Главная метрика: сколько событий с |истинным влиянием| >= 4 найдено с правильным знаком, и разбор ошибок знака.
Берёт предсказания Qwen из data/metrics.json (их пишет scripts/evaluate.py), модель не запускает.
Показывает два варианта: «с правилами» (ответ модели + защита маркерами) и «чистая модель» (без защиты).
Запуск: python scripts/eval_big.py [--metrics data/metrics.json] [--baseline data/metrics_knn_baseline.json]"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app import config  # noqa: E402
from app.llm_core import read_rows  # noqa: E402


def report(title, test, preds, big, detect, verbose=True):
    by = {p["id"]: p for p in preds}
    rows = [(r, by[r["id"]]) for r in test if r["id"] in by]
    bigs = [(r, p) for r, p in rows if abs(r["impact"]) >= big]
    ok_sign = [(r, p) for r, p in bigs if p["impact"] * r["impact"] > 0]
    ok_strict = [(r, p) for r, p in ok_sign if abs(p["impact"]) >= detect]
    nz = [(r, p) for r, p in rows if r["impact"] != 0]
    wrong = [(r, p) for r, p in nz if p["impact"] * r["impact"] < 0]
    print(f"\n=== {title} ===")
    print(f"ГЛАВНАЯ МЕТРИКА: событий с |влиянием| >= {big}: {len(bigs)}; найдено с правильным знаком: {len(ok_sign)} из {len(bigs)} "
          f"({len(ok_sign) / max(1, len(bigs)):.0%}); со знаком и |оценка| >= {detect}: {len(ok_strict)}")
    print(f"Знак перепутан среди всех новостей с ненулевым ответом: {len(wrong)} из {len(nz)}")
    if verbose:
        for r, p in bigs:
            print(f"  {'OK ' if p['impact'] * r['impact'] > 0 else 'ERR'} {r['id']} истина {r['impact']:+d} оценка {p['impact']:+d} [{p.get('rule') or '-'}] {r['title'][:70]}")
        for r, p in wrong:
            print(f"  знак: {r['id']} истина {r['impact']:+d} оценка {p['impact']:+d} [{p.get('rule') or '-'}] {r['title'][:80]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--metrics", default=str(config.path("metrics")))
    ap.add_argument("--baseline", default=str(ROOT / "data" / "metrics_knn_baseline.json"))
    a = ap.parse_args()
    cfg = config.load()["evaluate"]
    big, detect = cfg["big_event_abs_impact"], cfg["big_event_detect_abs_impact"]
    test = read_rows(config.path("test"))
    m = json.loads(Path(a.metrics).read_text(encoding="utf-8"))
    report(f"{m.get('model', 'Qwen')} + правила", test, m["predictions"], big, detect)
    report(f"{m.get('model', 'Qwen')}, чистая модель (без защиты маркерами)", test, m["predictions_no_rules"], big, detect, verbose=False)
    b = Path(a.baseline)
    if b.exists():
        base = json.loads(b.read_text(encoding="utf-8"))
        report("прежняя система (kNN + правила)", test, base["predictions"], big, detect, verbose=False)
        report("прежняя система без правил (чистый kNN)", test, base["predictions_no_rules"], big, detect, verbose=False)


if __name__ == "__main__":
    main()
