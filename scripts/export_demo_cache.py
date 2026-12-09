#!/usr/bin/env python3
"""Выгружает из кэша ответов (data/llm_cache.jsonl) ответы модели на демо-новости в data/llm_cache_demo.jsonl — этот файл лежит в репозитории,
поэтому демо открывается сразу, без сервера модели. Нужен после смены модели, версии подсказки (llm_core.prompt_version) или демо-набора:
сначала запустите сайт в демо-режиме с работающей моделью (очередь оценит новости), потом этот скрипт."""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app import config, llm_prompt  # noqa: E402
from app.llm_core import Scorer  # noqa: E402
from app.preprocess import clean_text, norm_url  # noqa: E402

csv.field_size_limit(10**9)


def main():
    cfg = config.load()
    sc = Scorer()
    demo = cfg["demo"]
    rows = [r for r in csv.DictReader(open(config.path("demo_news"), encoding="utf-8")) if demo["start"] <= r["date"] <= demo["end"]]
    out, missing = {}, 0
    for r in rows:
        title = clean_text(r["title"])                                              # как при приёме новости (pipeline.ingest)
        ex = sc.find_examples(title, r["text"], exclude_urls={norm_url(r["url"])})     # в демо новость не должна находить саму себя в эталоне
        key = sc.cache_key(llm_prompt.build_messages(title, r["text"], r["source"], r["date"], ex))
        hit = sc.cache.get(key)
        if hit:
            out[key] = hit
        else:
            missing += 1
    dst = ROOT / cfg["llm_core"]["cache_demo"]
    dst.write_text("".join(json.dumps(v, ensure_ascii=False) + "\n" for v in out.values()), encoding="utf-8")
    print(f"демо-новостей: {len(rows)}; ответов в кэше: {len(out)}; без ответа (отсеяны до модели, дубли или не оценены): {missing} -> {dst}")


if __name__ == "__main__":
    main()
