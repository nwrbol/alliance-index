"""Дашборды: агрегаты на маленьком наборе с известными ответами, срезы, KPI, тепловая карта, шаг времени, индекс, архив, API и страницы."""
import csv
import io
import json
import random
import sqlite3

import pytest
from fastapi.testclient import TestClient

from app import api, config, dashboard as D, db, departments as deps, index, roles
from llm_helpers import FakeClient, answer, make_scorer
from test_live import env  # noqa: F401  (фикстура: временная база)
from test_roles import item as role_item, seed

TODAY = "2026-12-10"


def row(i, day, impact, cats=None, depts=(), source="24.kg", lang="ru", critical=False, relevant=1):
    """Строка набора в том виде, в каком её отдаёт dashboard._item."""
    c = {"econ": 0, "polit": 0, "social": 0, "tech": 0, "nature": 0, **(cats or {})}
    return {"id": i, "title": f"Новость {i}", "source": source, "url": f"https://x/{i}", "date": day, "published_at": day, "lang": lang, "relevant": relevant, "impact": impact,
            "tone": "positive" if impact > 0 else "negative" if impact < 0 else "neutral", "cats": c, "main_category": max(c, key=c.get) if any(c.values()) else "",
            "cat_econ": c["econ"], "cat_polit": c["polit"], "cat_social": c["social"], "cat_tech": c["tech"], "cat_nature": c["nature"],
            "departments_detail": [{"id": d, "name": deps.name(d), "reason": "п", "source": "llm", "rank": k + 1} for k, d in enumerate(depts)], "dept_ids": list(depts),
            "details": {}, "explanation": "объяснение", "confidence": "high", "needs_review": 0, "method": "llm", "src_count": 1, "is_demo": 0, "critical": critical}


# период 2026-11-01..2026-11-10 (текущий) и 2026-10-22..2026-10-31 (предыдущий такой же)
CUR = [row(1, "2026-11-02", -4, {"econ": 4}, ["finance", "management"], critical=True), row(2, "2026-11-03", -2, {"tech": 3}, ["logistics"], source="Kloop", lang="ky"),
       row(3, "2026-11-05", 3, {"polit": 3}, ["gr_pr"], source="Kloop", lang="en"), row(4, "2026-11-06", 1, {"social": 2}, ["hr", "camp"]),
       row(5, "2026-11-09", -3, {"econ": 2, "nature": 3}, ["finance", "logistics"], critical=True), row(6, "2026-11-10", 0, {}, [], relevant=0)]
PREV = [row(11, "2026-10-23", -1, {"econ": 2}, ["finance"]), row(12, "2026-10-25", -5, {"social": 4}, ["security"], critical=True), row(13, "2026-10-28", 2, {"tech": 2}, ["energy"])]
ROWS = CUR + PREV
IDX = [{"date": d, "value": v, "n_part": v, "p_part": 0.0, "coverage": 1.0} for d, v in (("2026-11-01", 0.5), ("2026-11-05", -0.5), ("2026-11-10", -1.5))]
LO, HI = "2026-11-01", "2026-11-10"


def flt(**kw):
    return D.parse_filters({"dataset": "live", **{k: v for k, v in kw.items()}})


def ids(rows):
    return sorted(r["id"] for r in rows)


# ---------------------------------------------------------------- плитки KPI
def test_kpi_tiles_and_change_to_previous_period():
    k = D.kpis(ROWS, flt(), LO, HI, IDX)
    assert k["news"] == {"value": 5, "delta": 5 - 3}                                    # relevant = 1: 5 против 3
    assert k["neg_share"]["value"] == pytest.approx(60.0) and k["neg_share"]["delta"] == pytest.approx(60.0 - 2 / 3 * 100)   # 3 из 5 против 2 из 3
    assert k["critical"] == {"value": 2, "delta": 2 - 1}
    assert k["mean_impact"]["value"] == pytest.approx((-4 - 2 + 3 + 1 - 3) / 5) and k["mean_impact"]["delta"] == pytest.approx(-1 - (-1 - 5 + 2) / 3)
    b = k["busiest"]["value"]
    assert b["id"] == "finance" and b["sum"] == 7                                       # |−4| + |−3| по негативным новостям службы
    assert k["index"]["value"] == -1.5 and k["index"]["delta"] == -2.0 and k["index"]["zone"] == "warn"   # к началу периода; −2 < −1.5 ≤ −1
    assert k["previous_period"] == {"from": "2026-10-22", "to": "2026-10-31"}


def test_kpi_change_is_none_when_previous_period_is_before_data():
    k = D.kpis(CUR, flt(), LO, HI, IDX)
    assert k["news"]["delta"] is None and k["critical"]["delta"] is None and k["previous_period"] is None


def test_kpi_empty_selection_has_no_division_by_zero():
    k = D.kpis(ROWS, flt(cat="nature", tone="positive"), LO, HI, IDX)
    assert k["news"]["value"] == 0 and k["neg_share"]["value"] is None and k["mean_impact"]["value"] is None and k["busiest"]["value"] is None


# ---------------------------------------------------------------- срезы
def test_slices_by_category_department_tone_source_language_impact():
    assert ids(D.select(ROWS, flt(cat="econ"), LO, HI)) == [1, 5]                       # балл категории ≥ 2 (у новости 5 экономика = 2)
    assert ids(D.select(ROWS, flt(cat="nature"), LO, HI)) == [5]
    assert ids(D.select(ROWS, flt(cat="econ,polit"), LO, HI)) == [1, 3, 5]              # несколько категорий — любая из них
    assert ids(D.select(ROWS, flt(dept="logistics"), LO, HI)) == [2, 5]
    assert ids(D.select(ROWS, flt(dept="camp,gr_pr"), LO, HI)) == [3, 4]
    assert ids(D.select(ROWS, flt(tone="negative"), LO, HI)) == [1, 2, 5] and ids(D.select(ROWS, flt(tone="positive"), LO, HI)) == [3, 4]
    assert ids(D.select(ROWS, flt(source="Kloop"), LO, HI)) == [2, 3]
    assert ids(D.select(ROWS, flt(lang="ky"), LO, HI)) == [2] and ids(D.select(ROWS, flt(lang="en"), LO, HI)) == [3]
    assert ids(D.select(ROWS, flt(impact="-3"), LO, HI)) == [5] and ids(D.select(ROWS, flt(impact="-3,1"), LO, HI)) == [4, 5]
    assert ids(D.select(ROWS, flt(critical="1"), LO, HI)) == [1, 5]


def test_combination_of_slices_and_irrelevant_toggle_and_period():
    assert ids(D.select(ROWS, flt(cat="econ", dept="logistics", tone="negative"), LO, HI)) == [5]
    assert ids(D.select(ROWS, flt(source="Kloop", lang="en", tone="positive"), LO, HI)) == [3]
    assert ids(D.select(ROWS, flt(), LO, HI)) == [1, 2, 3, 4, 5] and ids(D.select(ROWS, flt(irrelevant="1"), LO, HI)) == [1, 2, 3, 4, 5, 6]     # по умолчанию только relevant = 1
    assert ids(D.select(ROWS, flt(), "2026-11-05", "2026-11-09")) == [3, 4, 5]


def test_unknown_slice_values_are_ignored():
    f = D.parse_filters({"cat": "econ,bogus", "tone": "angry", "lang": "xx,ru", "dept": "nope,finance", "impact": "9,2,abc", "from": "не дата", "dataset": "zzz", "source": "нет такого"},
                        sources_known={"24.kg"})
    assert f.cat == ["econ"] and f.tone == [] and f.lang == ["ru"] and f.dept == ["finance"] and f.impact == [2] and f.dfrom == "" and f.dataset == "live" and f.source == []


# ---------------------------------------------------------------- тепловая карта и графики
def test_heatmap_row_sum_equals_abs_impact_of_negative_news_of_the_department():
    for step in ("day", "week", "month"):
        h = D._heatmap(D.select(ROWS, flt(), LO, HI), LO, HI, step, "neg")
        for r in h["rows"]:
            expect = sum(abs(x["impact"]) for x in ROWS if LO <= x["date"] <= HI and x["relevant"] and x["impact"] < 0 and r["id"] in x["dept_ids"])
            assert sum(c["value"] for c in r["cells"]) == expect == r["total"], (step, r["id"])
        assert [r["id"] for r in h["rows"]][0] == "finance" and len(h["rows"]) == 18          # 18 служб, по сумме за период
    c = D._heatmap(D.select(ROWS, flt(), LO, HI), LO, HI, "day", "count")
    assert sum(r["count"] for r in c["rows"]) == sum(len(x["dept_ids"]) for x in CUR if x["relevant"])


def test_charts_series_follow_the_selection():
    sel = D.select(ROWS, flt(), LO, HI)
    rp = {r["id"]: r["value"] for r in D._risk_profile(sel)}
    assert rp["econ"] == pytest.approx((4 + 2) / 5) and rp["nature"] == pytest.approx(3 / 5)                    # средний балл по новостям выборки
    assert {x["value"]: x["count"] for x in D._impact_dist(sel)} == {-5: 0, -4: 1, -3: 1, -2: 1, -1: 0, 0: 0, 1: 1, 2: 0, 3: 1, 4: 0, 5: 0}
    t = D._tone_time(sel, LO, HI, "day")
    assert sum(t["negative"]) == 3 and sum(t["positive"]) == 2 and sum(t["neutral"]) == 0
    s = D._sources(sel, 10)
    assert s[0] == {"source": "24.kg", "count": 3, "mean_impact": pytest.approx((-4 + 1 - 3) / 3)} and {x["source"] for x in s} == {"24.kg", "Kloop"}
    assert {x["id"]: x["count"] for x in D._languages(sel)} == {"ru": 3, "ky": 1, "en": 1}


@pytest.mark.parametrize("lo,hi,step", [("2026-11-01", "2026-11-30", "day"), ("2026-07-01", "2026-12-31", "week"), ("2023-12-11", "2026-12-10", "month"),
                                         ("2026-11-01", "2026-12-30", "day"), ("2026-11-01", "2026-12-31", "week"), ("2025-12-10", "2026-12-10", "week")])
def test_time_step_is_chosen_by_period_length(lo, hi, step):
    assert D.step_for(lo, hi) == step


def test_buckets_cover_the_period_without_gaps():
    for step in ("day", "week", "month"):
        b = D.buckets("2026-01-20", "2026-04-10", step)
        assert b[0]["start"] == "2026-01-20" and b[-1]["end"] == "2026-04-10"
        for x, y in zip(b, b[1:]):
            assert D.date.fromisoformat(y["start"]) - D.date.fromisoformat(x["end"]) == D.timedelta(days=1)


# ---------------------------------------------------------------- живой набор из базы: критические события, индекс не зависит от срезов
DEMO = [role_item(1, "Поджог рудника", -5, {"tech": 3, "social": 3}, ["security", "management"], published="2026-11-09", critical=True),
        role_item(2, "Перевал закрыт", -3, {"tech": 4}, ["logistics"], published="2026-11-08"),
        role_item(3, "Рост цены золота", 3, {"econ": 4}, ["finance"], published="2026-11-07"),
        role_item(4, "Спорт", 0, {}, [], published="2026-11-06", relevant=0)]


@pytest.fixture
def live(env, monkeypatch):
    cfg = config.load()
    monkeypatch.setitem(cfg, "mode", "demo")
    monkeypatch.setitem(cfg["demo"], "end", TODAY)
    monkeypatch.setitem(cfg["paths"], "db_demo", str(env / "dash.db"))
    api.app.state.scorer = make_scorer(FakeClient(answer()), monkeypatch=monkeypatch)
    D.clear_cache()
    db.init()
    with db.session() as con:
        for it in DEMO:
            nid = seed(con, it)
            if not it["relevant"]:
                con.execute("UPDATE scores SET relevant=0 WHERE news_id=?", (nid,))
        # дубль того же критического события: новость есть, оценки у неё нет (оценка берётся у оригинала) — событием считаться не должна
        con.execute("INSERT INTO news(source,url,title,text,lang,published_at,collected_at,dup_of,score_status) VALUES('Kloop','https://x/dup','Поджог рудника (дубль)','т','ru','2026-11-09','2026-11-09',1,'scored')")
        index.rebuild(con, "2026-10-10", "2026-11-10")
    yield TestClient(api.app)
    D.clear_cache()


def test_critical_events_are_counted_by_events_not_by_news(live):
    p = live.get("/api/dashboard?from=2026-11-01&to=2026-11-10").json()
    assert p["kpi"]["critical"]["value"] == 1 and p["total"] == 3 and len(p["index"]["markers"]) == 1
    assert live.get("/api/dashboard/items?from=2026-11-01&to=2026-11-10&critical=1").json()["total"] == 1


def test_index_does_not_change_with_slices_except_period(live):
    base = live.get("/api/dashboard?from=2026-10-20&to=2026-11-10").json()["index"]["points"]
    for extra in ("&cat=econ", "&dept=logistics", "&tone=positive", "&critical=1", "&irrelevant=1", "&impact=-3", "&source=24.kg", "&lang=en"):
        assert live.get("/api/dashboard?from=2026-10-20&to=2026-11-10" + extra).json()["index"]["points"] == base, extra
    assert len(live.get("/api/dashboard?from=2026-11-01&to=2026-11-10").json()["index"]["points"]) == 10 < len(base)           # период меняет ряд


def test_empty_selection_returns_200_with_hint_and_csv(live):
    r = live.get("/api/dashboard?from=2026-11-01&to=2026-11-10&cat=nature")
    assert r.status_code == 200 and r.json()["total"] == 0 and r.json()["hint"]
    c = live.get("/api/dashboard/items.csv?from=2026-11-01&to=2026-11-10&cat=nature")
    assert c.status_code == 200 and c.text.startswith("\ufeff") and len(c.text.strip().splitlines()) == 1                       # только заголовок


def test_hint_for_live_dataset_with_few_news_mentions_start_date(live):
    h = live.get("/api/dashboard?from=2026-11-01&to=2026-11-10").json()["hint"]
    assert h.startswith("Живой сбор работает с 06.11.2026") and "архив" in h


def test_items_sort_pages_top_and_csv_content(live):
    q = "from=2026-11-01&to=2026-11-10"
    d = live.get(f"/api/dashboard/items?{q}").json()
    assert [x["impact"] for x in d["items"]] == [-5, -3, 3] and d["page_size"] == 25 and d["pages"] == 1                         # по |влиянию|
    assert [x["impact"] for x in live.get(f"/api/dashboard/items?{q}&sort=impact&order=asc").json()["items"]] == [-5, -3, 3]
    assert [x["date"] for x in live.get(f"/api/dashboard/items?{q}&sort=date").json()["items"]] == ["2026-11-09", "2026-11-08", "2026-11-07"]
    assert len(live.get(f"/api/dashboard/items?{q}&limit=2").json()["items"]) == 2
    first = d["items"][0]
    assert first["critical"] is True and first["dept_main"] == deps.name("security") and first["dept_more"] == 1 and first["event_url"].startswith("/event/")
    body = live.get(f"/api/dashboard/items.csv?{q}").text
    rows = list(csv.DictReader(io.StringIO(body.lstrip("\ufeff"))))
    assert len(rows) == 3 and "departments_detail" in rows[0] and json.loads(rows[0]["departments_detail"])[0]["id"] == "security"


def test_dashboard_response_is_cached_for_a_minute(live):
    a = D.payload({"from": "2026-11-01", "to": "2026-11-10"}, TODAY)
    assert D.payload({"from": "2026-11-01", "to": "2026-11-10"}, TODAY) is a
    assert D.payload({"from": "2026-11-02", "to": "2026-11-10"}, TODAY) is not a


# ---------------------------------------------------------------- архив
@pytest.fixture(scope="module")
def archive(tmp_path_factory):
    mp = pytest.MonkeyPatch()
    path = tmp_path_factory.mktemp("arch") / "archive.db"
    mp.setattr(D, "archive_path", lambda: path)
    D.clear_cache()
    D.rebuild_archive(path)
    yield path
    mp.undo()
    D.clear_cache()


def test_archive_index_history_equals_direct_index_function_on_three_random_dates(archive):
    con = sqlite3.connect(archive)
    con.row_factory = sqlite3.Row
    dates = [r[0] for r in con.execute("SELECT ts FROM index_history ORDER BY ts")]
    assert len(dates) > 1000 and dates[0] == "2018-01-15"
    for ts in random.Random(7).sample(dates, 3):
        direct = index.compute(con, ts)
        got = con.execute("SELECT value,news_part,ind_part FROM index_history WHERE ts=?", (ts,)).fetchone()
        assert got["value"] == pytest.approx(direct["value"]) and got["news_part"] == pytest.approx(direct["news_part"]) and got["ind_part"] == pytest.approx(direct["ind_part"])
    assert con.execute("SELECT MAX(coverage) FROM index_coverage").fetchone()[0] == 0       # исторических показателей в архиве нет
    con.close()


def test_archive_dashboard_whole_period_and_empty_selection(archive):
    p = D.payload({"dataset": "archive"}, TODAY)
    assert p["dataset_label"] == "Разметка команды, исторические данные" and p["step"] == "month" and p["total"] == 369 and p["filters"]["from"] == "2018-01-15"
    assert p["dataset_title"] == "Архив 2018–2021" and p["index"]["incomplete"]                       # серая полоса: показатели неполные
    e = D.payload({"dataset": "archive", "from": "2020-01-01", "to": "2020-01-02", "cat": "nature"}, TODAY)
    assert e["total"] == 0 and e["hint"]
    assert D.items_csv({"dataset": "archive"}, TODAY).startswith("\ufeff")
    assert D.items_page({"dataset": "archive", "dept": "medical", "from": "2020-01-01", "to": "2020-12-31"}, TODAY)["total"] >= 1


def test_archive_lowest_index_matches_known_events(archive):
    low = sorted(D.index_rows("archive"), key=lambda r: r["value"])[:5]
    assert all("2020-10-0" in r["date"] or "2020-10-1" in r["date"] for r in low)                  # погром Джеруя после выборов (октябрь 2020)


def test_archive_dataset_does_not_depend_on_current_db_mode(archive):
    assert len(D.rows_of("archive")) == 558 and D.rows_range(D.rows_of("archive")) == ("2018-01-15", "2021-12-31")


# ---------------------------------------------------------------- страницы
CHARTS = ["chart-index", "heatmap", "chart-risk", "chart-tone", "chart-impact", "chart-sources", "chart-lang"]


def test_analyst_dashboard_has_all_seven_charts_and_slices(live):
    html = live.get("/dashboard?role=analyst").text
    assert all(f'id="{c}"' in html for c in CHARTS)
    for sl in ('id="f-tone"', 'id="f-source"', 'id="f-lang"', 'id="f-irrelevant"', 'id="csv-link"', 'name="overlay"'):
        assert sl in html
    assert 'id="f-cat"' in html and 'id="f-dept"' in html and 'id="f-critical"' in html and 'data-role="analyst"' in html


def test_management_dashboard_has_only_charts_1_to_3_tiles_and_top10(live):
    html = live.get("/dashboard?role=management").text
    assert all(f'id="{c}"' in html for c in ("chart-index", "heatmap", "chart-risk")) and 'id="kpi-panel"' in html and "Главные события периода" in html
    for gone in ("chart-tone", "chart-impact", "chart-sources", "chart-lang", 'id="f-tone"', 'id="f-source"', 'id="f-lang"', 'id="f-irrelevant"', 'id="csv-link"', 'name="overlay"'):
        assert gone not in html, gone


def test_worker_gets_plaque_without_charts_and_no_menu_item(live):
    html = live.get("/dashboard?role=worker").text
    assert "Раздел для руководства и аналитиков" in html and 'name="role" value="management"' in html and 'name="role" value="analyst"' in html
    assert not any(f'id="{c}"' in html for c in CHARTS)
    nav = html.split('<nav class="nav">')[1].split("</nav>")[0]
    assert "Дашборды" not in nav and "Методика и качество" not in html.split("<footer")[1].split("</footer>")[0].replace('hidden', '') or 'href="/quality"' not in html
    for role in ("management", "analyst"):
        nav = live.get(f"/?role={role}").text.split('<nav class="nav">')[1].split("</nav>")[0]
        assert "Дашборды" in nav and "Качество" not in nav                                         # вместо «Качество» — «Дашборды»
    assert "Дашборды" not in live.get("/?role=worker").text.split('<nav class="nav">')[1].split("</nav>")[0]


def test_quality_page_stays_open_for_management_and_analyst_with_footer_link(live):
    for role in ("management", "analyst"):
        r = live.get(f"/quality?role={role}")
        assert r.status_code == 200 and 'id="quality"' in r.text and 'class="footer-quality" href="/quality"' in r.text
    assert "Раздел для руководства и аналитиков" in live.get("/quality?role=worker").text
    assert 'href="/quality"' in live.get("/dashboard?role=analyst").text                              # ссылка в заголовке дашборда


def test_journal_stays_identical_for_any_role_with_hidden_menu_item(live):
    pages = {r: live.get(f"/journal?role={r}").text for r in roles.role_ids()}
    assert len(set(pages.values())) == 1 and 'class="nav-dashboard" hidden' in pages["worker"]


def test_dashboard_roles_come_from_config():
    assert roles.load_roles()["dashboard_roles"] == ["management", "analyst"]
