"""Подразделения: справочник (data/departments.yaml), блок для промпта, схема, чистка ответа модели, правила-связки (config/department_rules.yaml).
Названия служб нигде больше не хардкодятся: промпт, схема, проверка эталона, сайт и выгрузки берут их отсюда."""
import json
import re
from functools import lru_cache

import yaml

from . import config, rules

REASON_MIN, REASON_MAX = 5, 120


@lru_cache(maxsize=1)
def _load() -> dict:
    d = yaml.safe_load(open(config.ROOT / "data" / "departments.yaml", encoding="utf-8"))["departments"]
    by_id = {x["id"]: x for x in d}
    names = {}
    for x in d:
        for n in [x["name"], x["id"], *x.get("aliases", [])]:
            names[_key(n)] = x["id"]
    return {"list": d, "by_id": by_id, "names": names}


@lru_cache(maxsize=1)
def _rules() -> dict:
    return yaml.safe_load(open(config.ROOT / "config" / "department_rules.yaml", encoding="utf-8"))


def _key(s: str) -> str:
    return " ".join((s or "").lower().replace("ё", "е").split())


def all_departments() -> list[dict]:
    return _load()["list"]


def ids() -> list[str]:
    return [x["id"] for x in _load()["list"]]


def name(dep_id: str) -> str:
    return _load()["by_id"][dep_id]["name"]


def normalize(value: str) -> str | None:
    """Название (в том числе старое или сокращённое), id → id справочника; None, если такого нет."""
    return _load()["names"].get(_key(value))


def max_departments() -> int:
    return int(_rules()["max_departments"])


def prompt_block() -> str:
    """По строке на службу: «id — название: чем занимается» (собирается из справочника при запуске)."""
    return "\n".join(f"- {x['id']} — {x['name']}: {x['description']}" for x in all_departments())


def schema() -> dict:
    """Схема поля departments для response_format: массив объектов {id, reason}, id — из справочника, до max_departments."""
    return {"type": "array", "maxItems": max_departments(), "items": {
        "type": "object", "properties": {"id": {"type": "string", "enum": ids()},
                                         "reason": {"type": "string", "minLength": REASON_MIN, "maxLength": REASON_MAX}},
        "required": ["id", "reason"], "additionalProperties": False}}


# ----------------------------------------------------------------------------- чистка ответа модели
def clean(items) -> list[dict]:
    """[{id, reason}] → без неизвестных id и повторов, не больше max_departments. Служба без обоснования — ValueError (ответ невалиден)."""
    out, seen = [], set()
    for it in items or []:
        dep = it.get("id") if isinstance(it, dict) else None
        dep = normalize(dep) if dep else None
        if not dep or dep in seen:
            continue
        reason = " ".join(str(it.get("reason", "")).split())
        if len(reason) < REASON_MIN:
            raise ValueError(f"у подразделения «{dep}» нет обоснования")
        seen.add(dep)
        out.append({"id": dep, "reason": reason if len(reason) <= REASON_MAX else reason[: REASON_MAX - 1].rstrip() + "…"})
    return out[: max_departments()]


# ----------------------------------------------------------------------------- правила-связки
def rule_hits(title: str, text: str, info: dict | None = None) -> list[dict]:
    """Службы, которые «видят» правила: [{id, rule, reason}] по важности (порядок правил, затем порядок add)."""
    R = _rules()
    info = info or rules.analyze(title, text)
    full = rules.norm(title) + " " + rules.norm(text)[: R["scope_text_chars"]]
    hits = []
    for rule in R["rules"]:
        scope = rules.norm(title) if rule.get("scope") == "title" else full      # scope: title — только заголовок (шире — слишком много ложных срабатываний)
        if not rules._find(rule["any"], scope):
            continue
        ctx = rule.get("context")
        if ctx == "company" and not (info["company"] or info["sites"]):
            continue
        if ctx == "region" and not (info["anchors"] or info["company"] or info["sites"]):
            continue
        short = rule["label"].rsplit(" — ", 1)[0]
        for dep in rule["add"]:
            hits.append({"id": dep, "rule": rule["id"], "reason": f"правило: {short}"})
        for sub in rule.get("then", []):
            if rules._find(sub["any"], full if not sub.get("scope") == "title" else rules.norm(title)):
                for dep in sub["add"]:
                    hits.append({"id": dep, "rule": rule["id"], "reason": f"правило: {short}; {sub['label']}"})
    return hits


def keyword_hits(title: str, text: str) -> list[str]:
    """Службы по ключевым словам справочника (запасной сигнал, когда нет ни ответа модели, ни сработавших правил), самые частые первыми."""
    scope = rules.norm(title) + " " + rules.norm(text)[:600]
    counts = []
    for x in all_departments():
        n = len(rules._find([re.escape(k.replace("ё", "е")) for k in x.get("keywords", [])], scope))
        if n:
            counts.append((n, x["id"]))
    return [i for _, i in sorted(counts, key=lambda t: -t[0])]


def merge(model_items: list[dict], hits: list[dict]) -> list[dict]:
    """Ответ модели + правила: выбор модели не удаляется; недостающие службы по правилам — в конец (source = rule).
    Если вышло больше max_departments: первые (max − 1) от модели и самая важная по правилу."""
    mx = max_departments()
    have = [it["id"] for it in model_items]
    extra = []
    for h in hits:
        if h["id"] not in have and h["id"] not in [e["id"] for e in extra]:
            extra.append(h)
    out = [{"id": it["id"], "reason": it["reason"], "source": "llm"} for it in model_items]
    if extra:
        if len(out) + len(extra) > mx:       # не больше mx: от модели первые (mx − 1), остальное место — самым важным по правилам
            out = out[: mx - 1]
            extra = extra[: mx - len(out)]
        out += [{"id": e["id"], "reason": e["reason"], "source": "rule", "rule": e["rule"]} for e in extra]
    return finalize(out)


def finalize(items: list[dict]) -> list[dict]:
    return [{"id": it["id"], "name": name(it["id"]), "reason": it["reason"], "source": it.get("source", "llm"), "rank": i + 1,
             **({"rule": it["rule"]} if it.get("rule") else {})} for i, it in enumerate(items)]


def from_rules_only(hits: list[dict]) -> list[dict]:
    """Запасной вариант, когда модель не назвала ни одной службы (даже после повторного запроса)."""
    return merge([], hits)


def legacy(detail: list[dict]) -> str:
    """Старое поле departments: названия через «;» (для совместимости, фильтров и CSV)."""
    return ";".join(d["name"] for d in detail)


def names_to_ids(value: str, sep: str = ";") -> list[str]:
    """Строка названий из эталона → список id; неизвестное название — ValueError (эталон должен быть из справочника)."""
    out = []
    for part in [p.strip() for p in (value or "").split(sep) if p.strip()]:
        dep = normalize(part)
        if not dep:
            raise ValueError(f"подразделения «{part}» нет в справочнике")
        if dep not in out:
            out.append(dep)
    return out


def union_for_event(details_newest_first: list[list[dict]]) -> list[dict]:
    """Карточка события (несколько новостей об одном событии): объединение подразделений всех новостей.
    Порядок — по числу новостей, где служба указана (при равенстве — как в самой свежей новости); обоснование — из самой свежей новости."""
    count, first, best = {}, {}, {}
    for news_i, detail in enumerate(details_newest_first):
        for d in detail:
            count[d["id"]] = count.get(d["id"], 0) + 1
            first.setdefault(d["id"], (news_i, d["rank"]))
            best.setdefault(d["id"], d)                     # первая встреча = самая свежая новость
    order = sorted(count, key=lambda i: (-count[i], first[i]))
    return [{**best[i], "rank": n + 1, "news_count": count[i]} for n, i in enumerate(order)]


def parse_detail(raw, legacy_names: str = "") -> list[dict]:
    """departments_detail из БД (JSON) → список; у старых записей (только названия) обоснования нет — отдаём службы без причины."""
    try:
        d = json.loads(raw) if raw else []
    except ValueError:
        d = []
    if d:
        return d
    out = []
    for i, n in enumerate([p for p in (legacy_names or "").split(";") if p]):
        dep = normalize(n)
        if dep:
            out.append({"id": dep, "name": name(dep), "reason": "", "source": "llm", "rank": i + 1})
    return out
