"""Роли: модуль roles.py на фиктивных новостях, API и страницы (без модели и сети). Роль меняет только подачу."""
import json
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app import api, db, departments as D, roles
from llm_helpers import FakeClient, answer, make_scorer
from test_live import env  # noqa: F401  (фикстура: временная база)

NOW = datetime.fromisoformat("2026-12-10T23:59:59")


def item(i, title, impact, cats=None, depts=(), published="2026-12-10", critical=False, relevant=1):
    c = {"econ": 0, "polit": 0, "social": 0, "tech": 0, "nature": 0, **(cats or {})}
    return {"id": i, "title": title, "impact": impact, "relevant": relevant, "published_at": published,
            "cat_econ": c["econ"], "cat_polit": c["polit"], "cat_social": c["social"], "cat_tech": c["tech"], "cat_nature": c["nature"],
            "departments_detail": [{"id": d, "name": D.name(d), "reason": "причина", "source": "llm", "rank": k + 1} for k, d in enumerate(depts)],
            "details": {"rules": {"critical": {"поджог или пожар": ["подожг"]} if critical else {}, "applied": "critical" if critical else None}}}


# ---- сценарии из задания
SEL = item(1, "Сель перекрыл дорогу к Джерую", -3, {"nature": 4}, ["logistics"])
TAX_CODE = item(2, "Новый Налоговый кодекс", 1, {"econ": 2}, ["finance"])
TAX_GOLD = item(3, "Повышен налог на добычу золота", -3, {"econ": 4}, ["finance"])
PASS = item(4, "Перевал Тоо-Ашуу закрыт для большегрузов", -3, {"tech": 4}, ["logistics"])
ARSON = item(5, "Местные жители подожгли ЗИФ", -5, {"social": 3, "tech": 3}, ["zif", "security"], critical=True)


def test_config_loads_all_departments_are_from_directory_and_unknown_role_is_default():
    cfg = roles.load_roles()
    assert set(cfg["roles"]) == {"management", "analyst", "worker"} and cfg["default_role"] == "management"
    for r in cfg["roles"].values():
        assert set(r["departments"]) <= set(D.ids())
    assert set(sum((t["departments"] for t in cfg["worker_topics"]), [])) <= set(D.ids())
    assert roles.normalize_role("hacker") == "management" and roles.normalize_role(None) == "management" and roles.normalize_role("worker") == "worker"


def test_priority_worker_prefers_nature_and_road_over_tax_news():
    assert roles.priority(SEL, "worker", NOW) > roles.priority(TAX_CODE, "worker", NOW)
    assert [x["id"] for x in roles.rank([TAX_CODE, SEL], "worker", NOW, all_news=True)] == [1, 2]


def test_priority_analyst_prefers_tax_over_pass():
    assert roles.priority(TAX_GOLD, "analyst", NOW) > roles.priority(PASS, "analyst", NOW)
    assert [x["id"] for x in roles.rank([PASS, TAX_GOLD], "analyst", NOW)] == [3, 4]


def test_priority_management_critical_event_is_first():
    rows = roles.rank([SEL, TAX_GOLD, PASS, TAX_CODE, ARSON], "management", NOW)
    assert rows[0]["id"] == 5 and rows[0]["critical"] is True


def test_same_news_gives_different_order_in_different_roles():
    pool = [SEL, TAX_CODE, TAX_GOLD, PASS, ARSON]
    orders = {r: tuple(x["id"] for x in roles.rank(pool, r, NOW, all_news=True)) for r in roles.role_ids()}
    assert len(set(orders.values())) >= 2 and orders["analyst"].index(3) < orders["analyst"].index(4) and orders["worker"].index(1) < orders["worker"].index(2)


def test_older_news_with_same_impact_is_lower_and_zero_impact_goes_last_but_not_hidden():
    fresh, old = item(10, "Свежая", -3, {"tech": 3}, ["logistics"], published="2026-12-10"), item(11, "Старая", -3, {"tech": 3}, ["logistics"], published="2026-12-03")
    zero = item(12, "Нулевая", 0, {"tech": 3}, ["logistics"])
    for r in roles.role_ids():
        rows = roles.rank([old, zero, fresh], r, NOW, all_news=True)
        assert [x["id"] for x in rows] == [10, 11, 12] and rows[-1]["priority"] == 0.0


def test_priority_formula_matches_spec_for_one_item():
    cfg = roles.load_roles()
    R = cfg["roles"]["worker"]
    w = R["category_weights"]
    k_cat = 1 + (w["nature"] * 4) / (5 * sum(w.values()))
    expect = 3 * k_cat * cfg["dept_main_bonus"] * 0.5 ** (0.5 / R["half_life_days"])         # новость за сегодня (полдень) → возраст 0,5 дня
    assert roles.priority(SEL, "worker", NOW) == pytest.approx(expect, rel=1e-3)
    # критический множитель и множитель для хороших новостей
    assert roles.priority(item(20, "x", -3, {"tech": 3}, ["logistics"], critical=True), "worker", NOW) == pytest.approx(
        1.5 * roles.priority(item(20, "x", -3, {"tech": 3}, ["logistics"]), "worker", NOW))
    pos, neg = item(21, "x", 3, {"tech": 3}, ["logistics"]), item(22, "x", -3, {"tech": 3}, ["logistics"])
    assert roles.priority(pos, "worker", NOW) == pytest.approx(R["positive_factor"] * roles.priority(neg, "worker", NOW))


def test_other_department_gets_dept_bonus_and_main_gets_main_bonus():
    cfg = roles.load_roles()
    mine_main = item(30, "x", -3, {}, ["finance"])
    mine_other = item(31, "x", -3, {}, ["hr", "finance"])
    foreign = item(32, "x", -3, {}, ["hr"])
    pm, po, pf = (roles.priority(i, "analyst", NOW) for i in (mine_main, mine_other, foreign))
    assert pm / pf == pytest.approx(cfg["dept_main_bonus"]) and po / pf == pytest.approx(cfg["dept_bonus"])


@pytest.mark.parametrize("impact,expect", [(-5, "danger"), (-3, "danger"), (-2, "warning"), (-1, "warning"), (0, "calm"), (1, "good"), (3, "good")])
def test_worker_status_on_boundaries(impact, expect):
    assert roles.worker_status(item(1, "x", impact)) == expect


def test_critical_event_is_danger_even_with_small_impact():
    assert roles.worker_status(item(1, "x", -1, critical=True)) == "danger"


def test_worker_filter_has_no_news_without_role_departments_and_without_nature_or_tech():
    pool = [item(1, "а", -2, {"econ": 4, "polit": 3}, ["finance"]), item(2, "б", -2, {"econ": 3}, ["management", "gr_pr"]),
            item(3, "в", -2, {"nature": 2}, ["hr"]), item(4, "г", -2, {"tech": 2}, ["hr"]), item(5, "д", -2, {"social": 3}, ["camp"]),
            item(6, "е", -2, {"nature": 1, "tech": 1}, ["hr"])]
    got = {x["id"] for x in roles.apply_default_filter(pool, "worker", NOW)}
    assert got == {3, 4, 5}
    keep = set(roles.load_roles()["roles"]["worker"]["default_filter"]["any_of"][0]["departments_any"])
    for x in roles.apply_default_filter(pool, "worker", NOW):
        assert set(roles.department_ids(x)) & keep or x["cat_nature"] >= 2 or x["cat_tech"] >= 2


def test_feed_window_per_role():
    old = item(1, "месяц назад", -3, {"tech": 3}, ["logistics"], published="2026-11-20")
    assert not roles.rank([old], "worker", NOW) and roles.rank([old], "management", NOW)         # у «Вахты» окно 7 дней, у руководства 30
    assert roles.rank([old], "worker", NOW, all_news=True)                                         # «показать все» снимает фильтр, сортировка остаётся ролевой


def test_analyst_filter_shows_econ_polit_and_finance_gr_logistics():
    pool = [item(1, "эк", -1, {"econ": 2}), item(2, "пол", -1, {"polit": 2}), item(3, "фин", -1, {}, ["gr_pr"]), item(4, "соц", -1, {"social": 4}, ["hr"])]
    assert {x["id"] for x in roles.rank(pool, "analyst", NOW)} == {1, 2, 3}


def test_roles_do_not_change_any_level1_field():
    pool = [SEL, TAX_CODE, TAX_GOLD, PASS, ARSON]
    before = json.dumps(pool, sort_keys=True)
    for r in roles.role_ids():
        for x in roles.rank(pool, r, NOW, all_news=True):
            src = next(p for p in pool if p["id"] == x["id"])
            for k, v in src.items():
                assert x[k] == v                                  # все поля оценки на месте и не изменены
    assert json.dumps(pool, sort_keys=True) == before             # исходные объекты не тронуты


# ---------------------------------------------------------------- «Вахта»: плитки и предупреждение
def test_worker_topics_worst_status_and_calm_when_empty():
    pool = [item(1, "Перевал закрыт", -4, {"tech": 4}, ["logistics"], published="2026-12-10"),
            item(2, "Ограничения на дороге", -1, {"tech": 2}, ["camp"], published="2026-12-09"),
            item(3, "Тариф вырос", -2, {"econ": 3}, ["finance"]), item(4, "Старая беда", -5, {"tech": 5}, ["energy"], published="2026-12-05")]
    t = {x["id"]: x for x in roles.worker_topics(pool, NOW)}
    assert t["road"]["status"] == "danger" and t["road"]["count"] == 2 and t["road"]["last"]["id"] == 1
    assert t["power"]["status"] == "calm" and t["power"]["last"] is None and t["power"]["status_label"] == "Спокойно"   # новость старше 48 часов
    assert t["health"]["status"] == "calm" and set(t) == {"road", "nature", "power", "health", "safety"}


def test_topic_matches_by_department_or_category():
    assert roles.topic_matches(item(1, "x", -1, {"nature": 3}, ["hr"]), "nature") and roles.topic_matches(item(1, "x", -1, {}, ["geotech"]), "nature")
    assert not roles.topic_matches(item(1, "x", -1, {"nature": 1}, ["hr"]), "nature") and not roles.topic_matches(item(1, "x", -1, {}, ["hr"]), "nope")


def test_worker_warning_only_for_danger_within_48_hours():
    assert roles.worker_warning([item(1, "x", -2, {"tech": 3}, ["logistics"])], NOW) is None
    assert roles.worker_warning([item(1, "x", -5, {"tech": 5}, ["logistics"], published="2026-12-01")], NOW) is None
    w = roles.worker_warning([item(1, "x", -2, {}), item(2, "Опасно!", -4, {"tech": 4}, ["logistics"], published="2026-12-09")], NOW)
    assert w["id"] == 2 and w["title"] == "Опасно!"


def test_attention_for_management_limits_and_filters():
    pool = [item(i, f"Новость {i}", -3 - (i % 3), {"econ": 3}, ["finance"]) for i in range(1, 9)] + [item(20, "Малая", -1, {}, []), item(21, "Старая", -5, {}, [], published="2026-11-01")]
    got = roles.attention(pool, "management", NOW)
    assert len(got) == 5 and all(x["impact"] <= -3 for x in got) and {20, 21}.isdisjoint({x["id"] for x in got})
    assert [x["id"] for x in roles.attention([item(1, "x", -1, {}), item(2, "поджог", -1, {}, ["security"], critical=True)], "management", NOW)] == [2]
    assert roles.attention([item(1, "x", -1, {})], "management", NOW) == []


# ---------------------------------------------------------------- API и страницы
def seed(con, it, source="24.kg"):
    c = {k: it["cat_" + k] for k in ("econ", "polit", "social", "tech", "nature")}
    nid = con.execute("INSERT INTO news(source,url,title,text,lang,published_at,collected_at,score_status,is_demo) VALUES(?,?,?,?,?,?,?,?,1)",
                      (source, f"https://x/{it['id']}", it["title"], "т", "ru", it["published_at"], it["published_at"], "scored")).lastrowid
    main = max(c, key=c.get) if any(c.values()) else ""
    names = ";".join(d["name"] for d in it["departments_detail"])
    tone = "positive" if it["impact"] > 0 else "negative" if it["impact"] < 0 else "neutral"
    con.execute("INSERT INTO scores(news_id,relevant,impact,tone,cat_econ,cat_polit,cat_social,cat_tech,cat_nature,main_category,departments,explanation,confidence,"
                "needs_review,method,scored_at,details,departments_detail) VALUES(?,1,?,?,?,?,?,?,?,?,?,'объяснение','high',0,'llm',?,?,?)",
                (nid, it["impact"], tone, c["econ"], c["polit"], c["social"], c["tech"], c["nature"], main, names, it["published_at"],
                 json.dumps(it["details"]), json.dumps(it["departments_detail"], ensure_ascii=False)))
    return nid


DEMO = [item(1, "Сель перекрыл дорогу к Джерую", -3, {"nature": 4}, ["logistics", "camp"], published="2021-03-25"),
        item(2, "Новый Налоговый кодекс", 1, {"econ": 2}, ["finance"], published="2021-03-25"),
        item(3, "Повышен налог на добычу золота", -3, {"econ": 4}, ["finance", "management"], published="2021-03-24"),
        item(4, "Перевал Тоо-Ашуу закрыт для большегрузов", -3, {"tech": 4}, ["logistics"], published="2021-03-24"),
        item(5, "Местные жители подожгли ЗИФ", -5, {"social": 3, "tech": 3}, ["zif", "security"], published="2021-03-23", critical=True)]


@pytest.fixture
def client(env, monkeypatch):
    from app import config
    cfg = config.load()
    monkeypatch.setitem(cfg, "mode", "demo")
    monkeypatch.setitem(cfg["paths"], "db_demo", str(env / "roles.db"))
    api.app.state.scorer = make_scorer(FakeClient(answer()), monkeypatch=monkeypatch)       # карточка события читает эталон из scorer
    db.init()
    with db.session() as con:
        for it in DEMO:
            seed(con, it)
        from app import index
        index.rebuild(con, "2021-03-20", "2021-03-25")
    return TestClient(api.app)


def titles(resp):
    return [x["title"] for x in resp.json()["items"]]


def test_events_api_orders_by_role_and_adds_priority_and_worker_status(client):
    m = client.get("/api/events?role=management").json()
    a = client.get("/api/events?role=analyst").json()
    w = client.get("/api/events?role=worker").json()
    assert m["items"][0]["title"] == "Местные жители подожгли ЗИФ" and m["role"] == "management"
    assert all("priority" in x for x in m["items"] + a["items"] + w["items"]) and all("worker_status" in x for x in w["items"]) and "worker_status" not in m["items"][0]
    assert w["items"][0]["title"] in ("Сель перекрыл дорогу к Джерую", "Местные жители подожгли ЗИФ")
    ta, tp = titles(client.get("/api/events?role=analyst")), titles(client.get("/api/events?role=analyst"))
    assert ta.index("Повышен налог на добычу золота") < ta.index("Перевал Тоо-Ашуу закрыт для большегрузов") and ta == tp
    assert len({tuple(titles(client.get(f"/api/events?role={r}"))) for r in roles.role_ids()}) >= 2


def test_all_parameter_removes_role_filter_and_unknown_role_is_default(client):
    w = client.get("/api/events?role=worker").json()
    wa = client.get("/api/events?role=worker&all=1").json()
    assert wa["total"] >= w["total"] and wa["total"] == 5 and w["hidden_by_role"] == wa["total"] - w["total"]
    assert "Новый Налоговый кодекс" not in titles(client.get("/api/events?role=worker")) and "Новый Налоговый кодекс" in titles(client.get("/api/events?role=worker&all=1"))
    assert client.get("/api/events?role=hacker").json()["role"] == "management"


def test_cookie_is_used_and_query_beats_cookie(client):
    c = TestClient(api.app)
    c.cookies.set("role", "worker")
    assert c.get("/api/events").json()["role"] == "worker"
    assert c.get("/api/events?role=analyst").json()["role"] == "analyst"
    assert c.get("/api/roles").json()["current"] == "worker" and [r["id"] for r in c.get("/api/roles").json()["roles"]] == ["management", "analyst", "worker"]
    c2 = TestClient(api.app)
    c2.cookies.set("role", "nonsense")
    assert c2.get("/api/roles").json()["current"] == "management"


def test_index_indicators_and_journal_do_not_depend_on_role(client):
    for path in ("/api/index", "/api/indicators", "/api/contributions", "/api/journal/sources", "/api/journal/items", "/api/journal/items.csv", "/api/index/categories",
                 "/api/departments/summary"):
        bodies = {r: client.get(path + ("&" if "?" in path else "?") + f"role={r}").text for r in roles.role_ids()}
        assert len(set(bodies.values())) == 1, path
    c = TestClient(api.app)
    base = c.get("/api/index").text
    c.cookies.set("role", "worker")
    assert c.get("/api/index").text == base


def test_roles_change_no_level1_field_in_api(client):
    by_role = {r: {x["id"]: x for x in client.get(f"/api/events?role={r}&all=1").json()["items"]} for r in roles.role_ids()}
    keys = ("impact", "tone", "relevant", "cat_econ", "cat_polit", "cat_social", "cat_tech", "cat_nature", "main_category", "explanation", "departments",
            "departments_detail", "confidence", "needs_review")
    for nid, base in by_role["management"].items():
        for r in ("analyst", "worker"):
            assert all(by_role[r][nid][k] == base[k] for k in keys)
    ev = [client.get(f"/api/events/{nid}?role={r}").json() for nid in by_role["management"] for r in roles.role_ids()]
    assert len(ev) == 15 and all("priority" in e for e in ev)


def test_worker_topics_and_attention_endpoints(client):
    t = client.get("/api/worker/topics").json()
    assert {x["id"] for x in t["tiles"]} == {"road", "nature", "power", "health", "safety"} and "Указания мастера" in t["disclaimer"]
    road = [x for x in t["tiles"] if x["id"] == "road"][0]
    assert road["status"] == "danger" and road["last"]["title"] == "Сель перекрыл дорогу к Джерую"
    assert t["warning"] and t["warning"]["title"]
    att = client.get("/api/attention?role=management").json()
    assert att["items"] and att["items"][0]["title"] == "Местные жители подожгли ЗИФ" and all(x["impact"] <= -3 or x["critical"] for x in att["items"])
    assert client.get("/api/events?role=worker&topic=road").json()["items"] and all(
        x["title"] in ("Сель перекрыл дорогу к Джерую", "Перевал Тоо-Ашуу закрыт для большегрузов") for x in client.get("/api/events?role=worker&topic=road").json()["items"])


def test_analyst_breakdown_endpoints_use_only_existing_data(client):
    cat = client.get("/api/index/categories").json()
    assert [c["id"] for c in cat["categories"]] == ["econ", "polit", "social", "tech", "nature"] and cat["news_weight"] == 0.6
    assert abs(cat["news_total"] + cat["indicators_total"] - cat["index"]) < 1e-6          # сумма вкладов равна индексу
    det = client.get("/api/indicators/detail").json()
    assert all(i["value"] is not None and "history" in i for i in det["items"])


PAGE_MARKERS = {"management": "role-management", "analyst": "role-analyst", "worker": "role-worker"}


@pytest.mark.parametrize("role", ["management", "analyst", "worker"])
def test_index_page_has_own_role_blocks_only(client, role):
    r = client.get(f"/?role={role}")
    assert r.status_code == 200
    for other, marker in PAGE_MARKERS.items():
        assert (marker in r.text) == (other == role), (role, other)
    assert f'"role": "{role}"' in r.text.replace("&#34;", '"') or f'"role":"{role}"' in r.text.replace(" ", "")
    assert r.cookies.get("role") == role                                                     # выбор запоминается в cookie


def test_cookie_page_and_query_beats_cookie_on_pages(client):
    c = TestClient(api.app)
    c.cookies.set("role", "worker")
    assert "role-worker" in c.get("/").text
    r = c.get("/?role=analyst")
    assert "role-analyst" in r.text and "role-worker" not in r.text and r.cookies.get("role") == "analyst"
    assert "role-management" in TestClient(api.app).get("/?role=unknown").text


def test_switcher_on_all_pages_except_journal_and_journal_is_identical_for_any_role(client):
    for path in ("/", "/feed", "/check", "/quality", "/settings", "/event/1"):
        html = client.get(path + "?role=analyst").text
        assert 'class="tabs role-switch"' in html and html.count('name="role"') == 3, path
    pages = {r: client.get(f"/journal?role={r}").text for r in roles.role_ids()}
    assert len(set(pages.values())) == 1 and "role-switch" not in pages["worker"]
    c = TestClient(api.app)
    c.cookies.set("role", "worker")
    assert c.get("/journal").text == pages["management"]


def test_worker_page_has_disclaimer_and_mobile_markup(client):
    html = client.get("/?role=worker").text
    assert "Указания мастера, диспетчера и службы охраны труда важнее" in html and "worker-topics" in html and "worker-warning" in html
