"""Отсев явного шума до модели (спорт, шоу-бизнес, кино…). Консервативный: лучше лишний раз отправить новость в модель,
чем пропустить важную. Фильтр смотрит на раздел сайта в адресе статьи и на ключевые слова в ЗАГОЛОВКЕ; если в новости есть
компания, ориентиры (Талас, перевалы), отраслевые слова или маркеры критических событий — не отсеивает никогда."""
import re
from urllib.parse import urlparse

from . import config, rules


def check(title: str, text: str = "", url: str = "") -> dict | None:
    """None — отправлять в модель. Иначе {reason}: новость отсеяна как явный шум (оценка 0 по всем пунктам)."""
    c = config.load()["prefilter"]
    if not c.get("enabled"):
        return None
    info = rules.analyze(title, text)
    if info["company"] or info["anchors"] or info["sites"] or info["critical"] or info["gate"] or info["reversal"]:
        return None
    segs = [s.lower() for s in urlparse(url or "").path.split("/") if s]
    for seg in segs[:2]:
        if seg in set(c["skip_sections"]):
            return {"reason": f"раздел сайта «{seg}»"}
    t = rules.norm(title)
    for pat in c["skip_keywords"]:
        m = re.search(r"(?<!\w)(?:" + pat.replace("ё", "е") + ")", t)
        if m:
            return {"reason": f"явный шум по ключевому слову «{m.group(0)}»"}
    return None
