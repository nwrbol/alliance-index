"""Сборка подсказки для Qwen: системная инструкция (app/prompts/system_ru.txt) + примеры из эталона + новость; схема ответа.
Примеры берутся ТОЛЬКО из эталона (split = reference): тестовые новости в подсказку не попадают (проверка в build_examples)."""
import csv
import json
import re
from functools import lru_cache

from . import config, departments
from .preprocess import clean_text

PROMPTS = config.ROOT / "app" / "prompts"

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
        "departments": departments.schema(),
        "status": {"type": "string", "enum": STATUSES},
        "explanation": {"type": "string", "maxLength": EXPLANATION_MAX},
    },
    "required": ["relevant", "impact", *CAT_KEYS, "departments", "status", "explanation"],
    "additionalProperties": False,
}


@lru_cache(maxsize=1)
def system_prompt() -> str:
    """Инструкция из app/prompts/system_ru.txt; блок {{DEPARTMENTS}} собирается из data/departments.yaml."""
    return (PROMPTS / "system_ru.txt").read_text(encoding="utf-8").replace("{{DEPARTMENTS}}", departments.prompt_block()).strip()


def short_text(text: str, limit: int) -> str:
    """Первые 1–2 предложения, не длиннее limit символов."""
    t = re.sub(r"\s+", " ", clean_text(text)).strip()
    if len(t) <= limit:
        return t
    cut = t[:limit]
    m = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    return (cut[: m + 1] if m > limit * 0.4 else cut.rsplit(" ", 1)[0] + "…").strip()


_TAIL_WORDS = {"до", "на", "в", "во", "и", "из", "для", "по", "с", "со", "к", "от", "за", "а", "но", "что", "как", "о", "об", "при", "без"}


def short_reason(text: str | None, words: int = 8) -> str:
    """Обоснование примера для подсказки: не длиннее words слов (длинные примеры «учат» модель писать длинно, а токен на процессоре дорог):
    сначала до первого тире/запятой/точки с запятой, если осталось хотя бы 3 слова; иначе первые words слов."""
    t = " ".join((text or "").split()).rstrip(".")
    if len(t.split()) <= words:
        return t
    for sep in (" — ", ", ", "; "):
        head = t.split(sep)[0]
        if 3 <= len(head.split()) <= words:
            return head
    cut = t.split()[:words]
    while len(cut) > 3 and (cut[-1].lower() in _TAIL_WORDS or cut[-1].isdigit()):     # не заканчивать на предлоге или числе: «…до 2»
        cut.pop()
    return " ".join(cut)


def example_departments(ref: dict) -> list[dict]:
    """Подразделения примера в формате ответа: [{id, reason}]. Обоснования — из departments_detail эталона; если их нет, берётся пометка по справочнику."""
    detail = {}
    try:
        detail = {d["id"]: d["reason"] for d in json.loads(ref.get("departments_detail") or "[]")}
    except ValueError:
        pass
    out = []
    for dep in departments.names_to_ids(ref.get("departments") or ""):
        out.append({"id": dep, "reason": short_reason(detail.get(dep)) or f"затронута: {departments.name(dep)}"})
    return out[: departments.max_departments()]


def example_answer(ref: dict) -> dict:
    """Оценка команды из эталона в формате схемы (без status: его в эталоне нет)."""
    out = {"relevant": ref["relevant"], "impact": ref["impact"]}
    for k in CAT_KEYS:
        out[k] = ref[k]
    out["departments"] = example_departments(ref)
    out["explanation"] = short_text(ref.get("explanation") or "", EXPLANATION_MAX)
    return out


def _json(d: dict) -> str:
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


# ----------------------------------------------------------------------------- компактная грамматика
def to_grammar(schema: dict | None = None) -> str:
    """GBNF-грамматика (llama.cpp) по той же JSON-схеме: ключи в порядке required, БЕЗ пробелов и переводов строк.
    Схема через response_format разрешает «красивый» JSON с отступами: это лишние десятки токенов на каждый ответ, а на процессоре токен стоит ~0,16 с."""
    schema = schema or SCHEMA
    rules: dict[str, str] = {}

    def lit(s: str) -> str:
        return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'

    def build(node: dict, name: str) -> str:
        t = node["type"]
        if t == "integer":
            vals = [str(v) for v in range(node.get("minimum", 0), node.get("maximum", 9) + 1)]
            if "enum" in node:
                vals = [str(v) for v in node["enum"]]
            rules[name] = " | ".join(lit(v) for v in vals)
        elif t == "string" and "enum" in node:
            rules[name] = " | ".join(lit('"' + v + '"') for v in node["enum"])
        elif t == "string":
            lo, hi = node.get("minLength", 0), node.get("maxLength", 300)
            rules["char"] = r'[^"\\\x7F\x00-\x1F] | "\\" ["\\/bfnrt]'
            rules[name] = f'"\\"" char{{{lo},{hi}}} "\\""'
        elif t == "array":
            item = build(node["items"], name + "-item")
            lo, hi = node.get("minItems", 0), node.get("maxItems", 8)
            body = f'{item} ("," {item}){{{max(lo - 1, 0)},{hi - 1}}}'
            rules[name] = f'"[" {body} "]"' if lo >= 1 else f'"[" ({body})? "]"'
        elif t == "object":
            parts = [lit('"' + k + '":') + " " + build(node["properties"][k], f"{name}-{k}".replace("_", "-")) for k in node.get("required", list(node["properties"]))]
            rules[name] = '"{" ' + ' "," '.join(parts) + ' "}"'
        return name

    build(schema, "root")
    return "\n".join(f"{k} ::= {v}" for k, v in rules.items())
