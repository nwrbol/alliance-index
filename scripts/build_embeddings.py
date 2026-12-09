#!/usr/bin/env python3
"""Считает и кэширует векторы эталона в data/embeddings/ (пересчёт, если изменился reference.csv)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.reference import load_reference  # noqa: E402

if __name__ == "__main__":
    ref = load_reference(force="--force" in sys.argv)
    print(f"Эталон: {len(ref.rows)} новостей, векторы {ref.vecs.shape}")
