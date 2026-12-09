"""Эталон: загрузка CSV (только строки split = reference) и BM25-поиск похожих новостей (вместо поиска по векторам)."""
import csv
from dataclasses import dataclass

from . import config
from .retrieval import Retriever

csv.field_size_limit(10**9)
CAT_COLS = ["cat_econ", "cat_polit", "cat_social", "cat_tech", "cat_nature"]
INT_COLS = ["relevant", "impact"] + CAT_COLS


def read_rows(path, only_split: str | None = None) -> list[dict]:
    rows = []
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if only_split and r.get("split") != only_split:
                continue
            for c in INT_COLS:
                r[c] = int(r[c] or 0)
            rows.append(r)
    return rows


@dataclass
class Reference:
    """Эталон: строки split = reference и BM25-поиск по ним."""
    rows: list
    retriever: Retriever

    def search(self, title: str, text: str, k: int, exclude_ids=(), exclude_urls=()) -> list[dict]:
        return self.retriever.search(title, text, k, exclude_ids, exclude_urls)


def load_reference(path=None) -> Reference:
    rows = read_rows(path or config.path("reference"), only_split="reference")
    return Reference(rows, Retriever(rows))
