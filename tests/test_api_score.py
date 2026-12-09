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
