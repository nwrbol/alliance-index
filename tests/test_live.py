"""Живой сбор и журнал: интервалы из конфига, статусы журнала, отсев старых новостей, дубли и эталон. Сеть и модель подменены."""
import csv
import io
from datetime import timedelta

import numpy as np
import pytest

from app import config, db, journal, live, pipeline, scheduler
from app.collectors.common import Fetched

REF_LAST = "2021-12-31"


class FakeScorer:
    def __init__(self, relevant=1, impact=-3):
        self.relevant, self.impact = relevant, impact

    def score(self, title, text, source="", url="", date=None, extra_sources=0, exclude_urls=(), qvec=None, overrides=None):
        cats = {c: 0 for c in ("econ", "polit", "social", "tech", "nature")}
        return {"relevant": self.relevant, "impact": self.impact if self.relevant else 0, "tone": "negative", "cats": cats, "main_category": "social",
                "departments": "", "method": "test", "explanation": "e", "confidence": "low", "needs_review": 0, "details": {}, "neighbors": []}


def rss(items):
    body = "".join(f"<item><title>{t}</title><link>{u}</link><description>{d}</description><pubDate>{p}</pubDate></item>" for t, u, d, p in items)
    return f'<?xml version="1.0"?><rss version="2.0"><channel><title>x</title>{body}</channel></rss>'


def article(title, date=None, text=None):
    text = text or ("Это достаточно длинный абзац новости про Талас и месторождение, чтобы извлечение текста сработало. " * 4)
    meta = f'<meta property="article:published_time" content="{date}">' if date else ""
    return f"<html><head><title>{title}</title>{meta}</head><body><article><h1>{title}</h1><p>{text}</p><p>{text}</p></article></body></html>"


@pytest.fixture
def env(tmp_path, monkeypatch):
    cfg = config.load()
    monkeypatch.setitem(cfg, "mode", "live")
    monkeypatch.setitem(cfg["paths"], "db_live", str(tmp_path / "live.db"))
    monkeypatch.setitem(cfg["live"], "reference_last_date", REF_LAST)
    monkeypatch.setitem(cfg["live"], "pause_seconds", 0)
    monkeypatch.setattr(live, "_ref_cache", {"urls": {"https://24.kg/ref-article"}})
    monkeypatch.setattr(live, "refresh_index", lambda: 0.0)

    def fake_embed(texts, batch_size=16):
        texts = [texts] if isinstance(texts, str) else texts
        out = []
        for t in texts:
            rng = np.random.default_rng(abs(hash(t)) % (2**32))
            v = rng.normal(size=768).astype("float32")
            out.append(v / np.linalg.norm(v))
        return np.array(out)
    monkeypatch.setattr(pipeline.embedder, "embed", fake_embed)
    db.init()
    return tmp_path


def src(**kw):
    s = {"name": "Тест", "group": "Новости КР", "type": "rss", "url": "https://t.kg/rss", "interval_minutes": 15, "enabled": True}
    s.update(kw)
    return s


def collector(pages, scorer=None):
    def fetch(url, check_robots=True):
        return pages.get(url) or Fetched("error", 404, error="HTTP 404", url=url)
    return live.Collector(scorer or FakeScorer(), fetcher=fetch)


def ok(text):
    return Fetched("ok", 200, text=text)


def rows(table, where=""):
    with db.session() as con:
        return [dict(r) for r in con.execute(f"SELECT * FROM {table} {where}")]


def test_old_news_not_scored_and_not_downloaded(env):
    downloaded = []
    pages = {"https://t.kg/rss": ok(rss([("Старая", "https://t.kg/old", "d", "Thu, 30 Dec 2021 10:00:00 +0000")]))}
    col = collector(pages)
    orig = col.fetch
    col.fetch = lambda u, check_robots=True: (downloaded.append(u), orig(u))[1]
    col.run_news(src())
    it = rows("fetch_items")
    assert [i["status"] for i in it] == ["older_than_reference"]
    assert "https://t.kg/old" not in downloaded and not rows("news")


def test_article_date_not_newer_than_reference_is_skipped(env):
    pages = {"https://t.kg/rss": ok(rss([("Без даты в ленте", "https://t.kg/a", "d", "")])),
             "https://t.kg/a": ok(article("Без даты в ленте", "2020-05-01"))}
    collector(pages).run_news(src())
    assert rows("fetch_items")[0]["status"] == "older_than_reference" and not rows("news")


def test_reference_url_is_already_seen(env):
    pages = {"https://t.kg/rss": ok(rss([("Из эталона", "https://24.kg/ref-article/", "d", "Wed, 01 Dec 2026 10:00:00 +0000")]))}
    collector(pages).run_news(src())
    it = rows("fetch_items")
    assert it[0]["status"] == "already_seen" and not rows("news")


def test_new_article_scored_and_logged(env):
    pages = {"https://t.kg/rss": ok(rss([("Новая новость про Талас", "https://t.kg/n1", "d", "Wed, 01 Dec 2026 10:00:00 +0000")])),
             "https://t.kg/n1": ok(article("Новая новость про Талас", "2026-12-01"))}
    r = collector(pages).run_news(src())
    assert r["status"] == "ok" and r["new"] == 1 and r["relevant"] == 1
    it = rows("fetch_items")[0]
    assert it["status"] == "scored" and it["impact"] == -3 and it["url"] == "https://t.kg/n1" and it["news_id"]
    run = rows("fetch_runs")[0]
    assert run["status"] == "ok" and run["items_found"] == 1 and run["items_new"] == 1 and run["items_relevant"] == 1 and run["source_group"] == "Новости КР"
    # повторный запуск: ту же ленту не плодим в журнале
    collector(pages).run_news(src())
    assert len(rows("fetch_items")) == 1


def test_not_relevant_status(env):
    pages = {"https://t.kg/rss": ok(rss([("Спорт", "https://t.kg/s", "d", "Wed, 01 Dec 2026 10:00:00 +0000")])),
             "https://t.kg/s": ok(article("Спорт", "2026-12-01"))}
    collector(pages, FakeScorer(relevant=0)).run_news(src())
    assert rows("fetch_items")[0]["status"] == "not_relevant" and rows("fetch_runs")[0]["items_relevant"] == 0


def test_duplicate_from_second_source_increments_counter(env):
    t = "Правительство объявило о запуске нового проекта в Таласской области"
    p1 = {"https://a.kg/rss": ok(rss([(t, "https://a.kg/1", "d", "Wed, 01 Dec 2026 10:00:00 +0000")])), "https://a.kg/1": ok(article(t, "2026-12-01"))}
    p2 = {"https://b.kg/rss": ok(rss([(t + ".", "https://b.kg/9", "d", "Wed, 01 Dec 2026 11:00:00 +0000")])), "https://b.kg/9": ok(article(t, "2026-12-01"))}
    collector(p1).run_news(src(name="A", url="https://a.kg/rss"))
    collector(p2).run_news(src(name="B", url="https://b.kg/rss"))
    dup = [i for i in rows("fetch_items") if i["status"] == "duplicate"]
    assert len(dup) == 1 and dup[0]["dup_of"]
    assert rows("news", f"WHERE id={dup[0]['dup_of']}")[0]["src_count"] == 2
    assert rows("fetch_runs", "WHERE source_name='B'")[0]["items_duplicate"] == 1


def test_extract_failed_and_partial_status(env):
    pages = {"https://t.kg/rss": ok(rss([("Битая", "https://t.kg/bad", "d", "Wed, 01 Dec 2026 10:00:00 +0000"),
                                         ("Хорошая новость про Талас", "https://t.kg/good", "d", "Wed, 01 Dec 2026 10:00:00 +0000")])),
             "https://t.kg/bad": ok("<html><body>x</body></html>"), "https://t.kg/good": ok(article("Хорошая новость про Талас", "2026-12-01"))}
    r = collector(pages).run_news(src())
    st = {i["url"]: i["status"] for i in rows("fetch_items")}
    assert st["https://t.kg/bad"] == "extract_failed" and st["https://t.kg/good"] == "scored"
    assert r["status"] == "partial"


def test_missing_date_uses_collect_date_with_note(env):
    pages = {"https://t.kg/rss": ok(rss([("Без даты", "https://t.kg/nd", "d", "")])), "https://t.kg/nd": ok(article("Без даты"))}
    collector(pages).run_news(src())
    it = rows("fetch_items")[0]
    assert it["status"] in ("scored", "not_relevant") and it["note"] == "date_from_collect"


def test_robots_denied_and_no_access_statuses(env):
    collector({"https://t.kg/rss": Fetched("robots_denied", None, error="robots.txt запрещает этот адрес")}).run_news(src())
    collector({"https://t.kg/rss": Fetched("no_access", 403, error="HTTP 403")}).run_news(src(name="M"))
    assert rows("fetch_runs", "WHERE source_name='Тест'")[0]["status"] == "robots_denied"
    assert rows("fetch_runs", "WHERE source_name='M'")[0]["status"] == "no_access"


def test_keyword_filter(env):
    pages = {"https://t.kg/rss": ok(rss([("Cats and dogs", "https://t.kg/c", "d", "Wed, 01 Dec 2026 10:00:00 +0000")])),
             "https://t.kg/c": ok(article("Cats and dogs", "2026-12-01", "Nothing here at all, only pets. " * 6))}
    collector(pages).run_news(src(keywords=["gold", "золот"]))
    assert rows("fetch_items")[0]["status"] == "not_relevant" and not rows("news")


def test_list_page_source(env):
    html = '<html><body><a href="/doc/1_a.html">Первая новость про Джеруй</a><a href="/other">меню</a><a href="/doc/2_b.html">x</a></body></html>'
    found = live.parse_list_page(html, "https://k.kg/", "a[href*='/doc/']")
    assert [c["url"] for c in found] == ["https://k.kg/doc/1_a.html", "https://k.kg/doc/2_b.html"]


def test_journal_csv_and_filters(env):
    pages = {"https://t.kg/rss": ok(rss([("Новая новость про Талас", "https://t.kg/n1", "d", "Wed, 01 Dec 2026 10:00:00 +0000")])),
             "https://t.kg/n1": ok(article("Новая новость про Талас", "2026-12-01"))}
    collector(pages).run_news(src())
    with db.session() as con:
        body = journal.items_csv(con, status="scored")
        assert journal.items(con, status="duplicate")["total"] == 0
        assert journal.items(con, relevant=1)["total"] == 1
    rdr = list(csv.DictReader(io.StringIO(body.lstrip("\ufeff"))))
    assert rdr[0]["url"] == "https://t.kg/n1" and rdr[0]["status"] == "оценено"


def test_offline_detection(env):
    for i in range(3):
        collector({f"https://s{i}.kg/rss": Fetched("error", None, error="ConnectError")}).run_news(src(name=f"S{i}", url=f"https://s{i}.kg/rss"))
    srcs = [src(name=f"S{i}", url=f"https://s{i}.kg/rss") for i in range(3)]
    cfg = config.load()
    import pytest as _p
    mp = _p.MonkeyPatch()
    mp.setitem(cfg, "sources", srcs)
    try:
        with db.session() as con:
            s = live.status_summary(con)
        assert s["offline"] is True and s["sources_working"] == 0
    finally:
        mp.undo()


def test_scheduler_intervals_come_from_config(env):
    cfg = config.load()
    sch = scheduler.build(FakeScorer())
    want = {s["name"]: s["interval_minutes"] for s in cfg["sources"] if s.get("enabled", True)}
    jobs = {j.id[len(scheduler.JOB_PREFIX):]: j for j in sch.get_jobs()}
    assert set(jobs) == set(want)
    for name, j in jobs.items():
        assert j.trigger.interval == timedelta(minutes=want[name])
        assert j.max_instances == 1 and j.coalesce is True
    assert all(not s.get("enabled", True) for s in cfg["sources"] if s["name"] not in want)
