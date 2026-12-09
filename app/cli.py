"""Оценка новостей из файла: python -m app.cli score input.csv -o output.csv
Вход: title,text,source,date (url — по желанию). Выход: все поля оценки + объяснение + соседи."""
import argparse
import csv
import json
import sys

from . import embedder
from .preprocess import model_text
from .scorer import Scorer, flat

csv.field_size_limit(10**9)
OUT_FIELDS = ["title", "source", "date", "relevant", "impact", "tone", "cat_econ", "cat_polit", "cat_social",
              "cat_tech", "cat_nature", "main_category", "departments", "explanation", "confidence", "needs_review",
              "neighbors"]


def score_file(src: str, dst: str) -> int:
    with open(src, encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        print("Входной файл пуст", file=sys.stderr)
        return 1
    scorer = Scorer()
    vecs = embedder.embed([model_text(r.get("title", ""), r.get("text", "")) for r in rows])
    with open(dst, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=OUT_FIELDS, quoting=csv.QUOTE_ALL, extrasaction="ignore")
        w.writeheader()
        for r, v in zip(rows, vecs):
            res = scorer.score(r.get("title", ""), r.get("text", ""), r.get("source", ""), r.get("url", ""),
                               r.get("date"), qvec=v)
            out = flat(res)
            out.update(title=r.get("title", ""), source=r.get("source", ""), date=r.get("date", ""),
                       neighbors=json.dumps([{k: n[k] for k in ("title", "similarity", "impact")} for n in res["neighbors"][:3]],
                                            ensure_ascii=False))
            w.writerow(out)
    print(f"Оценено {len(rows)} новостей -> {dst}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m app.cli")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sc = sub.add_parser("score", help="оценить новости из CSV")
    sc.add_argument("input")
    sc.add_argument("-o", "--output", default="scored.csv")
    a = ap.parse_args(argv)
    return score_file(a.input, a.output)


if __name__ == "__main__":
    sys.exit(main())
