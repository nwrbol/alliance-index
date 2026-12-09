"""Метрики качества на размеченных новостях (одни и те же для прежней системы и для Qwen): сравнение «было → стало» честное."""
import numpy as np

from . import config

CATS = ["econ", "polit", "social", "tech", "nature"]


def metrics(rows: list[dict], preds: list[dict]) -> dict:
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
    dtp = dpred = dtrue = 0
    for r, x in zip(rows, preds):
        t = {d for d in r["departments"].split(";") if d}
        q = {d for d in x["departments"].split(";") if d}
        dtp += len(t & q)
        dpred += len(q)
        dtrue += len(t)
    groups = {}
    for r, x in zip(rows, preds):
        a = groups.setdefault(r.get("group", ""), [0, 0])
        a[0] += int(r["relevant"] == x["relevant"])
        a[1] += 1
    acc_by_group = {g: a[0] / a[1] for g, a in groups.items()}
    macro = float(np.mean(list(acc_by_group.values()))) if acc_by_group else 0.0
    return {"n": n, "n_relevant": sum(y), "f1_relevant": f1, "accuracy_by_group": acc_by_group, "macro_group_accuracy": macro,
            "precision_relevant": prec, "recall_relevant": rec, "confusion_relevant": {"tp": tp, "fp": fp, "fn": fn, "tn": tn},
            "recall_big": (caught / len(bigs)) if bigs else None, "n_big": len(bigs), "sign_accuracy": sign_acc, "tone_accuracy": tone_acc,
            "mae_impact": mae, "mae_categories": mae_cat,
            "dept_precision": dtp / dpred if dpred else None, "dept_recall": dtp / dtrue if dtrue else None,
            "needs_review_share": sum(x["needs_review"] for x in preds) / n}


def errors(rows: list[dict], preds: list[dict], top: int = 15) -> list[dict]:
    out = []
    for r, x in zip(rows, preds):
        if r["relevant"] != x["relevant"]:
            out.append({"id": r["id"], "title": r["title"], "true_impact": r["impact"], "pred_impact": x["impact"],
                        "kind": "пропущено (касается, но система сказала «нет»)" if r["relevant"] else "ложное срабатывание", "err": 10})
        elif abs(r["impact"] - x["impact"]) >= 3:
            out.append({"id": r["id"], "title": r["title"], "true_impact": r["impact"], "pred_impact": x["impact"],
                        "kind": "сильная ошибка влияния", "err": abs(r["impact"] - x["impact"])})
    return sorted(out, key=lambda e: -e["err"])[:top]
