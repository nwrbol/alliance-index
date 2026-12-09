"""Обёртка над LaBSE. Модель грузится только из локальной папки models/ (без интернета)."""
import os

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

import numpy as np

from . import config

_model = None


def _load():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer
        d = config.path("model_dir")
        if not d.exists():
            raise RuntimeError(f"Модель не найдена в {d}. Выполните: python scripts/download_model.py")
        _model = SentenceTransformer(str(d), device="cpu")
    return _model


def is_loaded() -> bool:
    return _model is not None


def embed(texts, batch_size: int = 16) -> np.ndarray:
    """Нормализованные векторы (n, 768), float32. Косинус = скалярное произведение."""
    if isinstance(texts, str):
        texts = [texts]
    m = _load()
    v = m.encode(list(texts), batch_size=batch_size, normalize_embeddings=True, show_progress_bar=False)
    return np.asarray(v, dtype="float32")
