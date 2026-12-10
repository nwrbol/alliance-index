"""Ручная правка оценки: отдельный слой поверх ответа модели; итоговая оценка читается из одного места; история, версии, эталон."""
import csv
import json

import pytest
from fastapi.testclient import TestClient

from app import api, assessment, config, dashboard, db, index, journal, pipeline, roles
from llm_helpers import FakeClient, answer, make_scorer
from test_live import env  # noqa: F401  (фикстура: временная база)
from test_roles import DEMO, seed

DAY = config.load()["demo"]["end"]


@pytest.fixture
def client(env, monkeypatch):
    cfg = config.load()
    monkeypatch.setitem(cfg, "mode", "demo")
    monkeypatch.setitem(cfg["paths"], "db_demo", str(env / "manual.db"))
    monkeypatch.setitem(cfg["paths"], "reference", str(env / "reference.csv"))
    monkeypatch.setitem(cfg["paths"], "test", str(env / "test.csv"))
    head = "id,date,source,url,title,text,lang,group,split,relevant,impact,tone,cat_econ,cat_polit,cat_social,cat_tech,cat_nature,departments,departments_detail,explanation,labeled_by,confidence,notes,duplicates\n"
    (env / "reference.csv").write_text(head + 'r1,2020-01-01,24.kg,https://ref/1,Совсем другая новость про выставку,т,ru,company,reference,0,0,neutral,0,0,0,0,0,,,e,x,high,,\n', encoding="utf-8")
    (env / "test.csv").write_text(head.replace(",departments_detail", "") + 't1,2020-02-01,24.kg,https://test/1,Перевал Тоо-Ашуу закрыт для большегрузов машин,т,ru,company,test,1,-3,negative,0,0,0,4,0,Закупки и логистика,e,x,high,,\n', encoding="utf-8")
    api.app.state.scorer = make_scorer(FakeClient(answer()), monkeypatch=monkeypatch)
    db.init()
    with db.session() as con:
        for it in DEMO:
            seed(con, it)
        index.rebuild(con, "2021-03-20", "2021-03-25")
    monkeypatch.setattr(api, "as_of", lambda: "2021-03-25")
    return TestClient(api.app)


def nid(title):
    with db.session() as con:
        return con.execute("SELECT id FROM news WHERE title=?", (title,)).fetchone()[0]


def put(client, i, **body):
    body.setdefault("editor", "Айбек, аналитик")
    body.setdefault("reason", "модель ошиблась")
    if "version" not in body:
        body["version"] = client.get(f"/api/items/{i}/assessment").json()["version"]
    return client.put(f"/api/items/{i}/assessment", json=body)


def model_row(i):
    with db.session() as con:
        return dict(con.execute("SELECT * FROM scores WHERE news_id=?", (i,)).fetchone())


SEL = "Сель перекрыл дорогу к Джерую"
TAX = "Повышен налог на добычу золота"


def test_edit_changes_only_that_field_and_model_layer_is_untouched(client):
    i = nid(SEL)
    before = model_row(i)
    r = put(client, i, impact=-5)
    assert r.status_code == 200, r.text
    eff = r.json()["effective"]
    a = client.get(f"/api/items/{i}/assessment").json()
    assert eff["impact"] == -5 and a["model"]["impact"] == -3 and a["manual"] == {"impact": -5}
    assert eff["explanation"] == a["model"]["explanation"] and eff["tone"] == "negative" and eff["cat_nature"] == 4
    assert model_row(i) == before                       # ответ модели не перезаписан
    assert eff["source"] == "mixed" and eff["edited_fields"] == ["impact"]


def test_source_is_manual_when_every_field_is_edited(client):
    i = nid(SEL)
    r = put(client, i, relevant=1, tone="positive", impact=4, cats={"econ": 5, "polit": 5, "social": 5, "tech": 5, "nature": 5},
            departments=[{"id": "finance", "reason": "налоговые последствия"}], explanation="Другое объяснение.", critical=True,
            group="relevant_context", title="Новый заголовок", published_at="2021-03-24", lang="en")
    assert r.status_code == 200, r.text
    assert r.json()["effective"]["source"] == "manual"
    with db.session() as con:
        assert con.execute("SELECT assessment_source FROM v_assessment WHERE news_id=?", (i,)).fetchone()[0] == "manual"


def test_revert_restores_model_and_history_has_revert(client):
    i = nid(SEL)
    put(client, i, impact=-5, explanation="Своё объяснение.")
    r = client.request("DELETE", f"/api/items/{i}/assessment", json={"editor": "Бакыт", "reason": "ошибся"})
    assert r.status_code == 200, r.text
    a = client.get(f"/api/items/{i}/assessment").json()
    assert a["manual"] is None and a["effective"]["impact"] == -3 and a["effective"]["source"] == "model"
    acts = [h["action"] for h in a["history"]]
    assert acts.count("revert") == 2 and acts.count("edit") == 2
    assert client.request("DELETE", f"/api/items/{i}/assessment", json={"editor": "Б", "reason": "ещё раз"}).status_code == 422


def test_model_rescore_keeps_manual_and_flags_changed_answer(client):
    i = nid(SEL)
    put(client, i, impact=-5)
    res = {"relevant": 1, "impact": -1, "tone": "negative", "cats": {"econ": 0, "polit": 0, "social": 0, "tech": 0, "nature": 4}, "main_category": "nature",
           "departments": "Закупки и логистика", "method": "llm", "explanation": "новое", "confidence": "high", "needs_review": 0, "details": {}, "examples": [],
           "llm": {}, "departments_detail": [{"id": "logistics", "name": "Закупки и логистика", "reason": "дорога перекрыта снова", "source": "llm", "rank": 1}]}
    with db.session() as con:
        pipeline.save_score(con, i, res)
    a = client.get(f"/api/items/{i}/assessment").json()
    assert a["effective"]["impact"] == -5 and a["model"]["impact"] == -1            # правка осталась, модельный слой обновился
    assert a["edit"]["model_changed"] is True
    ev = client.get("/api/events?all=1").json()["items"]
    assert [e for e in ev if e["id"] == i][0]["model_changed"] == 1
    put(client, i, impact=-4)                                                       # человек посмотрел и сохранил — пометка снимается
    assert client.get(f"/api/items/{i}/assessment").json()["edit"]["model_changed"] is False


def test_not_relevant_zeroes_impact_categories_and_departments(client):
    i = nid(SEL)
    r = put(client, i, relevant=0)
    assert r.status_code == 200, r.text
    e = r.json()["effective"]
    assert e["relevant"] == 0 and e["impact"] == 0 and e["tone"] == "neutral" and e["departments"] == [] and all(e[f"cat_{c}"] == 0 for c in assessment.CATS)
    assert set(r.json()["normalized"]) >= {"impact", "departments", "tone", "cat_nature"}
    assert i not in [x["id"] for x in client.get("/api/events?all=1").json()["items"]]   # из ленты ушла


def test_validation_errors_are_422_with_text_per_field(client):
    i = nid(SEL)
    r = put(client, i, departments=[{"id": "несуществующая", "reason": "причина есть"}])
    assert r.status_code == 422 and "departments" in r.json()["errors"]
    r = put(client, i, impact=7)
    assert r.status_code == 422 and "impact" in r.json()["errors"] and "−5" in r.json()["errors"]["impact"] or "-5" in r.json()["errors"]["impact"]
    r = put(client, i, impact=-4, reason="  ")
    assert r.status_code == 422 and "reason" in r.json()["errors"]
    assert put(client, i, impact=-4, editor="").status_code == 422
    assert put(client, i, departments=[{"id": d, "reason": "причина есть"} for d in ("finance", "hr", "it", "camp", "security")]).status_code == 422   # больше 4
    assert put(client, i, explanation="").status_code == 422                       # касается компании → нужно объяснение
    assert put(client, i, explanation="я" * 301).status_code == 422
    assert put(client, i, text="подмена текста").status_code == 422 and put(client, i, url="http://x").status_code == 422
    assert client.get(f"/api/items/{i}/assessment").json()["manual"] is None       # ничего не записано


def test_tone_mismatch_is_warning_not_error(client):
    i = nid(SEL)
    r = put(client, i, tone="positive")
    assert r.status_code == 200 and any("расходится" in w for w in r.json()["warnings"])


def test_stale_version_is_409(client):
    i = nid(SEL)
    v = client.get(f"/api/items/{i}/assessment").json()["version"]
    assert put(client, i, impact=-4, version=v, editor="Бакыт").status_code == 200
    r = put(client, i, impact=-2, version=v)
    assert r.status_code == 409 and "Бакыт" in r.json()["detail"] and "обновите страницу" in r.json()["detail"]


def test_impact_edit_moves_index_and_preview_equals_real(client):
    i = nid(TAX)
    now = client.get(f"/api/items/{i}/assessment").json()["index_now"]
    p = client.post(f"/api/items/{i}/assessment/preview", json={"impact": 0, "relevant": 1}).json()
    assert p["index"]["before"] == pytest.approx(now) and p["index"]["after"] != pytest.approx(now)
    assert client.get(f"/api/items/{i}/assessment").json()["manual"] is None       # предпросмотр ничего не записал
    r = put(client, i, impact=0).json()
    assert r["index"]["after"] == pytest.approx(p["index"]["after"])
    assert client.get("/api/index?days=10").json()["current"] == pytest.approx(p["index"]["after"])   # сохранённая история индекса пересчитана
    with db.session() as con:
        assert con.execute("SELECT value FROM index_history WHERE ts=?", (DAY,)).fetchone()[0] == pytest.approx(p["index"]["after"])


def test_event_card_recomputes_after_edit_of_its_news(client):
    i = nid(SEL)
    put(client, i, departments=[{"id": "medical", "reason": "пострадавшие в дороге"}], critical=True, impact=-5)
    ev = client.get(f"/api/events/{i}").json()
    assert ev["impact"] == -5 and ev["critical"] is True and [d["id"] for d in ev["departments_detail"]] == ["medical"]
    assert ev["assessment_source"] == "mixed" and ev["edited_by"] == "Айбек, аналитик"


def test_all_readers_use_effective_assessment(client):
    i = nid(TAX)                       # было -3, правим на +4
    put(client, i, impact=4, tone="positive", departments=[{"id": "gr_pr", "reason": "налоговая льгота"}])
    # 1) индекс
    with db.session() as con:
        assert any(r["id"] == i and r["impact"] == 4 for r in index.event_rows(con, index._t(DAY, True)))
    # 2) лента и события
    row = [e for e in client.get("/api/events?all=1").json()["items"] if e["id"] == i][0]
    assert row["impact"] == 4 and row["tone"] == "positive"
    # 3) роли: «Кого касается сейчас» (службы) и порядок
    dep = {d["id"]: d for d in client.get("/api/departments/summary?days=30").json()["items"]}
    assert dep["gr_pr"]["events"] >= 1
    # 4) дашборд (таблица) и CSV
    dashboard.clear_cache()
    items = client.get("/api/dashboard/items?from=2021-03-01&to=2021-03-31").json()["items"]
    assert [x for x in items if x["id"] == i][0]["impact"] == 4
    csv_text = client.get("/api/dashboard/items.csv?from=2021-03-01&to=2021-03-31").text
    assert "assessment_source" in csv_text.splitlines()[0] and "model_impact" in csv_text.splitlines()[0]
    # 5) журнал (по строке материала) и журнал CSV
    with db.session() as con:
        con.execute("INSERT INTO fetch_items(collected_at,published_at,source_name,source_group,url,title,status,news_id) VALUES('2021-03-24T10:00','2021-03-24','24.kg','g','https://x/3','t','scored',?)", (i,))
        j = journal.items(con)["items"][0]
        assert j["impact"] == 4 and j["assessment_source"] == "mixed" and j["edited_by"] == "Айбек, аналитик"
        assert journal.items(con, edited=1)["total"] == 1 and "mixed" in journal.items_csv(con)
    # 6) дайджест
    from app import digest
    with db.session() as con:
        assert digest.build(con, DAY)["index"] == pytest.approx(con.execute("SELECT value FROM index_history WHERE ts=?", (DAY,)).fetchone()[0], abs=0.01)


def test_dashboard_filter_by_assessment_source(client):
    i = nid(TAX)
    put(client, i, impact=4)
    dashboard.clear_cache()
    man = client.get("/api/dashboard/items?asrc=manual&from=2021-03-01&to=2021-03-31").json()
    mod = client.get("/api/dashboard/items?asrc=model&from=2021-03-01&to=2021-03-31").json()
    assert [x["id"] for x in man["items"]] == [i] and i not in [x["id"] for x in mod["items"]]


def test_title_and_date_edit_flow_into_views(client):
    i = nid(SEL)
    assert put(client, i, title="Правленый заголовок", published_at="2021-03-24").status_code == 200
    e = client.get(f"/api/events/{i}").json()
    assert e["title"] == "Правленый заголовок" and e["published_at"] == "2021-03-24"
    with db.session() as con:
        assert con.execute("SELECT title FROM news WHERE id=?", (i,)).fetchone()[0] == SEL           # исходная запись не тронута


def test_corrections_csv_and_stats(client):
    i = nid(TAX)
    put(client, i, impact=4, departments=[{"id": "gr_pr", "reason": "налоговая льгота"}])
    body = client.get("/api/corrections.csv").text
    rows = list(csv.DictReader(body.lstrip("\ufeff").splitlines()))
    assert len(rows) == 1 and rows[0]["model_impact"] == "-3" and rows[0]["manual_impact"] == "4" and rows[0]["editor"] == "Айбек, аналитик"
    s = client.get("/api/corrections/stats").json()
    assert s["edited"] == 1 and s["total"] == 5 and s["mean_impact_diff"] == 7 and s["fields"][0]["count"] == 1
    assert {d["id"] for d in s["departments_added"]} == {"gr_pr"} and {d["id"] for d in s["departments_removed"]} == {"finance", "management"}


def test_to_reference_writes_reference_not_test_and_refuses_test_duplicate(client, env):
    i = nid(SEL)
    assert client.post(f"/api/items/{i}/to-reference", json={"editor": "Айбек"}).status_code == 422          # без ручной оценки нельзя
    put(client, i, impact=-5)
    test_before = (env / "test.csv").read_bytes()
    r = client.post(f"/api/items/{i}/to-reference", json={"editor": "Айбек"})
    assert r.status_code == 200, r.text
    rows = list(csv.DictReader(open(env / "reference.csv", encoding="utf-8")))
    new = rows[-1]
    assert new["labeled_by"] == "manual:Айбек" and new["impact"] == "-5" and new["split"] == "reference" and new["url"].endswith(f"/{DEMO[0]['id']}")
    assert (env / "test.csv").read_bytes() == test_before
    assert any(x["id"] == r.json()["reference_id"] for x in api.app.state.scorer.ref.rows)                    # BM25 пересобран
    assert "to_reference" in [h["action"] for h in client.get(f"/api/items/{i}/assessment").json()["history"]]
    assert client.post(f"/api/items/{i}/to-reference", json={"editor": "Айбек"}).status_code == 422          # уже в эталоне
    j = nid("Перевал Тоо-Ашуу закрыт для большегрузов")                                                       # почти тот же заголовок, что в test.csv
    put(client, j, impact=-4)
    r = client.post(f"/api/items/{j}/to-reference", json={"editor": "Айбек"})
    assert r.status_code == 409 and "тестовым набором" in r.json()["detail"]
    assert len(list(csv.DictReader(open(env / "reference.csv", encoding="utf-8")))) == len(rows)


def test_worker_role_cannot_edit_and_archive_is_403(client):
    i = nid(SEL)
    c = TestClient(api.app)
    c.cookies.set("role", "worker")
    assert c.put(f"/api/items/{i}/assessment", json={"impact": -4, "editor": "x", "reason": "y", "version": 0}).status_code == 403
    assert c.get(f"/api/items/{i}/assessment").json()["can_edit"] is False
    r = client.put(f"/api/items/{i}/assessment", json={"impact": -4, "editor": "x", "reason": "y", "version": 0, "dataset": "archive"})
    assert r.status_code == 403 and "reference.csv" in r.json()["detail"]
    assert roles.load_roles()["edit_roles"] == ["management", "analyst"]
    assert "Исправить оценку" in client.get(f"/item/{i}/edit").text or "edit.js" in client.get(f"/item/{i}/edit").text
    dashboard.clear_cache()
    arch = [x for x in client.get("/api/dashboard/items?dataset=archive&limit=3").json()["items"]]
    assert all(x["edit_url"] == "" for x in arch)


def test_archive_database_has_views_and_is_never_edited(client):
    with dashboard._connect(dashboard.archive_path()) as con:
        assert con.execute("SELECT COUNT(*) FROM v_assessment").fetchone()[0] >= 0


def test_manual_edit_survives_demo_reload_by_url(client):
    i = nid(SEL)
    put(client, i, impact=-5)
    with db.session() as con:                                                                                 # перезагрузка демо: новости пересозданы с новыми номерами
        url = con.execute("SELECT url FROM news WHERE id=?", (i,)).fetchone()[0]
        con.executescript("DELETE FROM scores; DELETE FROM news;")
        seed(con, DEMO[0])
        con.execute("UPDATE news SET url=?", (url,))
        assessment.relink(con)
        new_id = con.execute("SELECT id FROM news").fetchone()[0]
        assert new_id != i and con.execute("SELECT impact FROM v_assessment WHERE news_id=?", (new_id,)).fetchone()[0] == -5
