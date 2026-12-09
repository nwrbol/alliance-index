"""Парсеры сайтов без RSS (например, МЧС): список ссылок по CSS-селектору → страницы → trafilatura."""
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .. import config
from . import common


def collect() -> tuple[list[dict], dict]:
    cfg = config.load()["live"]
    items, status = [], {}
    for src in cfg["site_sources"]:
        try:
            html = common.get(src["url"], use_cache_minutes=10)
            if html is None:
                status[src["name"]] = "недоступен или запрещён robots.txt"
                continue
            soup = BeautifulSoup(html, "lxml")
            links = []
            for a in soup.select(src["link_selector"]):
                href = urljoin(src["url"], a.get("href", ""))
                if href not in links and href.rstrip("/") != src["url"].rstrip("/") and not href.rstrip("/").endswith("/news"):
                    links.append(href)
            n = 0
            for href in links[: cfg["max_per_source"]]:
                page = common.get(href, use_cache_minutes=60)
                if not page:
                    continue
                title, text, date = common.extract_article(page, href)
                if title and text:
                    items.append({"title": title, "text": text, "source": src["name"], "url": href, "published_at": date})
                    n += 1
            status[src["name"]] = f"ok ({n})"
        except Exception as ex:
            status[src["name"]] = f"ошибка: {type(ex).__name__}"
    return items, status
