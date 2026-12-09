#!/usr/bin/env python3
"""Проверка на эталоне без утечки (leave-one-out): новость оценивается по остальным; соседей из того же кластера дня исключаем.
Показывает, не ломают ли новые правила остальные новости: касается/нет, знак, крупные, и где сработали правила."""
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.reference import load_reference  # noqa: E402
from app.scorer import Scorer, params  # noqa: E402
from evaluate import cluster_exclusions  # noqa: E402


def main(verbose=True, dump=None):
    ref = load_reference()
    sc = Scorer(ref)
    P = params()
    excl = cluster_exclusions(ref.rows)
    rows = ref.rows
    preds = []
    for r, v in zip(rows, ref.vecs):
        nb = sc.ref.search(v, P["k"], exclude_ids=excl.get(r["id"], {r["id"]}))
        preds.append(sc.score_from_neighbors(nb, r["title"], r["text"], r["source"], r["url"], 0, P))
    n = len(rows)
    rel_acc = sum(1 for r, x in zip(rows, preds) if r["relevant"] == x["relevant"]) / n
    nz = [(r, x) for r, x in zip(rows, preds) if r["impact"] != 0]
    sign_ok = sum(1 for r, x in nz if r["impact"] * x["impact"] > 0) / len(nz)
    big = [(r, x) for r, x in zip(rows, preds) if abs(r["impact"]) >= 3]
    big_ok = sum(1 for r, x in big if r["impact"] * x["impact"] > 0)
    mae = sum(abs(r["impact"] - x["impact"]) for r, x in zip(rows, preds)) / n
    print(f"эталон n={n}: касается-acc {rel_acc:.1%}; знак (ненулевые) {sign_ok:.1%} из {len(nz)}; |истина|>=3 со знаком {big_ok}/{len(big)}; MAE {mae:.2f}")
    applied = Counter()
    for r, x in zip(rows, preds):
        a = (x["details"].get("rules") or {}).get("applied")
        if a:
            applied[a] += 1
            if verbose and (("critical" in a and r["impact"] > -3) or ("reversal" in a and r["impact"] < 1)):
                print(f"  !! правило {a}: истина {r['impact']:+d}, оценка {x['impact']:+d}  {r['title'][:90]}")
    print("сработали правила:", dict(applied))
    if dump:
        import csv
        with open(dump, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["id", "title", "true_rel", "pred_rel", "true", "pred", "rule"])
            for r, x in zip(rows, preds):
                w.writerow([r["id"], r["title"][:90], r["relevant"], x["relevant"], r["impact"], x["impact"], (x["details"].get("rules") or {}).get("applied") or ""])
    return preds


if __name__ == "__main__":
    main(dump=sys.argv[1] if len(sys.argv) > 1 else None)
