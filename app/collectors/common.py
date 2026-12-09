"""Общее для сборщиков: вежливый HTTP (robots.txt, паузы, таймауты, кэш на диск)."""
import hashlib
import re
import time
import urllib.robotparser
from pathlib import Path
from urllib.parse import urlparse

import httpx

from .. import config

_last: dict[str, float] = {}
_robots: dict[str, urllib.robotparser.RobotFileParser] = {}


def cache_dir() -> Path:
    d = config.ROOT / "data" / "cache"
    d.mkdir(parents=True, exist_ok=True)
    return d


def allowed(url: str) -> bool:
    host = urlparse(url).netloc
    if host not in _robots:
        rp = urllib.robotparser.RobotFileParser()
        try:
            r = httpx.get(f"https://{host}/robots.txt", timeout=config.load()["live"]["timeout_seconds"])
            rp.parse(r.text.splitlines() if r.status_code == 200 else [])
        except Exception:
            rp.parse([])
        _robots[host] = rp
    return _robots[host].can_fetch(config.load()["live"]["user_agent"], url)


def get(url: str, use_cache_minutes: int = 10) -> str | None:
    """Скачивает страницу вежливо; возвращает None при запрете robots.txt или ошибке."""
    cfg = config.load()["live"]
    if not allowed(url):
        return None
    p = cache_dir() / (hashlib.sha1(url.encode()).hexdigest()[:16] + ".html")
    if p.exists() and time.time() - p.stat().st_mtime < use_cache_minutes * 60:
        return p.read_text(encoding="utf-8", errors="replace")
    host = urlparse(url).netloc
    wait = cfg["pause_seconds"] - (time.time() - _last.get(host, 0))
    if wait > 0:
        time.sleep(wait)
    _last[host] = time.time()
    try:
        r = httpx.get(url, timeout=cfg["timeout_seconds"], headers={"User-Agent": cfg["user_agent"]}, follow_redirects=True)
        if r.status_code != 200:
            return None
        p.write_text(r.text, encoding="utf-8")
        return r.text
    except Exception:
        return None


def extract_article(html: str, url: str) -> tuple[str, str, str]:
    """(title, text, date YYYY-MM-DD или '') через trafilatura."""
    import trafilatura
    meta = trafilatura.extract_metadata(html, default_url=url)
    text = trafilatura.extract(html, url=url, include_comments=False) or ""
    return (meta.title if meta and meta.title else ""), text, (meta.date[:10] if meta and meta.date else "")
