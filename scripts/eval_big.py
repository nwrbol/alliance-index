#!/usr/bin/env python3
"""Главная метрика: сколько событий с |истинным влиянием| >= 4 найдено с правильным знаком.
Прогоняет data/test.csv через текущий скоринг, пишет scored.csv (формат app.cli + истинные ответы для сверки)
и печатает: главную метрику, ошибки знака среди всех новостей, статусы, разбор по крупным событиям.
Запуск: python scripts/eval_big.py [--out scored.csv] [--reference path]"""
import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app import config, embedder  # noqa: E402
from app.preprocess import model_text  # noqa: E402
from app.reference import load_reference, read_rows  # noqa: E402
from app.scorer import Scorer, flat, params  # noqa: E402

OUT_FIELDS = ["id", "title", "source", "date", "relevant", "impact", "tone", "cat_econ", "cat_polit", "cat_social", "cat_tech",
              "cat_nature", "main_category", "departments", "explanation", "confidence", "needs_review", "status", "rule",
              "true_relevant", "true_impact", "neighbors"]


def run(test_path: Path, out_path: Path | None, ref_path: Path | None = None, verbose: bool = True) -> dict:
    cfg = config.load()
    big = cfg["evaluate"]["big_event_abs_impact"]
    detect = cfg["evaluate"]["big_event_detect_abs_impact"]
    ref = load_reference(ref_path) if ref_path else load_reference()
    scorer = Scorer(ref)
    test = read_rows(test_path)
    vecs = embedder.embed([model_text(r["title"], r["text"]) for r in test])
    P = params()
    preds = []
    for r, v in zip(test, vecs):
        preds.append(scorer.score(r["title"], r["text"], r["source"], r["url"], r["date"], qvec=v))
    if out_path:
        with open(out_path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=OUT_FIELDS, quoting=csv.QUOTE_ALL, extrasaction="ignore")
            w.writeheader()
            for r, x in zip(test, preds):
                o = flat(x)
                o.update(id=r["id"], title=r["title"], source=r["source"], date=r["date"],
                         status=x["details"]["modifiers"]["status"]["key"], rule=x["details"]["rules"]["applied"] or "",
                         true_relevant=r["relevant"], true_impact=r["impact"],
                         neighbors=json.dumps([{k: n[k] for k in ("title", "similarity", "impact")} for n in x["neighbors"][:3]],
                                              ensure_ascii=False))
                w.writerow(o)
    bigs = [(r, x) for r, x in zip(test, preds) if abs(r["impact"]) >= big]
    ok_sign = [(r, x) for r, x in bigs if x["impact"] * r["impact"] > 0]
    ok_strict = [(r, x) for r, x in ok_sign if abs(x["impact"]) >= detect]
    ok_full = [(r, x) for r, x in ok_sign if abs(x["impact"]) >= big]
    wrong_sign = [(r, x) for r, x in zip(test, preds) if r["impact"] != 0 and x["impact"] * r["impact"] < 0]
    nz = [(r, x) for r, x in zip(test, preds) if r["impact"] != 0]
    st = Counter(x["details"]["modifiers"]["status"]["key"] for r, x in zip(test, preds) if x["relevant"] == 1)
    res = {"n_big": len(bigs), "big_sign_ok": len(ok_sign), "big_sign_and_abs_ge_detect": len(ok_strict),
           "big_sign_and_abs_ge_big": len(ok_full), "wrong_sign_total": len(wrong_sign), "n_nonzero_true": len(nz),
           "status_unknown_share_among_relevant": st.get("unknown", 0) / max(1, sum(st.values())), "status_counts": dict(st),
           "relevant_acc": sum(1 for r, x in zip(test, preds) if r["relevant"] == x["relevant"]) / len(test),
           "mae_impact": sum(abs(r["impact"] - x["impact"]) for r, x in zip(test, preds)) / len(test)}
    if verbose:
        print(f"ГЛАВНАЯ МЕТРИКА: событий с |влиянием| >= {big}: {len(bigs)}; найдено с правильным знаком: {len(ok_sign)} из {len(bigs)} "
              f"({len(ok_sign) / max(1, len(bigs)):.0%})")
        print(f"  из них со знаком и |оценка| >= {detect} (как recall_big): {len(ok_strict)}; с |оценка| >= {big}: {len(ok_full)}")
        print(f"Знак перепутан среди всех новостей с ненулевым ответом: {len(wrong_sign)} из {len(nz)}")
        print(f"Статус не указан среди «касается»: {res['status_unknown_share_among_relevant']:.0%}  {dict(st)}")
        print(f"Точность «касается»: {res['relevant_acc']:.0%}, MAE влияния: {res['mae_impact']:.2f}")
        print("\nКрупные события:")
        for r, x in bigs:
            mark = "OK " if x["impact"] * r["impact"] > 0 else "ERR"
            print(f"  {mark} {r['id']} истина {r['impact']:+d} оценка {x['impact']:+d} [{x['details']['rules']['applied'] or '-'}] {r['title'][:70]}")
        print("\nПеревёрнутый знак (не только крупные):")
        for r, x in wrong_sign:
            print(f"  {r['id']} истина {r['impact']:+d} оценка {x['impact']:+d} [{x['details']['rules']['applied'] or '-'}] {r['title'][:80]}")
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "scored.csv"))
    ap.add_argument("--test", default=str(config.path("test")))
    ap.add_argument("--reference")
    ap.add_argument("--json")
    a = ap.parse_args()
    res = run(Path(a.test), Path(a.out), Path(a.reference) if a.reference else None)
    if a.json:
        Path(a.json).write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\nscored.csv ->", a.out)
