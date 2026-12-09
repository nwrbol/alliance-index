#!/usr/bin/env python3
"""Метрики качества Qwen на data/test.csv (те же, что в data/metrics_knn_baseline.json), в двух вариантах:
  • полная система: ответ модели + правила согласованности + защита маркерами;
  • «чистая модель»: без защиты маркерами (по тем же ответам модели).
Примеры в подсказку берутся только из эталона (split = reference), тест туда не попадает.
Ответы кэшируются (data/llm_cache.jsonl): прерванный прогон можно продолжить, повтор не ходит в модель.
Режим --dev N: прогон по отложенной выборке из ЭТАЛОНА (стратифицированно по группам; сама новость и её «близнецы дня» из подсказки исключены).
Подсказку подбираем только на ней; тест data/test.csv для подгонки не используется.
Запуск: python scripts/evaluate_llm.py [--limit N] [--dev N] [--out data/metrics.json]"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app import config, departments as D, llm_prompt, llm_server  # noqa: E402
from app.evalmetrics import dept_metrics, errors, metrics  # noqa: E402
from app.llm_core import Scorer, load_reference, read_rows  # noqa: E402

NO_GUARD = {"critical": False, "reversal": False, "gate": False, "departments": False}
DEPT_MODEL_ONLY = {"departments": False}      # подразделения только от модели, остальная защита включена


def slim(rows, preds):
    return [{"id": r["id"], "true_relevant": r["relevant"], "true_impact": r["impact"], "relevant": x["relevant"], "impact": x["impact"],
             "cats": x["cats"], "departments": x["departments"], "departments_detail": x["departments_detail"], "needs_review": x["needs_review"],
             "rule": (x["details"]["rules"] or {}).get("applied"), "llm_status": x["llm"]["status"], "latency_ms": x["llm"]["latency_ms"],
             "cached": x["llm"]["cached"], "examples": [e["ref_id"] for e in x["examples"]]} for r, x in zip(rows, preds)]


def cluster_exclusions(rows):
    """Для проверки на эталоне: исключаем из подсказки не только саму новость, но и новости о компании за ту же дату (пересказы того же события)."""
    by = {}
    for r in rows:
        if r.get("group") == "company":
            by.setdefault(r["date"], set()).add(r["id"])
    return {r["id"]: (by.get(r["date"], set()) if r.get("group") == "company" else {r["id"]}) | {r["id"]} for r in rows}


def dev_sample(rows, n, seed=7):
    """Стратифицированная по группам выборка из эталона (фиксированное зерно)."""
    import random
    rnd = random.Random(seed)
    groups = {}
    for r in rows:
        groups.setdefault(r["group"], []).append(r)
    out = []
    for g, rs in sorted(groups.items()):
        k = max(1, round(n * len(rs) / len(rows)))
        out += rnd.sample(rs, min(k, len(rs)))
    return out[:n] if len(out) > n else out


def run(test_rows, scorer, verbose=True, exclusions=None):
    full, pure, dep_only = [], [], []
    for i, r in enumerate(test_rows, 1):
        t0 = time.time()
        excl = (exclusions or {}).get(r["id"], ())
        examples = scorer.find_examples(r["title"], r["text"], exclude_ids=excl)
        assert all(e["ref"].get("split", "reference") == "reference" for e in examples)
        msgs = llm_prompt.build_messages(r["title"], r["text"], r["source"], r["date"], examples)
        got = scorer.ask_full(msgs)
        full.append(scorer.finish(got, r["title"], r["text"], examples))
        pure.append(scorer.finish(got, r["title"], r["text"], examples, guard=NO_GUARD))
        dep_only.append(scorer.finish(got, r["title"], r["text"], examples, guard=DEPT_MODEL_ONLY))
        if verbose:
            x = full[-1]
            print(f"[{i}/{len(test_rows)}] {r['id']} истина {r['impact']:+d}/{r['relevant']} → {x['impact']:+d}/{x['relevant']} "
                  f"{'(кэш)' if got['cached'] else f'{time.time() - t0:.0f} с'}  {r['title'][:60]}", flush=True)
    return full, pure, dep_only


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int)
    ap.add_argument("--dev", type=int, help="прогнать N новостей из эталона (leave-one-out) вместо теста")
    ap.add_argument("--out", default=str(config.path("metrics")))
    a = ap.parse_args()
    if not llm_server.start():
        sys.exit("Модель не запустилась (llm/llama-server.log). Установите: python scripts/setup_llm.py")
    ref = load_reference()
    scorer = Scorer(ref)
    excl = None
    if a.dev:
        test = dev_sample(ref.rows, a.dev)
        excl = cluster_exclusions(ref.rows)
    else:
        test = read_rows(config.path("test"))
    if a.limit:
        test = test[: a.limit]
    full, pure, dep_only = run(test, scorer, exclusions=excl)
    m, mp = metrics(test, full), metrics(test, pure)
    dm_full, dm_model = dept_metrics(test, full), dept_metrics(test, dep_only)
    lat = [x["llm"]["latency_ms"] for x in full if not x["llm"]["cached"]]
    c = config.load()["llm_core"]
    draft = all(r.get("labeled_by") == "claude_draft" for r in test)
    if a.dev:
        out_note = "dev: отложенная выборка из эталона (leave-one-out), не тест"
    out = {"label": f"{c['model_name']} + правила (после замены прежней системы)", "model": c["model_name"], "model_file": c["model_file"], "llama_cpp_build": c["llama_cpp_build"],
           "prompt_version": c["prompt_version"], "test": {**m, "errors": errors(test, full)}, "no_rules": {**mp, "errors": errors(test, pure)},
           "big_event_abs_impact": config.load()["evaluate"]["big_event_abs_impact"], "reference_size": len(ref.rows),
           "mean_latency_s": (sum(lat) / len(lat) / 1000) if lat else None, "latency_n": len(lat),
           "departments": {"model_plus_rules": dm_full, "model_only": dm_model, "retried_share": sum(1 for x in full if x["details"]["departments"]["retried"]) / len(full),
                           "rule_added_share": sum(1 for x in full if x["details"]["departments"]["from_rules"]) / len(full)},
           "predictions": slim(test, full), "predictions_no_rules": slim(test, pure)}
    if a.dev:
        out["dev_note"] = out_note
    if draft:
        out["test_labels_note"] = ("Внимание: эталонные ответы тестовой выборки пока размечены черновиком Claude (claude_draft), а не людьми. "
                                   "Метрики предварительные; после ручной разметки замените data/test.csv и запустите scripts/evaluate_llm.py.")
    Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    if a.dev:
        base = {"test": m}
        print("DEV (эталон, leave-one-out): без сравнения с базой")
    else:
        base = json.loads((ROOT / "data" / "metrics_knn_baseline.json").read_text(encoding="utf-8"))
    keys = ["n", "f1_relevant", "recall_big", "n_big", "sign_accuracy", "tone_accuracy", "mae_impact", "dept_precision", "dept_recall", "needs_review_share"]
    print(f"\n{'метрика':22} {'LaBSE+правила':>14} {'Qwen+правила':>14} {'Qwen чистая':>14}")
    for k in keys:
        f = lambda v: "—" if v is None else (f"{v:.3f}" if isinstance(v, float) else str(v))
        print(f"{k:22} {f(base['test'][k]):>14} {f(m[k]):>14} {f(mp[k]):>14}")
    print("\nПОДРАЗДЕЛЕНИЯ (micro): " + "; ".join(f"{k}: P {v['micro']['precision']:.3f} R {v['micro']['recall']:.3f} F1 {v['micro']['f1']:.3f} главное {v['main_match']:.3f}"
          for k, v in (("модель+правила", dm_full), ("только модель", dm_model))))
    if lat:
        print(f"среднее время на новость: {sum(lat) / len(lat) / 1000:.1f} с (по {len(lat)} запросам к модели)")
    print("метрики сохранены ->", a.out)


if __name__ == "__main__":
    main()
