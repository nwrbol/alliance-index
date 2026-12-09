"""Метрики качества на размеченных новостях (одни и те же для прежней системы и для Qwen): сравнение «было → стало» честное."""
import numpy as np

from . import config, departments as D

CATS = ["econ", "polit", "social", "tech", "nature"]


def true_ids(r: dict) -> list[str]:
    """Подразделения разметки (в эталоне и тесте хранятся как id через «;»; старые названия тоже понимаются)."""
    return [D.normalize(p) or p for p in (r.get("departments") or "").split(";") if p]


def pred_ids(x: dict) -> list[str]:
    """Подразделения предсказания по порядку: из departments_detail (новый формат) или из строки названий (прежняя оценка)."""
    if x.get("departments_detail"):
        return [d["id"] for d in x["departments_detail"]]
    dep = x.get("departments")
    if isinstance(dep, list):
        return [D.normalize(p) or p for p in dep]
    return [D.normalize(p) or p for p in (dep or "").split(";") if p]


def prf(tp: int, p: int, t: int) -> dict:
    pr, rc = tp / p if p else 0.0, tp / t if t else 0.0
    return {"tp": tp, "pred": p, "true": t, "precision": pr, "recall": rc, "f1": 2 * pr * rc / (pr + rc) if pr + rc else 0.0}


def dept_metrics(rows: list[dict], preds: list[dict]) -> dict:
    """Подразделения: micro precision/recall/F1, по каждой службе и доля совпавшего главного (первого в списке) подразделения.
    Считается по всем новостям теста: у «не касается» истинный список пуст, лишние службы снижают precision."""
    per = {i: [0, 0, 0] for i in D.ids()}
    tp = pn = tn = 0
    main_ok = main_in = main_n = 0
    for r, x in zip(rows, preds):
        t, p = true_ids(r), pred_ids(x)
        for i in set(t) | set(p):
            c = per.setdefault(i, [0, 0, 0])
            c[0] += int(i in t and i in p)
            c[1] += int(i in p)
            c[2] += int(i in t)
        tp += len(set(t) & set(p))
        pn += len(set(p))
        tn += len(set(t))
        if t:
            main_n += 1
            main_ok += int(bool(p) and p[0] == t[0])
            main_in += int(bool(p) and p[0] in t)
    return {"tp": tp, "pred": pn, "true": tn, "micro": prf(tp, pn, tn),
            "per_department": {i: {"name": D.name(i), **prf(*c)} for i, c in per.items()},
            "main_match": main_ok / main_n if main_n else None, "main_in_truth": main_in / main_n if main_n else None, "n_with_departments": main_n}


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
    dm = dept_metrics(rows, preds)
    dtp, dpred, dtrue = dm["tp"], dm["pred"], dm["true"]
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
            "dept_f1": dm["micro"]["f1"], "dept_main_match": dm["main_match"],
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
