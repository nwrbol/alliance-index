#!/usr/bin/env python3
"""Обоснования подразделений для постоянного набора примеров (data/fewshot_core.csv) — написаны вручную, а не моделью: эти примеры
всегда попадают в подсказку и задают образец (1–3 службы, фраза привязана к факту новости). Пишет в reference.csv → departments_detail."""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app import config, departments as D  # noqa: E402

csv.field_size_limit(10**9)
CORE = {
    "n0229": {"finance": "ущерб от мародёров свыше $15 млн — убытки и расчёты", "security": "мародёры вывозят имущество — охрана объекта не удержала",
              "management": "тяжёлый инцидент на активе — нужны решения по защите и ущербу"},
    "n0194": {"management": "карантин остановил месторождение — решения по срокам работы", "mine": "добыча встала из-за карантина",
              "medical": "карантин и риск заражения — контроль здоровья на вахте", "hse": "нужны меры безопасности для людей на объекте",
              "hr": "вахтовые графики и смены под вопросом"},
    "n0415": {"logistics": "ограничено движение на перевале — грузы на рудник задержатся", "camp": "смена вахты и перевозка людей под угрозой",
              "hr": "вахтовые графики могут сдвинуться"},
    "n0501": {"logistics": "бензин дорожает — вырастут расходы на доставку", "finance": "топливо подорожало на 70% — рост затрат"},
    "n0443": {"finance": "рекорд цен на золото повышает выручку от продажи"},
    "n0285": {"management": "запуск фабрики — ключевое событие проекта", "zif": "фабрика начинает переработку руды и выпуск золота",
              "gr_pr": "запуск идёт на фоне общественного внимания — нужна коммуникация"},
    "n0266": {"management": "указ меняет условия для недропользователей", "gr_pr": "нужен диалог с властью об условиях разработки недр",
              "finance": "риск пересмотра прав и платежей"},
}


def main():
    path = config.path("reference")
    with open(path, encoding="utf-8", newline="") as f:
        rd = csv.DictReader(f)
        fields, rows = list(rd.fieldnames), list(rd)
    n = 0
    for r in rows:
        if r["id"] in CORE:
            ids = D.names_to_ids(r["departments"])
            assert set(ids) == set(CORE[r["id"]]), (r["id"], ids)
            r["departments_detail"] = json.dumps([{"id": i, "reason": CORE[r["id"]][i]} for i in ids], ensure_ascii=False)
            n += 1
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print("обновлено примеров:", n)


if __name__ == "__main__":
    main()
