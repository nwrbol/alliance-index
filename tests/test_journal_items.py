"""Журнал «Материалы»: строка на каждую спарсенную новость с оценкой, раскрытие, фильтры, сортировка, CSV, прямые ссылки."""
import csv
import io

import pytest
from fastapi.testclient import TestClient

from app import api, db
from app.collectors import common
from app.preprocess import norm_url
from test_live import FakeScorer, article, collector, env, ok, rows, rss, src  # noqa: F401  (env — фикстура)

T = "Wed, 01 Dec 2026 10:00:00 +0000"


@pytest.fixture
def client(env):
    return TestClient(api.app)   # без with: lifespan (модель, планировщик) не запускается


def fill(pages_items, scorer=None, **kw):
    pages = {"https://t.kg/rss": ok(rss([(t, u, "d", p) for t, u, p in pages_items]))}
    for t, u, p in pages_items:
        pages[u] = ok(article(t, "2026-12-0%d" % (1 + len(pages) % 5)))
    collector(pages, scorer).run_news(src(**kw))


def test_items_api_fields_and_direct_links(env, client):
    fill([("Новая новость про Талас", "https://t.kg/n1?utm_source=x&from=rss#top", T)])
    r = client.get("/api/journal/items").json()
    assert r["total"] == 1 and r["page_size"] == 50
    i = r["items"][0]
    for k in ("id", "published_at", "date_is_collected", "group", "source_name", "url", "title", "main_category", "main_category_score",
              "impact", "tone", "status", "relevant", "needs_review", "news_id"):
        assert k in i
    assert i["url"] == "https://t.kg/n1"                       # без utm, from=rss и якоря: прямая ссылка на статью
    assert i["group"] == "Новости КР" and i["status"] == "scored" and i["impact"] == -3 and i["tone"] == "negative"
    assert i["main_category"] == "social" and i["main_category_score"] == 0 and i["date_is_collected"] is False


def test_not_relevant_row_has_dash_category(env, client):
    fill([("Спорт", "https://t.kg/s", T)], FakeScorer(relevant=0))
    i = client.get("/api/journal/items").json()["items"][0]
    assert i["status"] == "not_relevant" and i["main_category"] == "" and i["main_category_score"] is None and i["relevant"] is False


def test_detail_scored_has_assessment_and_how_computed(env, client):
    fill([("Новая новость про Талас", "https://t.kg/n1", T)])
    iid = client.get("/api/journal/items").json()["items"][0]["id"]
    d = client.get(f"/api/journal/items/{iid}").json()
    sc = d["score"]
    assert sc["relevant"] and sc["impact"] == -3 and set(sc["cats"]) == {"econ", "polit", "social", "tech", "nature"}
    assert sc["method"] and sc["explanation"] == "e" and "examples" in sc and "departments" in sc and sc["model_label"] == "Оценка: Qwen3.5-4B"
    assert sc["examples"][0]["bm25"] == 3.2 and sc["llm_build"] == "b0" and sc["prompt_version"] == "v1"
    assert d["event_url"] == f"/event/{d['news_id']}" and d["url"] == "https://t.kg/n1" and d["text"]
    assert client.get("/api/journal/items/999999").status_code == 404


def test_detail_duplicate_points_to_original(env):
    t = "Правительство объявило о запуске нового проекта в Таласской области"
    for name, host, n in (("A", "a.kg", "1"), ("B", "b.kg", "9")):
        pages = {f"https://{host}/rss": ok(rss([(t, f"https://{host}/{n}", "d", T)])), f"https://{host}/{n}": ok(article(t, "2026-12-01"))}
        collector(pages).run_news(src(name=name, url=f"https://{host}/rss"))
    c = TestClient(api.app)
    items = c.get("/api/journal/items?status=duplicate").json()["items"]
    assert len(items) == 1
    d = c.get(f"/api/journal/items/{items[0]['id']}").json()
    assert d["status"] == "duplicate" and d["original"]["url"] == "https://a.kg/1" and d["original"]["event_url"].startswith("/event/")
    assert d["score"]["impact"] == -3 and d["event_url"] == ""          # оценка — исходной новости
    orig = [x for x in c.get("/api/journal/items").json()["items"] if x["status"] == "scored"][0]
    assert c.get(f"/api/journal/items/{orig['id']}").json()["duplicates"][0]["url"] == "https://b.kg/9"


def test_detail_extract_failed_has_reason_only(env, client):
    pages = {"https://t.kg/rss": ok(rss([("Битая", "https://t.kg/bad", "d", T)])), "https://t.kg/bad": ok("<html><body>x</body></html>")}
    collector(pages).run_news(src())
    i = client.get("/api/journal/items").json()["items"][0]
    d = client.get(f"/api/journal/items/{i['id']}").json()
    assert d["status"] == "extract_failed" and d["score"] is None and "текст" in d["reason"] and d["url"] == "https://t.kg/bad"


def test_filters_sort_pagination_and_csv(env, client, monkeypatch):
    import random
    from app import config
    monkeypatch.setitem(config.load()["live"], "max_per_source", 60)
    rnd = random.Random(1)
    words = ["".join(rnd.choice("абвгдежзиклмнопрстуфхцчшэюя") for _ in range(12)) for _ in range(55)]   # непохожие заголовки: иначе это дубли
    items = [(f"{w} Талас", f"https://t.kg/{i}", T) for i, w in enumerate(words, 1)]
    pages = {"https://t.kg/rss": ok(rss([(t, u, "d", p) for t, u, p in items]))}
    for t, u, _ in items:
        pages[u] = ok(article(t, "2026-12-01"))
    collector(pages).run_news(src())
    r1 = client.get("/api/journal/items").json()
    assert r1["total"] == 55 and len(r1["items"]) == 50 and r1["pages"] == 2
    assert len(client.get("/api/journal/items?page=2").json()["items"]) == 5
    assert client.get("/api/journal/items", params={"q": words[6].upper()}).json()["total"] == 1            # поиск по заголовку без учёта регистра
    assert client.get("/api/journal/items?category=social").json()["total"] == 55
    assert client.get("/api/journal/items?category=econ").json()["total"] == 0
    assert client.get("/api/journal/items?tone=negative&relevant=1").json()["total"] == 55
    assert client.get("/api/journal/items?review=1").json()["total"] == 0
    assert client.get("/api/journal/items?status=duplicate").json()["total"] == 0
    assert client.get("/api/journal/items?from=2026-12-02").json()["total"] == 0
    assert client.get("/api/journal/items?sort=impact&order=asc").json()["items"][0]["impact"] == -3
    body = client.get("/api/journal/items.csv", params={"category": "social", "q": words[2]}).text.lstrip(chr(0xfeff))
    rdr = list(csv.DictReader(io.StringIO(body)))
    assert len(rdr) == 1 and words[2] in rdr[0]["title"]          # CSV учитывает фильтры
    for col in ("tone", "impact", "cat_econ", "cat_nature", "departments", "explanation", "url"):
        assert col in rdr[0]
    assert rdr[0]["explanation"] == "e" and rdr[0]["url"].startswith("https://t.kg/")


def test_published_time_from_rss_and_article_in_bishkek_time(env, client):
    pages = {"https://t.kg/rss": ok(rss([("Новость про Талас", "https://t.kg/n1", "d", "Wed, 01 Dec 2026 10:00:00 +0000")])),
             "https://t.kg/n1": ok(article("Новость про Талас", "2026-12-01T09:30:00+00:00"))}
    collector(pages).run_news(src())
    assert client.get("/api/journal/items").json()["items"][0]["published_at"] == "2026-12-01 15:30"   # UTC+6
    # RSS без времени в статье: время из ленты
    pages = {"https://u.kg/rss": ok(rss([("Новость про Джеруй", "https://u.kg/n2", "d", "Wed, 02 Dec 2026 10:00:00 +0000")])),
             "https://u.kg/n2": ok(article("Новость про Джеруй", "2026-12-02"))}
    collector(pages).run_news(src(name="U", url="https://u.kg/rss"))
    got = {i["url"]: i["published_at"] for i in client.get("/api/journal/items").json()["items"]}
    assert got["https://u.kg/n2"] == "2026-12-02 16:00"


def test_date_only_has_no_invented_time_and_missing_date_is_flagged(env, client):
    assert common.parse_time("2026-12-01") == "" and common.parse_time("") == ""
    pages = {"https://t.kg/rss": ok(rss([("Без даты", "https://t.kg/nd", "d", "")])), "https://t.kg/nd": ok(article("Без даты"))}
    collector(pages).run_news(src())
    i = client.get("/api/journal/items").json()["items"][0]
    assert i["date_is_collected"] is True


def test_norm_url_and_migration_clean_tracking(env):
    assert norm_url("https://www.Tazabek.kg/news:1?from=rss&utm_medium=a&id=5#c") == "https://tazabek.kg/news:1?id=5"
    with db.session() as con:
        con.execute("INSERT INTO fetch_items(url,title,status,collected_at) VALUES('https://tazabek.kg/news:7?from=rss','x','scored','2026-12-01T10:00:00')")
        con.execute("DELETE FROM meta WHERE key='urls_clean_v1'")
        db.migrate(con)
    assert rows("fetch_items")[0]["url"] == "https://tazabek.kg/news:7"


def test_detail_older_than_reference_has_reason_and_link(env, client):
    pages = {"https://t.kg/rss": ok(rss([("Старая новость", "https://t.kg/old", "d", "Wed, 01 Dec 2021 10:00:00 +0000")]))}
    collector(pages).run_news(src())
    i = client.get("/api/journal/items?status=older_than_reference").json()["items"][0]
    d = client.get(f"/api/journal/items/{i['id']}").json()
    assert d["score"] is None and "эталон" in d["reason"] and d["url"] == "https://t.kg/old" and d["event_url"] == ""
    assert i["published_at"] == "2021-12-01 16:00"      # время из ленты, пересчитанное в часовой пояс Бишкека


def test_journal_shows_departments_with_reasons_in_row_detail_and_csv(env, client):
    fill([("Новая новость про Талас", "https://t.kg/n1", T)])
    row = client.get("/api/journal/items").json()["items"][0]
    assert [d["id"] for d in row["departments"]] == ["logistics", "management"] and row["departments"][0]["reason"]
    d = client.get(f"/api/journal/items/{row['id']}").json()["score"]
    assert d["departments_detail"][1]["source"] == "rule" and d["departments"] == ["Закупки и логистика", "Руководство компании"]
    body = client.get("/api/journal/items.csv").text.lstrip("﻿")
    rdr = list(csv.DictReader(io.StringIO(body)))
    assert rdr[0]["departments"] == "Закупки и логистика;Руководство компании"
    assert "перевал закрыт — грузы не дойдут" in rdr[0]["departments_reasons"] and "[правило]" in rdr[0]["departments_reasons"]


def test_not_relevant_row_has_no_departments(env, client):
    fill([("Спорт", "https://t.kg/s", T)], FakeScorer(relevant=0))
    assert client.get("/api/journal/items").json()["items"][0]["departments"] == []
