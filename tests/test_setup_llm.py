"""Загрузчик модели: докачка после обрыва, прогресс для шапки сайта, проверка размера. Локальный HTTP-сервер, без интернета и модели."""
import http.server
import json
import sys
import threading

import pytest

from app import llm_server

sys.path.insert(0, str(llm_server.config.ROOT / "scripts"))
import setup_llm  # noqa: E402

DATA = bytes(range(256)) * 8192   # 2 МБ


class Handler(http.server.BaseHTTPRequestHandler):
    cut_first = False            # первый ответ обрывается на полпути (имитация обрыва сети)
    ranges: list = []

    def log_message(self, *a):
        pass

    def do_GET(self):
        rng = self.headers.get("Range")
        start = int(rng.split("=")[1].rstrip("-")) if rng else 0
        Handler.ranges.append(rng)
        body = DATA[start:]
        self.send_response(206 if rng else 200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if Handler.cut_first and not rng:
            self.wfile.write(body[: len(body) // 2])
            self.wfile.flush()
            self.close_connection = True
            return
        self.wfile.write(body)


@pytest.fixture
def server(tmp_path, monkeypatch):
    Handler.cut_first, Handler.ranges = False, []
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setattr(llm_server, "progress_path", lambda: tmp_path / "download.json")
    monkeypatch.setattr(setup_llm.time, "sleep", lambda s: None)
    yield f"http://127.0.0.1:{srv.server_address[1]}/f.bin"
    srv.shutdown()


def test_download_writes_file_and_progress(server, tmp_path):
    dst = tmp_path / "m" / "model.gguf"
    setup_llm.download(server, dst, label="Qwen", stage="model")
    assert dst.read_bytes() == DATA and not dst.with_name("model.gguf.part").exists()
    p = json.loads((tmp_path / "download.json").read_text(encoding="utf-8"))
    assert p["state"] == "downloading" and p["stage"] == "model" and p["label"] == "Qwen" and p["total"] == len(DATA)


def test_download_resumes_from_part_file(server, tmp_path):
    dst = tmp_path / "model.gguf"
    dst.with_name("model.gguf.part").write_bytes(DATA[:700_000])           # остался от прошлого запуска
    setup_llm.download(server, dst)
    assert dst.read_bytes() == DATA and Handler.ranges == ["bytes=700000-"]


def test_download_survives_connection_drop(server, tmp_path):
    Handler.cut_first = True
    dst = tmp_path / "model.gguf"
    setup_llm.download(server, dst)
    assert dst.read_bytes() == DATA and Handler.ranges[0] is None and Handler.ranges[1].startswith("bytes=")   # вторая попытка — докачка


def test_download_status_for_site_header(tmp_path, monkeypatch):
    monkeypatch.setattr(llm_server, "progress_path", lambda: tmp_path / "download.json")
    assert llm_server.download_status() is None
    setup_llm.write_progress(state="downloading", stage="model", label="Qwen", done=1_500_000_000, total=3_000_000_000, percent=50.0)
    st = llm_server.download_status()
    assert st["percent"] == 50.0 and st["stale"] is False
    (tmp_path / "download.json").write_text(json.dumps({"state": "done"}), encoding="utf-8")
    assert llm_server.download_status() is None
    (tmp_path / "download.json").write_text(json.dumps({"state": "downloading", "updated": 1}), encoding="utf-8")
    assert llm_server.download_status()["stale"] is True                     # запись давняя: загрузка оборвана
