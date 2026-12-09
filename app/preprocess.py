"""Предобработка: текст для модели, язык, дубли, числа."""
import re
from difflib import SequenceMatcher
from urllib.parse import urlparse, urlunparse, parse_qsl, urlencode

from . import config


def clean_text(s: str) -> str:
    s = re.sub(r"^\[[^\]]{2,20}\]\s*", "", (s or "").strip())  # служебные метки вроде [economist]
    return re.sub(r"[ \t\r\f\v]+", " ", s)


def model_text(title: str, text: str) -> str:
    """Заголовок + первые 2 абзаца (LaBSE читает ~256 токенов, поэтому ещё и обрезка по символам)."""
    title = clean_text(title)
    paras = [p.strip() for p in re.split(r"\n\s*\n|\n", clean_text(text)) if p.strip()]
    body = " ".join(paras[:2])
    return (title + ". " + body)[: config.load()["model"]["max_chars"]].strip()


def detect_lang(text: str) -> str:
    """ru / ky / en — по алфавиту (без внешних библиотек)."""
    t = (text or "")[:1500]
    cyr = len(re.findall(r"[А-Яа-яЁё]", t))
    lat = len(re.findall(r"[A-Za-z]", t))
    if lat > cyr * 2 and lat > 20:
        return "en"
    if len(re.findall(r"[ҮүӨөҢң]", t)) >= 3:
        return "ky"
    return "ru"


def norm_url(u: str) -> str:
    p = urlparse((u or "").strip())
    # метки отслеживания не часть адреса статьи (utm_*, fbclid, yclid, gclid, ?from=rss); якорь (#...) отбрасывается ниже
    q = [(k, v) for k, v in parse_qsl(p.query) if not (k.lower().startswith("utm_") or k.lower() in ("fbclid", "yclid", "gclid", "from", "ref"))]
    host = p.netloc.lower().removeprefix("www.")
    return urlunparse((p.scheme or "https", host, p.path.rstrip("/") or "/", "", urlencode(q), ""))


def host_of(u: str) -> str:
    return urlparse(u or "").netloc.lower().removeprefix("www.")


def is_duplicate(a_title: str, b_title: str, threshold: float = 0.9) -> bool:
    """Заголовки похожи ≥ 90 % (порог — часть определения дубля из ТЗ)."""
    return SequenceMatcher(None, clean_text(a_title).lower(), clean_text(b_title).lower()).ratio() >= threshold


_NUM = r"(\d+(?:[ \u00a0]\d{3})*(?:[.,]\d+)?)"


def _f(s: str) -> float:
    return float(s.replace("\u00a0", "").replace(" ", "").replace(",", "."))


def extract_numbers(text: str) -> list[dict]:
    """Баллы, %, часы, дни, суммы (в млн USD) — для модификатора масштаба."""
    t = text or ""
    rate = config.load()["modifiers"]["scale"]["usd_kgs_rate"]
    out = []
    for m in re.finditer(_NUM + r"\s*(?:%|процент)", t):
        out.append({"kind": "percent", "value": _f(m.group(1)), "text": m.group(0)})
    for m in re.finditer(_NUM + r"\s*(?:дн(?:я|ей|ь)|суток|сутки)", t, re.I):
        out.append({"kind": "days", "value": _f(m.group(1)), "text": m.group(0)})
    for m in re.finditer(_NUM + r"\s*час", t, re.I):
        out.append({"kind": "hours", "value": _f(m.group(1)), "text": m.group(0)})
    for m in re.finditer(_NUM + r"\s*балл", t, re.I):
        out.append({"kind": "points", "value": _f(m.group(1)), "text": m.group(0)})
    # суммы: «$300 млн», «300 млн долларов», «34 млн сомов», «1 млрд сомов»
    for m in re.finditer(r"(\$|USD)\s?" + _NUM + r"\s*(млн|млрд|тыс)?", t, re.I):
        out.append({"kind": "money_mln_usd", "value": _mln(_f(m.group(2)), m.group(3)), "text": m.group(0)})
    for m in re.finditer(_NUM + r"\s*(млн|млрд|тыс\.?)\s*(долл|usd|\$)", t, re.I):
        out.append({"kind": "money_mln_usd", "value": _mln(_f(m.group(1)), m.group(2)), "text": m.group(0)})
    for m in re.finditer(_NUM + r"\s*(млн|млрд|тыс\.?)?\s*сом", t, re.I):
        out.append({"kind": "money_mln_usd", "value": _mln(_f(m.group(1)), m.group(2)) / rate, "text": m.group(0)})
    return out


def _mln(v: float, unit) -> float:
    unit = (unit or "").lower().rstrip(".")
    return v * 1000 if unit == "млрд" else v if unit == "млн" else v / 1000 if unit.startswith("тыс") else v / 1e6
