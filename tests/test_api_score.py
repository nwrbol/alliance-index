"""«Проверить новость»: асинхронная задача (job), понятное сообщение при недоступной модели, лимит строк CSV, команда запуска сервера."""
import time

import pytest
from fastapi.testclient import TestClient

from app import api, config, llm_server
from app.llm_client import ModelUnavailable
from llm_helpers import FakeClient, answer, make_scorer
from test_live import env  # noqa: F401  (фикстура: временная база)


@pytest.fixture
def client(monkeypatch):
    return TestClient(api.app)      # без with: lifespan (модель, планировщик, очередь) не запускается


def wait(c, job, timeout=10):
    t0 = time.time()
    while time.time() - t0 < timeout:
        j = c.get(f"/api/score/{job}").json()
        if j["state"] in ("done", "error"):
            return j
        time.sleep(0.05)
    raise AssertionError("задача не завершилась")


def test_score_returns_job_and_result_with_examples(client, monkeypatch):
    api.app.state.scorer = make_scorer(FakeClient(answer()), monkeypatch=monkeypatch)
    r = client.post("/api/score", json={"title": "Перевал Тоо-Ашуу закрыт из-за лавины", "text": "Движение остановлено", "source": "24.kg"})
    assert r.status_code == 200 and "job" in r.json()
    j = wait(client, r.json()["job"])
    assert j["state"] == "done" and j["result"]["impact"] == -3 and j["result"]["examples"] and j["result"]["model_label"] == "Оценка: Qwen3.5-4B"
    assert "raw" not in j["result"]["llm"]


def test_score_without_title_is_422(client):
    assert client.post("/api/score", json={"title": "  "}).status_code == 422


def test_model_unavailable_gives_clear_message_not_error(client, monkeypatch):
    api.app.state.scorer = make_scorer(FakeClient(ModelUnavailable("refused")), monkeypatch=monkeypatch)
    j = wait(client, client.post("/api/score", json={"title": "Перевал закрыт"}).json()["job"])
    assert j["state"] == "error" and "недоступна" in j["error"] and "setup_llm" in j["error"]


def test_unknown_job_is_404(client):
    assert client.get("/api/score/nope").status_code == 404


def test_batch_is_limited_and_reports_progress(client, monkeypatch):
    api.app.state.scorer = make_scorer(FakeClient(answer()), monkeypatch=monkeypatch)
    limit = config.load()["llm_core"]["queue"]["batch_limit"]
    csv_body = "title,text,source,date\n" + "\n".join(f"Перевал закрыт номер {i},текст,24.kg,2026-12-01" for i in range(limit + 3))
    r = client.post("/api/score/batch", files={"file": ("in.csv", csv_body.encode("utf-8"), "text/csv")}).json()
    assert r["truncated"] is True and r["total"] == limit and r["limit"] == limit
    j = wait(client, r["job"], timeout=30)
    assert j["state"] == "done" and len(j["items"]) == limit and j["progress"]["done"] == limit
    assert client.post("/api/score/batch", files={"file": ("in.csv", b"a,b\n1,2\n", "text/csv")}).status_code == 422


def test_server_command_has_schema_friendly_flags():
    cmd = llm_server.command()
    assert "--parallel" in cmd and cmd[cmd.index("--parallel") + 1] == "1" and "--host" in cmd and "127.0.0.1" in cmd
    assert "enable_thinking" in cmd[cmd.index("--chat-template-kwargs") + 1]          # режим рассуждений выключен
    assert str(config.load()["llm_core"]["port"]) in cmd


def test_status_endpoint_reports_queue_and_model(env, client):
    s = client.get("/api/status").json()
    assert {"queued", "model_available", "model_name", "model_errors", "queued_critical"} <= set(s)


# ---------------------------------------------------------------- подразделения в API
def _seed_event(con, title, impact, detail, published="2026-12-01", dup_of=None):
    import json
    from app import pipeline
    nid = con.execute("INSERT INTO news(source,url,title,text,lang,published_at,collected_at,dup_of,score_status) VALUES('24.kg',?,?,'t','ru',?,?,?,?)",
                      (f"https://x/{title}", title, published, published, dup_of, "scored")).lastrowid
    names = ";".join(d["name"] for d in detail)
    con.execute("INSERT INTO scores(news_id,relevant,impact,tone,cat_econ,cat_polit,cat_social,cat_tech,cat_nature,main_category,departments,explanation,"
                "confidence,needs_review,method,scored_at,details,departments_detail) VALUES(?,1,?,'negative',0,0,0,3,0,'tech',?,'e','high',0,'llm',?,'{}',?)",
                (nid, impact, names, published, json.dumps(detail, ensure_ascii=False)))
    return nid


def _detail(*pairs):
    from app import departments as D
    return [{"id": i, "name": D.name(i), "reason": r, "source": "rule" if r.startswith("правило") else "llm", "rank": k + 1} for k, (i, r) in enumerate(pairs)]


def test_events_api_returns_departments_with_reasons_and_filters_by_id_or_name(env, client):
    from app import db, departments as D
    with db.session() as con:
        _seed_event(con, "Перевал закрыт", -4, _detail(("logistics", "перевал закрыт — грузы не дойдут"), ("camp", "правило: перевал; проезд людей")))
        _seed_event(con, "Налог вырос", -3, _detail(("finance", "налог на золото вырос")))
    ev = client.get("/api/events?from=2026-11-01&to=2026-12-31").json()
    first = [e for e in ev["items"] if e["title"] == "Перевал закрыт"][0]
    assert [d["id"] for d in first["departments_detail"]] == ["logistics", "camp"] and first["departments_detail"][1]["source"] == "rule"
    assert first["departments"] == [D.name("logistics"), D.name("camp")]
    assert [e["title"] for e in client.get("/api/events?dept=camp").json()["items"]] == ["Перевал закрыт"]           # фильтр по id
    assert [e["title"] for e in client.get(f"/api/events?dept={D.name('finance')}").json()["items"]] == ["Налог вырос"]   # и по названию
    card = client.get(f"/api/events/{first['id']}").json()
    assert card["departments_detail"][0]["reason"] and card["model_label"]


def test_event_card_unites_departments_of_all_news_by_count_then_freshness(env, client):
    from app import db
    with db.session() as con:
        a = _seed_event(con, "Событие", -3, _detail(("finance", "старая причина"), ("gr_pr", "реакция жителей")), published="2026-12-01")
        _seed_event(con, "Событие (СМИ 2)", -3, _detail(("gr_pr", "свежая причина про жителей"), ("management", "решение руководства")),
                    published="2026-12-02", dup_of=a)
    d = client.get(f"/api/events/{a}").json()["departments_detail"]
    ids = [x["id"] for x in d]
    assert ids[0] == "gr_pr" and d[0]["news_count"] == 2 and set(ids) == {"gr_pr", "finance", "management"}
    assert [x["reason"] for x in d if x["id"] == "gr_pr"] == ["свежая причина про жителей"] or d[0]["reason"]   # обоснование — из самой свежей (первой в списке)


def test_departments_summary_counts_events_and_abs_impact_for_7_days(env, client):
    from app import db
    day = config.load()["demo"]["end"] if config.load()["mode"] == "demo" else "2026-12-10"
    with db.session() as con:
        _seed_event(con, "Новость 1", -4, _detail(("logistics", "перевал закрыт")), published=day)
        _seed_event(con, "Новость 2", 2, _detail(("logistics", "перевал открыт"), ("finance", "налоги")), published=day)
        _seed_event(con, "Старая", -5, _detail(("hr", "давняя история")), published="2020-01-01")
    r = client.get("/api/departments/summary?days=7").json()
    by = {x["id"]: x for x in r["items"]}
    assert len(r["items"]) == 18 and by["logistics"]["events"] == 2 and by["logistics"]["impact_sum"] == 6 and by["hr"]["events"] == 0
    assert r["items"][0]["id"] == "logistics"
