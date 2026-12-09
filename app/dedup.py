"""Склейка дублей без нейросети: сходство заголовков (rapidfuzz) и сходство текстов по шинглам (Jaccard).
Новость из нескольких СМИ — одно событие: оригиналу добавляется источник, оценка считается один раз."""
import re

from rapidfuzz import fuzz

from . import config
from .preprocess import clean_text
from .retrieval import tokenize

_TAIL = re.compile(r"[.\s]*(?:фото|видео)(?:[,\s/]*(?:фото|видео))*\s*(?:\([^)]*\))?\s*$", re.I)
_WORD = re.compile(r"[a-zа-яөүңё0-9]+", re.I)


def norm_title(s: str) -> str:
    s = _TAIL.sub("", clean_text(s)).lower().replace("ё", "е")
    return " ".join(_WORD.findall(s))


def title_ratio(a: str, b: str) -> float:
    """Сходство заголовков 0…100."""
    return float(fuzz.ratio(norm_title(a), norm_title(b)))


def shingles(text: str, n: int | None = None, chars: int | None = None) -> set[str]:
    """Шинглы из n подряд идущих основ слов (стемминг, без стоп-слов): пересказы одной новости совпадают лучше, чем по словоформам."""
    c = config.load()["dedup"]
    n, chars = n or c["shingle_words"], chars or c["text_chars"]
    toks = tokenize((text or "")[:chars])
    if len(toks) < n:
        return {" ".join(toks)} if toks else set()
    return {" ".join(toks[i:i + n]) for i in range(len(toks) - n + 1)}


def jaccard(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def compare(title_a: str, text_a: str, title_b: str, text_b: str) -> dict:
    """{duplicate, reason, title_ratio, text_jaccard}. Дубль: заголовки похожи не меньше title_ratio или тексты (заголовок + начало) — не меньше text_jaccard."""
    c = config.load()["dedup"]
    tr = title_ratio(title_a, title_b)
    tj = jaccard(shingles(text_a), shingles(text_b))
    reason = "заголовки" if tr >= c["title_ratio"] else "тексты" if tj >= c["text_jaccard"] else ""
    return {"duplicate": bool(reason), "reason": reason, "title_ratio": round(tr, 1), "text_jaccard": round(tj, 3)}
