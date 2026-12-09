"""Сборка подсказки для Qwen: системная инструкция (app/prompts/system_ru.txt) + примеры из эталона + новость; схема ответа.
Примеры берутся ТОЛЬКО из эталона (split = reference): тестовые новости в подсказку не попадают (проверка в build_examples)."""
import csv
import re
from functools import lru_cache

from . import config
from .preprocess import clean_text

PROMPTS = config.ROOT / "app" / "prompts"

# Справочник подразделений — Приложение 1 кейса (18 названий, как в эталоне)
DEPARTMENTS = [
    "Рудник", "ЗИФ", "Энергетика и ГЭС", "Дирекция по техническому состоянию активов", "Геотехническая служба",
    "Управление капитального строительства", "Закупки и логистика", "Финансы и экономика", "Управление персоналом",
    "Охрана труда и промышленная безопасность", "Экология", "GR и PR", "Служба безопасности", "ИТ и АСУ",
    "Дата-аналитика, инновации и методология", "Медицинская служба", "Вахтовый посёлок и АХЧ", "Руководство компании",
]
STATUSES = ["occurred", "planned", "discussed", "cancelled", "unknown"]
CAT_KEYS = ["cat_econ", "cat_polit", "cat_social", "cat_tech", "cat_nature"]
EXPLANATION_MAX = 300

# Схема ответа: llama-server превращает её в грамматику, поэтому модель не может вернуть невалидный JSON
SCHEMA = {
    "type": "object",
    "properties": {
        "relevant": {"type": "integer", "enum": [0, 1]},
        "impact": {"type": "integer", "minimum": -5, "maximum": 5},
        **{k: {"type": "integer", "minimum": 0, "maximum": 5} for k in CAT_KEYS},
        "departments": {"type": "array", "items": {"type": "string", "enum": DEPARTMENTS}, "maxItems": 6},
        "status": {"type": "string", "enum": STATUSES},
        "explanation": {"type": "string", "maxLength": EXPLANATION_MAX},
    },
    "required": ["relevant", "impact", *CAT_KEYS, "departments", "status", "explanation"],
    "additionalProperties": False,
}


@lru_cache(maxsize=1)
def system_prompt() -> str:
    return (PROMPTS / "system_ru.txt").read_text(encoding="utf-8").strip()


def short_text(text: str, limit: int) -> str:
    """Первые 1–2 предложения, не длиннее limit символов."""
    t = re.sub(r"\s+", " ", clean_text(text)).strip()
    if len(t) <= limit:
        return t
    cut = t[:limit]
    m = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    return (cut[: m + 1] if m > limit * 0.4 else cut.rsplit(" ", 1)[0] + "…").strip()


def example_answer(ref: dict) -> dict:
    """Оценка команды из эталона в формате схемы (без status: его в эталоне нет)."""
    out = {"relevant": ref["relevant"], "impact": ref["impact"]}
    for k in CAT_KEYS:
        out[k] = ref[k]
    out["departments"] = [d for d in (ref.get("departments") or "").split(";") if d]
    out["explanation"] = short_text(ref.get("explanation") or "", EXPLANATION_MAX)
    return out


def _json(d: dict) -> str:
    import json
    return json.dumps(d, ensure_ascii=False, separators=(",", ":"))


def format_example(i: int, ref: dict) -> str:
    c = config.load()["llm_core"]
    body = short_text(ref.get("text", ""), c["example_text_chars"])
    return (f"Пример {i}\nЗаголовок: {clean_text(ref['title'])}\n" + (f"Текст: {body}\n" if body else "")
            + f"Оценка команды: {_json(example_answer(ref))}")


def load_core_examples(reference_rows: list[dict]) -> list[dict]:
    """Постоянный набор (data/fewshot_core.csv: колонка ref_id) — строки эталона. Тестовых и неизвестных id там быть не может."""
    p = config.ROOT / config.load()["llm_core"]["fewshot_core"]
    if not p.exists():
        return []
    by_id = {r["id"]: r for r in reference_rows}
    out = []
    for row in csv.DictReader(open(p, encoding="utf-8")):
        if row["ref_id"] not in by_id:
            raise ValueError(f"{p.name}: id «{row['ref_id']}» нет среди строк эталона (split = reference)")
        out.append(by_id[row["ref_id"]])
    return out


def build_examples(found: list[dict], core: list[dict]) -> list[dict]:
    """found — результат BM25 (ref + bm25 + rank). Если подходящих меньше min_examples, добираем из постоянного набора.
    Возвращает список {ref, bm25, rank, source: 'bm25'|'core'}."""
    c = config.load()["llm_core"]
    for f in found:
        if f["ref"].get("split") not in (None, "reference"):
            raise ValueError("В примеры подсказки попала не эталонная строка (split != reference)")
    out = [{**f, "source": "bm25"} for f in found[: c["k_examples"]]]
    if len(out) < c["min_examples"]:
        have = {e["ref"]["id"] for e in out}
        for ref in core:
            if len(out) >= c["k_examples"]:
                break
            if ref["id"] not in have:
                out.append({"ref": ref, "bm25": 0.0, "rank": len(out) + 1, "source": "core"})
    return out


def build_messages(title: str, text: str, source: str, date: str, examples: list[dict]) -> list[dict]:
    c = config.load()["llm_core"]
    parts = []
    if examples:
        parts.append("Примеры оценок команды (похожие новости из эталона). Используй их как образец шкалы и стиля:\n")
        parts.append("\n\n".join(format_example(i + 1, e["ref"]) for i, e in enumerate(examples)))
        parts.append("\n")
    body = re.sub(r"[ \t]+", " ", clean_text(text)).strip()[: c["text_chars"]]
    parts.append("НОВОСТЬ ДЛЯ ОЦЕНКИ")
    if source:
        parts.append(f"Источник: {source}")
    if date:
        parts.append(f"Дата: {str(date)[:10]}")
    parts.append(f"Заголовок: {clean_text(title)}")
    if body:
        parts.append(f"Текст: {body}")
    parts.append("\nОцени эту новость. Ответь только JSON по схеме.")
    return [{"role": "system", "content": system_prompt()}, {"role": "user", "content": "\n".join(parts)}]
