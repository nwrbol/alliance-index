#!/usr/bin/env python3
"""Проверка источников из config.yaml вживую (ничего не пишет в базу): адрес открывается, robots.txt разрешает, из ленты/страницы
извлекаются материалы, показатель читается. Запуск: python scripts/check_sources.py [--all] [--only часть_названия]
Без --all проверяются только включённые; с --all — и выключенные (чтобы понять, не починился ли источник)."""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app import indicators, live  # noqa: E402
from app.collectors import common  # noqa: E402


def check(src: dict) -> str:
    if src["type"] == "csv":
        last = indicators.read_csv_last(src["indicator"])
        return f"csv: {'последнее значение ' + str(last) if last else 'файла нет — нужен ручной ввод'}"
    if src["type"] in ("api", "xml"):
        fn = {"gold": indicators.fetch_gold, "usdkgs": indicators.fetch_usdkgs, "weather": indicators.fetch_weather}[src["indicator"]]
        try:
            v, d = fn()
            return f"ok: значение {v:g} на {d}"
        except Exception as e:
            return f"ОШИБКА {type(e).__name__}: {str(e)[:100]}"
    f = common.fetch(src["url"])
    if f.status != "ok":
        return f"{f.status.upper()} (HTTP {f.http_code}): {f.error[:100]}"
    cands = live.parse_rss(f.text) if src["type"] == "rss" else live.parse_list_page(f.text, f.url, src["link_selector"])
    if not cands:
        return "ПУСТО: страница открывается, но материалов не найдено (проверьте link_selector)"
    dated = sum(1 for c in cands if c["published_at"])
    return f"ok: материалов {len(cands)}, с датой в ленте {dated}; пример: «{(cands[0]['title'] or cands[0]['url'])[:60]}»"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--only")
    a = ap.parse_args()
    for s in live.sources(only_enabled=not a.all):
        if a.only and a.only.lower() not in s["name"].lower():
            continue
        flag = "" if s["enabled"] else " [выключен]"
        print(f"{s['group'][:18]:<18} {s['name'][:30]:<30}{flag:<11} {check(s)}")


if __name__ == "__main__":
    main()
