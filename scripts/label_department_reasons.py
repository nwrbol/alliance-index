#!/usr/bin/env python3
"""Дописывает обоснования подразделений (reference.csv → колонка departments_detail: [{id, reason}]) для новостей эталона с relevant = 1.
Подразделения и их порядок — разметка команды, меняется только обоснование: короткая фраза, привязанная к факту новости. Обоснования пишет
Qwen по тексту новости, объяснению команды и описанию службы (черновик, как и вся разметка эталона: проверьте выборочно).
Прерванный прогон продолжается с того места, где остановился. Нужен запущенный llama-server.
Запуск: python scripts/label_department_reasons.py [--limit N] [--redo]"""
import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app import config, departments as D, llm_server  # noqa: E402
from app.llm_client import Client  # noqa: E402
from app.preprocess import clean_text  # noqa: E402

csv.field_size_limit(10**9)
SYSTEM = ("Ты помогаешь размечать новости для золотодобывающей компании «Альянс Алтын» (месторождение Джеруй, Таласская область). "
          "Команда уже выбрала подразделения, которых касается новость. Для КАЖДОГО из них напиши обоснование: одну короткую фразу (до 12 слов), "
          "привязанную к конкретному факту из новости и показывающую, что этой службе придётся делать или чем рисковать. "
          "Общие слова вроде «влияет на работу» не подходят. Пример: «перевал закрыт — грузы на рудник не дойдут». Ответь только JSON по схеме.")


def schema(ids):
    return {"type": "object", "properties": {"reasons": {"type": "array", "minItems": len(ids), "maxItems": len(ids), "items": {
        "type": "object", "properties": {"id": {"type": "string", "enum": ids}, "reason": {"type": "string", "minLength": D.REASON_MIN, "maxLength": 110}},
        "required": ["id", "reason"], "additionalProperties": False}}}, "required": ["reasons"], "additionalProperties": False}


def ask(cl, row, ids):
    desc = "\n".join(f"- {i} — {D.name(i)}: {next(x['description'] for x in D.all_departments() if x['id'] == i)}" for i in ids)
    user = (f"Заголовок: {clean_text(row['title'])}\nТекст: {clean_text(row['text'])[:700]}\nОбъяснение команды: {row['explanation']}\n\n"
            f"Выбранные подразделения:\n{desc}\n\nНапиши обоснование для каждого.")
    for attempt in range(3):
        out = cl.chat([{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}], schema=schema(ids), max_tokens=400, seed_offset=attempt)
        try:
            data = json.loads(out["text"])["reasons"]
            got = {d["id"]: " ".join(d["reason"].split()) for d in data}
            if set(got) == set(ids) and all(len(v) >= D.REASON_MIN for v in got.values()):
                return [{"id": i, "reason": got[i]} for i in ids]
        except (ValueError, KeyError, TypeError):
            continue
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int)
    ap.add_argument("--redo", action="store_true", help="переписать и уже заполненные")
    a = ap.parse_args()
    if not llm_server.is_healthy() and not llm_server.start():
        sys.exit("Модель не запустилась (llm/llama-server.log)")
    path = config.path("reference")
    with open(path, encoding="utf-8", newline="") as f:
        rd = csv.DictReader(f)
        fields, rows = list(rd.fieldnames), list(rd)
    cl, done, failed = Client(), 0, []
    todo = [r for r in rows if r["split"] == "reference" and r["relevant"] == "1" and r["departments"] and (a.redo or not r.get("departments_detail"))]
    if a.limit:
        todo = todo[: a.limit]
    print(f"нужно обоснований: {len(todo)}", flush=True)

    def save():
        with open(path, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(rows)

    for i, r in enumerate(todo, 1):
        ids = D.names_to_ids(r["departments"])
        res = ask(cl, r, ids)
        if res is None:
            failed.append(r["id"])
            print(f"[{i}/{len(todo)}] {r['id']}: не получилось", flush=True)
            continue
        r["departments_detail"] = json.dumps(res, ensure_ascii=False)
        done += 1
        print(f"[{i}/{len(todo)}] {r['id']} {'; '.join(d['id'] + ': ' + d['reason'] for d in res)[:150]}", flush=True)
        if done % 20 == 0:
            save()
    save()
    print(f"готово: {done}; без обоснования: {failed}")


if __name__ == "__main__":
    main()
