#!/usr/bin/env python3
"""Приводит подразделения в data/reference.csv и data/test.csv к справочнику (data/departments.yaml): названия (в том числе старые и
сокращённые) → id через «;». В reference.csv добавляет колонку departments_detail (JSON: [{id, reason}] — обоснования для примеров в подсказке).
Пишет data/departments_report.md: сколько примеров на каждое подразделение. В тесте меняются только названия → id.
Повторный запуск безопасен: id остаются id. Запуск: python scripts/normalize_departments.py"""
import csv
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app import departments as D  # noqa: E402

csv.field_size_limit(10**9)
DATA = ROOT / "data"


def rewrite(path: Path, add_detail: bool) -> list[dict]:
    with open(path, encoding="utf-8", newline="") as f:
        rd = csv.DictReader(f)
        fields, rows = list(rd.fieldnames), list(rd)
    if add_detail and "departments_detail" not in fields:
        fields.insert(fields.index("departments") + 1, "departments_detail")
    for r in rows:
        r["departments"] = ";".join(D.names_to_ids(r.get("departments", "")))
        if add_detail:
            r.setdefault("departments_detail", "")
        if r["relevant"] == "1" and not r["departments"]:
            raise SystemExit(f"{path.name}: у новости {r['id']} relevant = 1, но подразделений нет")
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    return rows


def main():
    ref = rewrite(DATA / "reference.csv", True)
    test = rewrite(DATA / "test.csv", False)
    c_ref = Counter(i for r in ref if r["split"] == "reference" for i in r["departments"].split(";") if i)
    c_main = Counter(r["departments"].split(";")[0] for r in ref if r["departments"])
    c_test = Counter(i for r in test for i in r["departments"].split(";") if i)
    lines = ["# Подразделения: примеры в эталоне", "",
             "Эталон — `data/reference.csv` (строки `split = reference`), тест — `data/test.csv`. Названия приведены к справочнику `data/departments.yaml`; "
             "в таблице — число новостей, у которых служба отмечена командой; «главным» (первым в списке) — в скольких из них она стоит первой.", "",
             "| id | Подразделение | Эталон | из них главное | Тест | Примечание |", "|---|---|---|---|---|---|"]
    few = []
    for x in D.all_departments():
        n = c_ref[x["id"]]
        note = "**меньше 5 примеров — нужно добавить размеченных новостей**" if n < 5 else ""
        if n < 5:
            few.append((x["name"], n))
        lines.append(f"| {x['id']} | {x['name']} | {n} | {c_main[x['id']]} | {c_test[x['id']]} | {note} |")
    lines += ["", "## Подразделения, которым нужно добрать примеры (меньше 5 в эталоне)", ""]
    lines += [f"* {n} — {k} пример(ов)" for n, k in few] or ["Нет."]
    (DATA / "departments_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("эталон:", len(ref), "тест:", len(test), "; служб с < 5 примеров:", len(few))


if __name__ == "__main__":
    main()
