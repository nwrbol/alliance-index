#!/usr/bin/env python3
"""Единая точка входа: база → векторы эталона → (демо-данные) → планировщик → сервер.
Использование: python run.py [--port 8000] [--mode demo|live]"""
import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host")
    ap.add_argument("--port", type=int)
    ap.add_argument("--mode", choices=["demo", "live"], help="переопределяет mode из config.yaml")
    a = ap.parse_args()

    from app import config, db
    cfg = config.load()
    if a.mode:
        cfg["mode"] = a.mode
    db.init()
    print("[1/4] База данных готова:", config.path("db"))

    if not (config.path("model_dir") / "config.json").exists():
        print("Модель LaBSE не найдена — скачиваю (нужен интернет один раз)...")
        os.system(f'"{sys.executable}" "{ROOT / "scripts" / "download_model.py"}"')
    from app.reference import load_reference
    ref = load_reference()
    print(f"[2/4] Эталон: {len(ref.rows)} новостей, векторы готовы (кэш data/embeddings/)")
    print(f"[3/4] Режим: {cfg['mode']} (демо-данные загрузятся при старте сервера)")
    print("[4/4] Запускаю сайт: http://localhost:%d" % (a.port or cfg["server"]["port"]))
    import uvicorn
    uvicorn.run("app.api:app", host=a.host or cfg["server"]["host"], port=a.port or cfg["server"]["port"], log_level="info")


if __name__ == "__main__":
    main()
