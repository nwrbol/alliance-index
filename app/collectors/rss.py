"""RSS-ленты. Адреса лент — в config.yaml (live.rss_sources); при смене сайтов проверьте актуальность."""
import feedparser

from .. import config
from . import common


def collect() -> tuple[list[dict], dict]:
    cfg = config.load()["live"]
    items, status = [], {}
    for src in cfg["rss_sources"]:
        try:
            if not common.allowed(src["url"]):
                status[src["name"]] = "robots.txt запрещает"
                continue
            html = common.get(src["url"], use_cache_minutes=5)
            if html is None:
                status[src["name"]] = "недоступен"
                continue
            feed = feedparser.parse(html)
            n = 0
            for e in feed.entries[: cfg["max_per_source"]]:
                pub = ""
                if getattr(e, "published_parsed", None):
                    pub = "%04d-%02d-%02d" % e.published_parsed[:3]
                items.append({"title": e.get("title", ""), "text": e.get("summary", ""), "source": src["name"],
                              "url": e.get("link", ""), "published_at": pub})
                n += 1
            status[src["name"]] = f"ok ({n})"
        except Exception as ex:
            status[src["name"]] = f"ошибка: {type(ex).__name__}"
    return items, status
