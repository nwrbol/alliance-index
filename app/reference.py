"""Эталон: загрузка CSV, векторы (с кэшем), поиск top-k соседей."""
import csv
import hashlib
import json
from dataclasses import dataclass

import numpy as np

from . import config, embedder
from .preprocess import model_text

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
    rows: list
    vecs: np.ndarray

    def search(self, qvec: np.ndarray, k: int, exclude_urls=(), exclude_ids=()) -> list[dict]:
        """Top-k соседей по косинусу (векторы нормализованы). Можно исключить свои же записи (leave-one-out)."""
        sims = self.vecs @ qvec
        order = np.argsort(-sims)
        out = []
        for i in order:
            r = self.rows[i]
            if r["url"] in exclude_urls or r["id"] in exclude_ids:
                continue
            out.append({"ref": r, "similarity": float(sims[i]), "rank": len(out) + 1})
            if len(out) >= k:
                break
        return out


def _cache_key(path) -> str:
    h = hashlib.sha1()
    h.update(open(path, "rb").read())
    h.update(config.load()["model"]["name"].encode())
    h.update(str(config.load()["model"]["max_chars"]).encode())
    return h.hexdigest()[:16]


def load_reference(path=None, force: bool = False) -> Reference:
    """Только строки split = reference. Векторы считаются один раз и кэшируются в data/embeddings/."""
    path = path or config.path("reference")
    rows = read_rows(path, only_split="reference")
    cache_dir = config.path("embeddings")
    cache_dir.mkdir(parents=True, exist_ok=True)
    key = _cache_key(path)
    f_npy, f_ids = cache_dir / f"ref_{key}.npy", cache_dir / f"ref_{key}.json"
    if not force and f_npy.exists() and f_ids.exists() and json.loads(f_ids.read_text()) == [r["id"] for r in rows]:
        return Reference(rows, np.load(f_npy))
    vecs = embedder.embed([model_text(r["title"], r["text"]) for r in rows])
    np.save(f_npy, vecs)
    f_ids.write_text(json.dumps([r["id"] for r in rows]))
    for old in cache_dir.glob("ref_*"):  # убираем устаревшие кэши
        if key not in old.name:
            old.unlink()
    return Reference(rows, vecs)
