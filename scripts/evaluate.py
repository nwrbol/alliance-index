#!/usr/bin/env python3
"""Метрики качества на data/test.csv + подбор k и порогов кросс-валидацией (leave-one-out) по эталону.
Результат: data/metrics.json (показывает страница «Качество»). Флаг --write-config записывает лучшие параметры в config.yaml."""
import argparse
import itertools
import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app import config, embedder  # noqa: E402
from app.preprocess import model_text  # noqa: E402
from app.reference import load_reference, read_rows, CAT_COLS  # noqa: E402
from app.scorer import Scorer, params, CATS  # noqa: E402


def cluster_exclusions(rows):
    """Для leave-one-out: исключаем не только саму новость, но и новости о компании за ту же дату (переводы/повторы события)."""
    by = {}
    for r in rows:
        if r.get("group") == "company":
            by.setdefault(r["date"], set()).add(r["id"])
    return {r["id"]: (by.get(r["date"], set()) if r.get("group") == "company" else {r["id"]}) | {r["id"]} for r in rows}


def predict(scorer, rows, vecs, P, excl=None):
    out = []
    for r, v in zip(rows, vecs):
        nb = scorer.ref.search(v, P["k"], exclude_ids=(excl or {}).get(r["id"], ()))
        res = scorer.score_from_neighbors(nb, r["title"], r["text"], r["source"], r["url"], 0, P)
        out.append(res)
    return out


def metrics(rows, preds):
    cfg = config.load()["evaluate"]
    big, det = cfg["big_event_abs_impact"], cfg["big_event_detect_abs_impact"]
    n = len(rows)
    y = [r["relevant"] for r in rows]
    p = [x["relevant"] for x in preds]
    tp = sum(1 for a, b in zip(y, p) if a == 1 and b == 1)
    fp = sum(1 for a, b in zip(y, p) if a == 0 and b == 1)
    fn = sum(1 for a, b in zip(y, p) if a == 1 and b == 0)
    tn = n - tp - fp - fn
    prec, rec = tp / (tp + fp) if tp + fp else 0.0, tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    bigs = [(r, x) for r, x in zip(rows, preds) if abs(r["impact"]) >= big]
    caught = sum(1 for r, x in bigs if x["impact"] * r["impact"] > 0 and abs(x["impact"]) >= det)
    nz = [(r, x) for r, x in zip(rows, preds) if r["impact"] != 0]
    sign_acc = sum(1 for r, x in nz if x["impact"] * r["impact"] > 0) / len(nz) if nz else None
    tone = lambda v: "positive" if v > 0 else "negative" if v < 0 else "neutral"
    tone_acc = sum(1 for r, x in zip(rows, preds) if tone(r["impact"]) == x["tone"]) / n
    mae = float(np.mean([abs(r["impact"] - x["impact"]) for r, x in zip(rows, preds)]))
    mae_cat = {c: float(np.mean([abs(r["cat_" + c] - x["cats"][c]) for r, x in zip(rows, preds)])) for c in CATS}
    dp = dr = dtp = dpred = dtrue = 0
    for r, x in zip(rows, preds):
        t = {d for d in r["departments"].split(";") if d}
        q = {d for d in x["departments"].split(";") if d}
        dtp += len(t & q); dpred += len(q); dtrue += len(t)
    groups = {}
    for r, x in zip(rows, preds):
        g = r.get("group", "")
        a = groups.setdefault(g, [0, 0])
        a[0] += int(r["relevant"] == x["relevant"])
        a[1] += 1
    acc_by_group = {g: a[0] / a[1] for g, a in groups.items()}
    macro = float(np.mean(list(acc_by_group.values()))) if acc_by_group else 0.0
    return {"n": n, "n_relevant": sum(y), "f1_relevant": f1, "accuracy_by_group": acc_by_group, "macro_group_accuracy": macro, "precision_relevant": prec, "recall_relevant": rec,
            "confusion_relevant": {"tp": tp, "fp": fp, "fn": fn, "tn": tn},
            "recall_big": (caught / len(bigs)) if bigs else None, "n_big": len(bigs),
            "sign_accuracy": sign_acc, "tone_accuracy": tone_acc, "mae_impact": mae, "mae_categories": mae_cat,
            "dept_precision": dtp / dpred if dpred else None, "dept_recall": dtp / dtrue if dtrue else None,
            "needs_review_share": sum(x["needs_review"] for x in preds) / n}


def objective(m):
    o = config.load()["evaluate"]["objective"]
    return (o["recall_big"] * (m["recall_big"] or 0) + o["macro_group_accuracy"] * m["macro_group_accuracy"]
            + o["mae_impact"] * m["mae_impact"])


def errors(rows, preds, top=15):
    out = []
    for r, x in zip(rows, preds):
        if r["relevant"] != x["relevant"]:
            out.append({"title": r["title"], "true_impact": r["impact"], "pred_impact": x["impact"],
                        "kind": "пропущено (касается, но система сказала «нет»)" if r["relevant"] else "ложное срабатывание",
                        "err": 10})
        elif abs(r["impact"] - x["impact"]) >= 3:
            out.append({"title": r["title"], "true_impact": r["impact"], "pred_impact": x["impact"],
                        "kind": "сильная ошибка влияния", "err": abs(r["impact"] - x["impact"])})
    return sorted(out, key=lambda e: -e["err"])[:top]


def write_config(best):
    p = ROOT / "config.yaml"
    s = p.read_text(encoding="utf-8")
    for k, v in best.items():
        s = re.sub(rf"(^  {k}: )[^\s#]+", rf"\g<1>{v}", s, count=1, flags=re.M)
    p.write_text(s, encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write-config", action="store_true", help="записать лучшие k и пороги в config.yaml")
    ap.add_argument("--no-grid", action="store_true")
    a = ap.parse_args()
    cfg = config.load()
    ref = load_reference()
    scorer = Scorer(ref)
    ref_vecs = ref.vecs
    grid = []
    if not a.no_grid:
        excl = cluster_exclusions(ref.rows)
        for k, ms, wp in itertools.product(cfg["evaluate"]["k_grid"], cfg["evaluate"]["min_similarity_grid"], cfg["evaluate"]["weight_power_grid"]):
            P = params({"k": k, "min_similarity": ms, "weight_power": wp})
            m = metrics(ref.rows, predict(scorer, ref.rows, ref_vecs, P, excl))
            grid.append({"k": k, "min_similarity": ms, "weight_power": wp, "f1_relevant": m["f1_relevant"],
                         "mae_impact": m["mae_impact"], "recall_big": m["recall_big"],
                         "macro_group_accuracy": m["macro_group_accuracy"], "objective": objective(m)})
        grid.sort(key=lambda g: -g["objective"])
        best = {k: grid[0][k] for k in ("k", "min_similarity", "weight_power")}
        print("Лучшие параметры (кросс-валидация по эталону):", best)
        if a.write_config:
            write_config(best)
            config.reload()
    P = params()
    test_path = config.path("test")
    test = read_rows(test_path)
    tvecs = embedder.embed([model_text(r["title"], r["text"]) for r in test])
    m = metrics(test, predict(scorer, test, tvecs, P))
    preds = predict(scorer, test, tvecs, P)
    draft = all(r.get("labeled_by") == "claude_draft" for r in test)
    out = {"test": {**m, "errors": errors(test, preds)}, "grid": grid[:12], "params": {k: P[k] for k in ("k", "min_similarity", "weight_power")},
           "big_event_abs_impact": cfg["evaluate"]["big_event_abs_impact"], "reference_size": len(ref.rows)}
    if draft:
        out["test_labels_note"] = ("Внимание: эталонные ответы тестовой выборки пока размечены черновиком Claude (claude_draft), "
                                   "а не людьми. Метрики предварительные; после ручной разметки замените data/test.csv и запустите scripts/evaluate.py.")
    config.path("metrics").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    for key in ("n", "f1_relevant", "recall_big", "n_big", "sign_accuracy", "tone_accuracy", "mae_impact", "dept_precision", "dept_recall", "needs_review_share"):
        print(f"{key}: {m[key]}")
    print("метрики сохранены ->", config.path("metrics"))


if __name__ == "__main__":
    main()
