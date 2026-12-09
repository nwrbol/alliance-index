"""Правила поверх соседей: маркеры критических событий и разворота, место (другой регион), чужие компании, благотворительность.
Все шаблоны и пороги — в config.yaml (раздел rules). Шаблон матчится с начала слова; текст в нижнем регистре, «ё» → «е»."""
import re
from functools import lru_cache

from . import config


def norm(s: str) -> str:
    return (s or "").lower().replace("ё", "е")


@lru_cache(maxsize=None)
def _rx(patterns: tuple) -> re.Pattern | None:
    if not patterns:
        return None
    return re.compile(r"(?<!\w)(?:" + "|".join(patterns) + ")", re.I)


def _find(patterns, text: str) -> list[str]:
    rx = _rx(tuple(p.replace("ё", "е") for p in patterns))   # шаблоны в конфиге уже в нижнем регистре (нельзя .lower(): сломает \W)
    return [m.group(0) for m in rx.finditer(text)] if rx else []


def _negated(text: str, start: int, window: int = 30) -> bool:
    """Перед маркером «не / нет / без / never» в пределах нескольких слов: «работа не будет остановлена»."""
    before = text[max(0, start - window): start]
    return bool(re.search(r"(?<!\w)(?:не|нет|ни|никто не|без|not|no|never|won't|wasn't|weren't)\s", before))


def _groups(groups: dict, text: str, skip_negated: bool = False) -> dict[str, list[str]]:
    out = {}
    for name, pats in groups.items():
        rx = _rx(tuple(p.replace("ё", "е") for p in pats))
        hits = [m.group(0) for m in rx.finditer(text) if not (skip_negated and _negated(text, m.start()))]
        if hits:
            out[name] = hits
    return out


def _cancel_ok(hit: str, title: str) -> bool:
    """«отменён/cancel» — разворот только для ограничений и работ; «снят/сняли» — не про должность."""
    R = config.load()["rules"]["reversal"]
    h = hit.lower()
    if h.startswith(("отмен", "cancel")):
        return bool(_find(R["cancel_context"], title))
    if h.startswith(("снят", "сняли")):
        return not _find(R["not_reversal"], title)
    return True


def analyze(title: str, text: str) -> dict:
    """Что нашли в новости: маркеры критического события и разворота, ориентиры (компания/трасса), место, чужие компании, благотворительность."""
    R = config.load()["rules"]
    t_title = norm(title)
    t_text = norm(text)
    scope = t_title + " " + t_text[: R["scope_text_chars"]]       # для маркеров: заголовок + начало текста
    whole = t_title + " " + t_text[:4000]                         # для ориентиров: вся новость
    crit = _groups(R["critical"]["groups"], scope, skip_negated=True)
    if _find(R["denial"], scope):                                  # «опровергла», «слухи», «фейк» — события не было
        crit = {}
    rev = _groups(R["reversal"]["groups"], t_title)               # разворот — это факт заголовка (в тексте «видео снято» и т. п. ложные)
    rev = {g: [h for h in hits if _cancel_ok(h, t_title)] for g, hits in rev.items()}
    rev = {g: hits for g, hits in rev.items() if hits}
    head = t_title + " " + t_text[:200]                            # «о ком новость»: заголовок и первые строки
    anchors = _find(R["anchors"], whole)
    company = _find(R["company_names"], whole)
    company_head = _find(R["company_names"], head)
    sites = _find(R["site_nouns"], scope)
    regions = _find(R["other_regions"], t_title + " " + t_text[:600])
    others = _find(R["other_companies"], head)
    charity = _find(R["charity"], scope)
    info = {"critical": crit, "reversal": rev, "anchors": sorted(set(anchors)), "company": sorted(set(company)), "company_head": sorted(set(company_head)),
            "sites": sorted(set(sites)), "regions": sorted(set(regions)), "other_companies": sorted(set(others)),
            "charity": sorted(set(charity))}
    info["gate"] = gate(info)
    return info


def gate(info: dict) -> dict | None:
    """Блокировки (приоритет выше маркеров):
    • другой регион (Нарын, Баткен, Иссык-Куль, Ош) без компании и трассы Бишкек — Талас → не касается;
    • чужая компания («Кумтор», Centerra…) без своей → не касается или |влияние| ≤ 1;
    • благотворительность → |влияние| ≤ 1 (без своей компании — не касается)."""
    cap = config.load()["rules"]["other_cap"]
    if info["regions"] and not info["anchors"]:
        return {"kind": "region", "cap": 0, "why": "другой регион (" + ", ".join(info["regions"][:2]) + ") и нет ни компании, ни трассы Бишкек — Талас"}
    if info["other_companies"] and not info["company_head"]:
        return {"kind": "other_company", "cap": cap, "why": "дела другой компании (" + ", ".join(info["other_companies"][:2]) + ")"}
    if info["charity"]:
        return {"kind": "charity", "cap": cap if info["anchors"] else 0, "why": "благотворительность"}
    return None


def critical_applies(info: dict) -> bool:
    """Критическое событие: есть маркер и (компания или слово «предприятие/рудник/месторождение…»), и нет блокировки."""
    return bool(info["critical"]) and bool(info["company"] or info["sites"]) and not info["gate"]


def reversal_applies(info: dict) -> bool:
    """Разворот (снят, отменён, возобновлены, восстановлены): плюс. Критический маркер в той же новости приоритетнее,
    если нет явного слова-разворота «снят/отменён/возобновлены…»: берём разворот (последнее состояние)."""
    return bool(info["reversal"]) and not info["gate"]


def critical_impact(info: dict, knn_strength: float) -> int:
    c = config.load()["rules"]["critical"]
    base = max(c["min_abs_impact"], int(round(knn_strength)))
    extra = max(0, len(info["critical"]) - 1) * c["extra_group_bonus"]
    return -min(5, base + extra)


def reversal_impact(knn_strength: float) -> int:
    r = config.load()["rules"]["reversal"]
    return max(r["min_abs_impact"], min(5, int(round(knn_strength * r["strength_factor"]))))


def event_phrase(info: dict) -> str:
    """Короткое название события из найденных групп маркеров: «поджог или пожар, остановка работ»."""
    names = list(info["critical"]) or list(info["reversal"])
    return ", ".join(names)
