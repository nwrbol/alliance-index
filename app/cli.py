"""Оценка новостей из файла: python -m app.cli score input.csv -o output.csv
Вход: title,text,source,date (url — по желанию). Выход: все поля оценки + объяснение + примеры из эталона, которые видела модель.
Нужен запущенный сервер модели (python run.py или python scripts/setup_llm.py); ответы кэшируются, повторный прогон быстрый."""
import argparse
import csv
import json
import sys
import time

from . import llm_server
from .llm_client import ModelBadOutput, ModelUnavailable
from .llm_core import Scorer, flat

csv.field_size_limit(10**9)
OUT_FIELDS = ["title", "source", "date", "relevant", "impact", "tone", "cat_econ", "cat_polit", "cat_social",
              "cat_tech", "cat_nature", "main_category", "departments", "explanation", "confidence", "needs_review",
              "method", "examples"]


def score_file(src: str, dst: str) -> int:
    with open(src, encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        print("Входной файл пуст", file=sys.stderr)
        return 1
    scorer = Scorer()
    if not llm_server.is_healthy():
        print("Сервер модели не отвечает — запускаю llama-server…")
        if not llm_server.start():
            print("Модель не запустилась. Установите её: python scripts/setup_llm.py (журнал: llm/llama-server.log)", file=sys.stderr)
            return 2
    n = 0
    with open(dst, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=OUT_FIELDS, quoting=csv.QUOTE_ALL, extrasaction="ignore")
        w.writeheader()
        for i, r in enumerate(rows, 1):
            t0 = time.time()
            try:
                res = scorer.score(r.get("title", ""), r.get("text", ""), r.get("source", ""), r.get("url", ""), r.get("date"))
            except (ModelUnavailable, ModelBadOutput) as e:
                print(f"[{i}/{len(rows)}] ошибка модели: {e}", file=sys.stderr)
                continue
            out = flat(res)
            out.update(title=r.get("title", ""), source=r.get("source", ""), date=r.get("date", ""),
                       examples=json.dumps([{k: e[k] for k in ("title", "bm25", "impact")} for e in res["examples"][:5]], ensure_ascii=False))
            w.writerow(out)
            n += 1
            print(f"[{i}/{len(rows)}] {res['impact']:+d} {'(кэш)' if res['llm']['cached'] else f'{time.time() - t0:.0f} с'}  {r.get('title', '')[:70]}")
    print(f"Оценено {n} из {len(rows)} новостей -> {dst}")
    return 0 if n == len(rows) else 3


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m app.cli")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sc = sub.add_parser("score", help="оценить новости из CSV")
    sc.add_argument("input")
    sc.add_argument("-o", "--output", default="scored.csv")
    co = sub.add_parser("collect-once", help="один живой цикл: каждый включённый источник по одному разу (проверка сбора)")
    co.add_argument("--only", help="часть названия источника")
    sub.add_parser("queue", help="обработать очередь оценки (новости, которые ждут модель)")
    sub.add_parser("rebuild-index-history", help="пересчитать архив для дашбордов: индекс по дням за архивные новости (та же функция index.compute)")
    a = ap.parse_args(argv)
    if a.cmd == "collect-once":
        return collect_once(a.only)
    if a.cmd == "queue":
        return run_queue()
    if a.cmd == "rebuild-index-history":
        from . import dashboard
        r = dashboard.rebuild_archive(progress=lambda d: print(f"  посчитано дней: {d}", flush=True))
        print(f"Архив: {r['news']} новостей, индекс по дням {r['from']} … {r['to']} ({r['days']} дней) -> {r['path']}")
        return 0
    return score_file(a.input, a.output)


def collect_once(only: str | None = None) -> int:
    from . import config, db, live
    config.load()["mode"] = "live"
    db.init()
    live.mark_interrupted()
    live.log_disabled_sources()
    col = live.Collector()
    for src in live.sources(only_enabled=True):
        if only and only.lower() not in src["name"].lower():
            continue
        r = col.run(src)
        print(f"{src['name']:<32} {r.get('status'):<14} " + ", ".join(f"{k}={v}" for k, v in r.items() if k not in ("source", "status")))
    print("Новости поставлены в очередь на оценку: python -m app.cli queue (или запустите сайт: python run.py --mode live)")
    return 0


def run_queue() -> int:
    from . import config, db, scoring_queue
    config.load()["mode"] = "live"
    db.init()
    if not llm_server.is_healthy() and not llm_server.start():
        print("Модель не запустилась (журнал: llm/llama-server.log)", file=sys.stderr)
        return 2
    n = scoring_queue.process_all(Scorer())
    scoring_queue.refresh()
    print(f"Оценено новостей из очереди: {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
