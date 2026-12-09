"""Общее для сборщиков: вежливый HTTP (robots.txt, паузы на хост, таймауты, понятный User-Agent). Ничего не обходим:
капчи, авторизацию и защиту от ботов не трогаем — такой источник получает статус «нет доступа»."""
import threading
import time
from dataclasses import dataclass
from urllib.parse import urlparse

import httpx

from .. import config
from . import robots

_last: dict[str, float] = {}
_host_lock = threading.Lock()


@dataclass
class Fetched:
    status: str            # ok | robots_denied | no_access | error
    http_code: int | None = None
    text: str = ""
    error: str = ""
    ms: int = 0
    url: str = ""


def user_agent() -> str:
    return config.load()["live"]["user_agent"]


def _pause(host: str) -> None:
    pause = config.load()["live"]["pause_seconds"]
    with _host_lock:
        wait = pause - (time.time() - _last.get(host, 0))
        _last[host] = time.time() + max(wait, 0)
    if wait > 0:
        time.sleep(wait)


def fetch(url: str, check_robots: bool = True) -> Fetched:
    """Одна вежливая загрузка. Статусы: robots_denied (запрещено robots.txt), no_access (401/403/429/451 — доступа нет, не обходим),
    error (сеть, таймаут, 4xx/5xx, сертификат), ok."""
    cfg = config.load()["live"]
    host = urlparse(url).netloc
    if check_robots and not robots.allowed(url, cfg["user_agent"], cfg["timeout_seconds"]):
        return Fetched("robots_denied", None, error="robots.txt запрещает этот адрес", url=url)
    _pause(host)
    t = time.time()
    try:
        r = httpx.get(url, timeout=cfg["timeout_seconds"], headers={"User-Agent": cfg["user_agent"], "Accept-Language": "ru,en;q=0.8"},
                      follow_redirects=True)
    except Exception as e:
        return Fetched("error", None, error=f"{type(e).__name__}: {str(e)[:160]}", ms=int((time.time() - t) * 1000), url=url)
    ms = int((time.time() - t) * 1000)
    if r.status_code in (401, 403, 429, 451):
        return Fetched("no_access", r.status_code, error=f"HTTP {r.status_code}: доступ закрыт, не обходим", ms=ms, url=str(r.url))
    if r.status_code != 200:
        return Fetched("error", r.status_code, error=f"HTTP {r.status_code}", ms=ms, url=str(r.url))
    enc = r.encoding if r.encoding and r.encoding.lower() != "iso-8859-1" else r.apparent_encoding
    r.encoding = enc
    return Fetched("ok", 200, text=r.text, ms=ms, url=str(r.url))


def extract_article(html: str, url: str) -> tuple[str, str, str]:
    """(title, text, date YYYY-MM-DD или '') через trafilatura."""
    import trafilatura
    meta = trafilatura.extract_metadata(html, default_url=url)
    text = trafilatura.extract(html, url=url, include_comments=False, favor_precision=True) or ""
    return ((meta.title if meta and meta.title else "").strip(), text.strip(), (meta.date[:10] if meta and meta.date else ""))
