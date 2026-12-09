"""robots.txt в духе Google: группы по User-agent, самое длинное совпадение побеждает, поддерживаются * и $.
Стандартный urllib.robotparser здесь не подходит: правило «Disallow: /?» он превращает в «Disallow: /» и закрывает весь сайт."""
import re
import time
from urllib.parse import urlparse

import httpx


class Robots:
    def __init__(self, text: str, user_agent: str):
        groups, cur, seen_rule = [], None, False
        for line in text.splitlines():
            line = line.split("#")[0].strip()
            if ":" not in line:
                continue
            k, v = [x.strip() for x in line.split(":", 1)]
            k = k.lower()
            if k == "user-agent":
                if cur is None or seen_rule:
                    cur = {"agents": [], "rules": []}
                    groups.append(cur)
                    seen_rule = False
                cur["agents"].append(v.lower())
            elif k in ("allow", "disallow") and cur is not None:
                seen_rule = True
                if v:
                    cur["rules"].append((k == "allow", v))
        me = user_agent.lower()
        chosen = None
        for g in groups:
            if any(a != "*" and a in me for a in g["agents"]):
                chosen = g
        if chosen is None:
            chosen = next((g for g in groups if "*" in g["agents"]), None)
        self.rules = chosen["rules"] if chosen else []

    @staticmethod
    def _match(pat: str, path: str) -> bool:
        rx = re.escape(pat).replace(r"\*", ".*")
        if rx.endswith(r"\$"):
            rx = rx[:-2] + "$"
        return re.match(rx, path) is not None

    def can_fetch(self, url: str) -> bool:
        p = urlparse(url)
        path = (p.path or "/") + ("?" + p.query if p.query else "")
        best = None
        for allow, pat in self.rules:
            if self._match(pat, path):
                key = (len(pat), allow)
                if best is None or key > best[0]:
                    best = (key, allow)
        return True if best is None else best[1]


_cache: dict[str, tuple[float, Robots]] = {}
TTL = 6 * 3600


def allowed(url: str, user_agent: str, timeout: float = 15) -> bool:
    """False, если robots.txt запрещает этот адрес. Нет robots.txt (404) — разрешено; сайт не отвечает — разрешаем, но сам запрос тоже упадёт."""
    u = urlparse(url)
    key = f"{u.scheme}://{u.netloc}"
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < TTL:
        return hit[1].can_fetch(url)
    text = ""
    try:
        r = httpx.get(key + "/robots.txt", timeout=timeout, headers={"User-Agent": user_agent}, follow_redirects=True)
        if r.status_code == 200 and "text" in r.headers.get("content-type", "text"):
            text = r.text
    except Exception:
        pass
    rb = Robots(text, user_agent)
    _cache[key] = (time.time(), rb)
    return rb.can_fetch(url)
