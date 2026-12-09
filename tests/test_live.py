"""Живой сбор и журнал: интервалы из конфига, статусы журнала, отсев старых новостей, дубли и эталон. Сеть и модель подменены."""
import csv
import io
from datetime import timedelta

import pytest

from app import config, db, index, journal, live, scheduler, scoring_queue
from app.collectors.common import Fetched
from app.llm_client import ModelBadOutput, ModelUnavailable

REF_LAST = "2021-12-31"


class FakeScorer:
    def __init__(self, relevant=1, impact=-3):
        self.relevant, self.impact = relevant, impact

    """Вместо Qwen: готовая оценка (или ошибка модели) без сервера."""
    error = None

    def score(self, title, text, source="", url="", date=None, exclude_urls=(), **kw):
        if self.error:
            raise self.error
        cats = {c: 0 for c in ("econ", "polit", "social", "tech", "nature")}
        return {"relevant": self.relevant, "impact": self.impact if self.relevant else 0, "tone": "negative", "cats": cats, "main_category": "social",
                "departments": "Закупки и логистика;Руководство компании", "method": "llm", "explanation": "e",
                "departments_detail": [{"id": "logistics", "name": "Закупки и логистика", "reason": "перевал закрыт — грузы не дойдут", "source": "llm", "rank": 1},
                                       {"id": "management", "name": "Руководство компании", "reason": "правило: лицензия, госдоля", "source": "rule", "rank": 2,
                                        "rule": "license_state"}], "confidence": "low", "needs_review": 0, "details": {},
                "examples": [{"ref_id": "r1", "bm25": 3.2, "rank": 1, "source": "bm25"}],
                "llm": {"model": "Qwen3.5-4B", "build": "b0", "latency_ms": 5, "raw": "{}", "prompt_version": "v1", "status": "occurred"}}

    def is_cached(self, *a, **kw):
        return False


def rss(items):
    body = "".join(f"<item><title>{t}</title><link>{u}</link><description>{d}</description><pubDate>{p}</pubDate></item>" for t, u, d, p in items)
    return f'<?xml version="1.0"?><rss version="2.0"><channel><title>x</title>{body}</channel></rss>'


def article(title, date=None, text=None):
    if text is None:   # текст свой у каждого заголовка (одинаковый шаблонный текст склеивался бы как дубль), у одного заголовка — один и тот же
        import hashlib
        h = hashlib.md5(title.encode()).hexdigest()
        text = f"{title}. " + " ".join(f"сл{h[i % 20:i % 20 + 6]}{i}" for i in range(40)) + ". Абзац про Талас и месторождение, чтобы извлечение текста сработало."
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

    monkeypatch.setattr(scoring_queue, "refresh", lambda: None)
    db.init()
    return tmp_path


def src(**kw):
    s = {"name": "Тест", "group": "Новости КР", "type": "rss", "url": "https://t.kg/rss", "interval_minutes": 15, "enabled": True}
    s.update(kw)
    return s


class QCollector(live.Collector):
    """Сбор + синхронная обработка очереди (в бою очередь оценки работает фоновым потоком, сбор модель не ждёт)."""

    def __init__(self, fetcher, scorer, run_queue=True):
        super().__init__(fetcher=fetcher)
        self.scorer, self.run_queue = scorer, run_queue

    def run_news(self, src):
        r = super().run_news(src)
        if self.run_queue:
            scoring_queue.process_all(self.scorer)
        return r


def collector(pages, scorer=None, run_queue=True):
    def fetch(url, check_robots=True):
        return pages.get(url) or Fetched("error", 404, error="HTTP 404", url=url)
    return QCollector(fetch, scorer or FakeScorer(), run_queue)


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
    assert r["status"] == "ok" and r["new"] == 1
    it = rows("fetch_items")[0]
    assert it["status"] == "scored" and it["impact"] == -3 and it["url"] == "https://t.kg/n1" and it["news_id"] and it["relevant"] == 1
    run = rows("fetch_runs")[0]
    assert run["status"] == "ok" and run["items_found"] == 1 and run["items_new"] == 1 and run["source_group"] == "Новости КР"
    assert rows("prompt_examples")[0]["ref_id"] == "r1" and rows("scores")[0]["llm_model"] == "Qwen3.5-4B" and rows("news")[0]["score_status"] == "scored"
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


# ---------------------------------------------------------------- очередь оценки
def one_article(url="https://t.kg/q1", title="Новая новость про Талас"):
    return {"https://t.kg/rss": ok(rss([(title, url, "d", "Wed, 01 Dec 2026 10:00:00 +0000")])), url: ok(article(title, "2026-12-01"))}


def test_collect_queues_without_waiting_for_model(env):
    collector(one_article(), run_queue=False).run_news(src())
    it, news = rows("fetch_items")[0], rows("news")[0]
    assert it["status"] == "queued" and news["score_status"] == "queued" and not rows("scores")
    # индекс считается без неоценённых новостей и не ломается
    with db.session() as con:
        assert index.compute(con, "2026-12-02")["raw_sum"] == 0.0
        assert scoring_queue.stats(con)["queued"] == 1
    scoring_queue.process_all(FakeScorer())
    assert rows("fetch_items")[0]["status"] == "scored" and rows("news")[0]["score_status"] == "scored"
    with db.session() as con:
        assert index.compute(con, "2026-12-02")["raw_sum"] != 0.0


def test_model_unavailable_keeps_news_queued_and_site_works(env):
    sc = FakeScorer()
    sc.error = ModelUnavailable("connection refused")
    collector(one_article(), sc).run_news(src())
    assert rows("news")[0]["score_status"] == "queued" and rows("news")[0]["attempts"] == 0 and rows("fetch_items")[0]["status"] == "queued"
    assert scoring_queue.model_state()["available"] is False
    from fastapi.testclient import TestClient
    from app import api
    c = TestClient(api.app)
    assert c.get("/api/journal/items").status_code == 200 and c.get("/api/status").json()["queued"] == 1
    sc.error = None                                              # модель снова отвечает — очередь разбирается сама
    assert scoring_queue.process_all(sc) == 1 and rows("news")[0]["score_status"] == "scored"


def test_invalid_model_output_is_retried_then_error_with_text(env):
    sc = FakeScorer()
    sc.error = ModelBadOutput("невалидный JSON после 3 попыток")
    collector(one_article(), sc, run_queue=False).run_news(src())
    for _ in range(config.load()["llm_core"]["queue"]["max_attempts"]):
        assert scoring_queue.process_one(sc) == "error"
    n = rows("news")[0]
    assert n["score_status"] == "model_error" and "невалидный JSON" in n["queue_error"]
    it = rows("fetch_items")[0]
    assert it["status"] == "model_error" and "невалидный JSON" in it["note"]
    assert scoring_queue.process_one(sc) == "empty"               # больше не пытаемся бесконечно
    with db.session() as con:
        assert journal.item_detail(con, it["id"])["status_label"] == "ошибка модели"


def test_critical_news_gets_emergency_flag_without_model(env):
    t = "Неизвестные подожгли здание рудника «Джеруй»"
    collector(one_article("https://t.kg/fire", t), run_queue=False).run_news(src())
    with db.session() as con:
        p = scoring_queue.pending_critical(con, "2026-12-31")
        assert len(p) == 1 and p[0]["title"] == t and p[0]["emergency"]["groups"]
        row = journal.items(con)["items"][0]
        assert row["critical_pending"] is True and row["impact"] is None          # число влияния не выдумываем
        assert "критичного" in journal.item_detail(con, row["id"])["reason"] or "критического" in journal.item_detail(con, row["id"])["reason"]
    from fastapi.testclient import TestClient
    from app import api
    ev = TestClient(api.app).get("/api/events").json()
    assert ev["pending"] and ev["pending"][0]["title"] == t and ev["items"] == []


def test_prefilter_scores_obvious_noise_immediately(env):
    t = "Футбольный матч: сборная выиграла турнир"
    pages = {"https://t.kg/rss": ok(rss([(t, "https://t.kg/sport/1", "d", "Wed, 01 Dec 2026 10:00:00 +0000")])),
             "https://t.kg/sport/1": ok(article(t, "2026-12-01", "Сборная страны выиграла матч и стала победителем турнира среди клубов. " * 3))}
    collector(pages, run_queue=False).run_news(src())
    it, sc = rows("fetch_items")[0], rows("scores")[0]
    assert it["status"] == "not_relevant" and sc["method"] == "prefilter" and sc["relevant"] == 0 and rows("news")[0]["score_status"] == "scored"


def test_queue_is_newest_critical_first(env):
    p1 = one_article("https://t.kg/a", "Обычная новость про Талас")
    p2 = {"https://t.kg/rss2": ok(rss([("Подожгли рудник Джеруй", "https://t.kg/b", "d", "Wed, 01 Dec 2026 09:00:00 +0000")])),
          "https://t.kg/b": ok(article("Подожгли рудник Джеруй", "2026-12-01"))}
    collector(p1, run_queue=False).run_news(src())
    collector(p2, run_queue=False).run_news(src(name="B", url="https://t.kg/rss2"))
    seen = []

    class Spy(FakeScorer):
        def score(self, title, *a, **kw):
            seen.append(title)
            return super().score(title, *a, **kw)
    scoring_queue.process_all(Spy())
    assert seen[0] == "Подожгли рудник Джеруй"                     # критичная — первой


def test_old_database_is_migrated(tmp_path, monkeypatch):
    import sqlite3
    cfg = config.load()
    monkeypatch.setitem(cfg, "mode", "live")
    monkeypatch.setitem(cfg["paths"], "db_live", str(tmp_path / "old.db"))
    con = sqlite3.connect(tmp_path / "old.db")
    con.executescript("CREATE TABLE news(id INTEGER PRIMARY KEY, source TEXT, url TEXT, title TEXT, text TEXT, lang TEXT, published_at TEXT,"
                      " collected_at TEXT, dup_of INTEGER, src_count INTEGER, is_demo INTEGER, vec BLOB);"
                      "CREATE TABLE scores(news_id INTEGER PRIMARY KEY, relevant INTEGER, impact INTEGER, tone TEXT, cat_econ INTEGER, cat_polit INTEGER,"
                      " cat_social INTEGER, cat_tech INTEGER, cat_nature INTEGER, main_category TEXT, departments TEXT, explanation TEXT, confidence TEXT,"
                      " needs_review INTEGER, method TEXT, scored_at TEXT, details TEXT);"
                      "CREATE TABLE neighbors(news_id INTEGER, ref_id TEXT, similarity REAL, rank INTEGER);"
                      "INSERT INTO news(id,title,published_at) VALUES(1,'a','2020-01-01'),(2,'b','2020-01-01');"
                      "INSERT INTO scores(news_id,relevant,impact,method) VALUES(1,1,-2,'knn+rules');")
    con.commit(); con.close()
    db.init()
    r = {x["id"]: x for x in rows("news")}
    assert r[1]["score_status"] == "scored" and r[2]["score_status"] == "queued"        # прежние оценки сохранены, остальное в очередь
    assert "vec" not in r[1] and not rows("sqlite_master", "WHERE name='neighbors'") and rows("sqlite_master", "WHERE name='prompt_examples'")


def test_demo_is_reloaded_when_scored_by_another_model_or_prompt(env, monkeypatch):
    from app import demo
    cfg = config.load()
    monkeypatch.setitem(cfg, "mode", "demo")
    monkeypatch.setitem(cfg["paths"], "db_demo", str(env / "demo.db"))
    db.init()
    sc = FakeScorer()
    monkeypatch.setattr(scoring_queue, "drain_cached", lambda s, limit=100000: 0)
    assert "skipped" not in demo.load(sc)                                   # первая загрузка
    assert demo.load(sc) == {"skipped": True}                               # тот же способ оценки — не пересчитываем
    monkeypatch.setitem(cfg["llm_core"], "prompt_version", "v-next")
    assert "skipped" not in demo.load(sc)                                   # версия подсказки сменилась — демо загружено заново
