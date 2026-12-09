"""Правила-модификаторы: статус события, масштаб (по числам), надёжность источника. Коэффициенты — в config.yaml."""
import re

from . import config
from .preprocess import extract_numbers, host_of


_KY_PAST = re.compile(r"(?<!\w)\w{3,}?(?:лды|лди|лду|лдү|нды|нди|нду|ндү|ды|ди|ду|дү|ты|ти|ту|тү|жатат|жатышат|жүрдү)(?!\w)")
_KY_LETTERS = re.compile(r"[ҮүӨөҢң]")


def _first(low: str, words: list[str]) -> int:
    """Позиция самого раннего слова из списка в тексте (или -1)."""
    hits = [low.find(w) for w in words]
    hits = [h for h in hits if h >= 0]
    return min(hits) if hits else -1


def status_factor(title: str, text: str) -> tuple[float, str, str]:
    """Принят/введён/закрыт → ×1.0; обсуждается/планируется → ×0.6; отменено/опровергнуто → ×0.
    Сначала смотрим заголовок (в нём обычно главный факт), потом начало текста. Если в одной строке есть и «случилось», и
    «планируется», решает то слово, что стоит раньше («Золото выросло. Банк предлагает инвестировать» — произошло)."""
    cfg = config.load()["modifiers"]["status"]
    for chunk, planned_words in ((title or "", cfg["planned_words"]), ((text or "")[:600], cfg["planned_words_text"])):
        low = chunk.lower().replace("ё", "е")
        if any(w in low for w in cfg["cancelled_words"]):
            return cfg["cancelled"], "cancelled", "Событие отменено или опровергнуто: влияние обнуляется"
        d, p = _first(low, cfg["done_words"]), _first(low, planned_words)
        if d < 0 and _KY_LETTERS.search(low) and _KY_PAST.search(low):
            d = _KY_PAST.search(low).start()      # кыргызский глагол в прошедшем времени
        if d >= 0 and (p < 0 or d < p):
            return cfg["done"], "done", "Событие уже произошло: влияние в полную силу"
        if p >= 0:
            cut = round((1 - cfg["planned"]) * 100)
            return cfg["planned"], "planned", f"Событие пока обсуждается или планируется: влияние ослаблено примерно на {cut}%"
    return cfg["done"], "unknown", "Статус события не указан: влияние не корректировалось"


STATUS_LABEL = {"done": "уже произошло", "planned": "пока обсуждается или планируется", "cancelled": "отменено или опровергнуто",
                "unknown": "не указан"}


def scale_factor(numbers: list[dict]) -> tuple[float, str]:
    """Масштаб по числам (баллы, %, часы, дни, суммы): коэффициент в пределах [min, max]."""
    cfg = config.load()["modifiers"]["scale"]
    best, best_txt = 1.0, None
    for n in numbers:
        for r in cfg["rules"]:
            if r["kind"] != n["kind"]:
                continue
            if ("gte" in r and n["value"] >= r["gte"]) or ("lt" in r and n["value"] < r["lt"]):
                if abs(r["factor"] - 1) > abs(best - 1):
                    best, best_txt = r["factor"], n["text"]
                break
    best = max(cfg["min"], min(cfg["max"], best))
    if best_txt is None:
        return 1.0, "Масштаб по числам в тексте не определён"
    return best, f"Масштаб по данным «{best_txt.strip()}» (×{best:.2f})"


def source_kind(source: str, url: str) -> str:
    cfg = config.load()["modifiers"]["source"]
    h = host_of(url) or (source or "").lower()
    s = (source or "").lower()
    for host in cfg["official_hosts"]:
        if host in h or host in s:
            return "official"
    for host in cfg["social_hosts"]:
        if host in h or host in s:
            return "social"
    return "media"


def source_factor(source: str, url: str, extra_sources: int = 0) -> tuple[float, str, str]:
    """Официальный ×1.0, крупное СМИ ×0.9, соцсети ×0.6; +0.1 за каждый дополнительный источник (максимум ×1.2)."""
    cfg = config.load()["modifiers"]["source"]
    kind = source_kind(source, url)
    f = min(cfg["max_factor"], cfg[kind] + cfg["extra_source_bonus"] * max(0, extra_sources))
    names = {"official": "официальный источник", "media": "СМИ", "social": "соцсети или мессенджер"}
    ph = f"Источник: {names[kind]} (×{f:.2f})"
    if extra_sources:
        ph += f", подтверждено ещё в {extra_sources} источн."
    return f, kind, ph


def is_gold_price_news(title: str, text: str) -> bool:
    low = ((title or "") + " " + (text or "")[:300]).lower()
    return any(p in low for p in config.load()["modifiers"]["gold_price_patterns"])


def apply_all(title, text, source, url, extra_sources=0) -> dict:
    sf, skey, sph = status_factor(title, text)
    nums = extract_numbers((title or "") + ". " + (text or ""))
    cf, cph = scale_factor(nums)
    rf, rkind, rph = source_factor(source, url, extra_sources)
    return {"status": {"factor": sf, "key": skey, "phrase": sph},
            "scale": {"factor": cf, "phrase": cph, "numbers": nums[:6]},
            "source": {"factor": rf, "kind": rkind, "phrase": rph},
            "total": sf * cf * rf}
