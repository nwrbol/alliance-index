#!/usr/bin/env python3
"""Скачивает LaBSE в models/LaBSE (нужен интернет один раз; дальше система работает офлайн)."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["HF_HUB_OFFLINE"] = "0"  # здесь интернет нужен

from app import config  # noqa: E402


def main():
    target = config.path("model_dir")
    if (target / "config.json").exists():
        print("Модель уже скачана:", target)
        return
    from sentence_transformers import SentenceTransformer
    name = config.load()["model"]["name"]
    print("Скачиваю", name, "...")
    m = SentenceTransformer(name, device="cpu")
    target.parent.mkdir(parents=True, exist_ok=True)
    m.save(str(target))
    print("Готово:", target)


if __name__ == "__main__":
    main()
