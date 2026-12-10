"""Запуск и остановка llama-server (llama.cpp): локальный OpenAI-совместимый сервер модели на 127.0.0.1.
Сайт работает и без него: если сервер не поднялся, новости ждут в очереди (см. scoring_queue.py)."""
import atexit
import os
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

import httpx

from . import config


def cfg() -> dict:
    return config.load()["llm_core"]


def server_path() -> Path:
    p = config.ROOT / cfg()["server_bin"]
    return p.with_suffix(".exe") if os.name == "nt" and p.suffix != ".exe" else p


def model_path() -> Path:
    return config.ROOT / cfg()["model_dir"] / cfg()["model_file"]


def platform_key() -> str:
    """windows-cpu, linux-vulkan, macos-arm64… — ключ в llm_core.llama_cpp_assets."""
    arm = platform.machine().lower() in ("arm64", "aarch64")
    if sys.platform == "darwin":
        return "macos-arm64" if arm else "macos-x64"
    if arm:
        raise RuntimeError("Готовые сборки в config.yaml описаны для x86-64; для ARM скачайте llama-server вручную в llm/bin/")
    return f"{'windows' if os.name == 'nt' else 'linux'}-{cfg()['llama_variant']}"


def installed() -> bool:
    return server_path().exists() and model_path().exists()


def progress_path() -> Path:
    return config.ROOT / "llm" / "download.json"


def download_status() -> dict | None:
    """Состояние скачивания модели для шапки сайта: {state: downloading|verifying|error, stage, label, done, total, percent}.
    None — ничего не скачивается (всё на месте или скачивание не запускалось). Запись старше 2 минут считается оборванной."""
    try:
        d = json.loads(progress_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if d.get("state") == "done":
        return None
    d["stale"] = time.time() - d.get("updated", 0) > 120
    return d


def health_url() -> str:
    c = cfg()
    return f"http://{c['host']}:{c['port']}/health"


def is_healthy(timeout: float = 2.0) -> bool:
    try:
        r = httpx.get(health_url(), timeout=timeout)
        return r.status_code == 200 and r.json().get("status", "ok") == "ok"
    except Exception:
        return False


def command() -> list[str]:
    c = cfg()
    cmd = [str(server_path()), "-m", str(model_path()), "--host", c["host"], "--port", str(c["port"]),
           "-c", str(c["ctx_size"]), "--parallel", "1", "--no-webui", "--seed", str(c["seed"]),
           "--chat-template-kwargs", '{"enable_thinking": false}',   # режим рассуждений выключен: он замедляет ответ и ломает JSON
           "--reasoning-budget", "0"]
    if c.get("threads"):
        cmd += ["-t", str(c["threads"])]
    if c.get("gpu_layers"):
        cmd += ["-ngl", str(c["gpu_layers"])]
    return cmd


_proc: subprocess.Popen | None = None


def start(wait: bool = True, log_path: Path | None = None) -> bool:
    """Запускает llama-server подпроцессом и ждёт /health (до startup_timeout). Возвращает True, если сервер отвечает.
    Если на порту уже отвечает сервер — берём его, второй не запускаем."""
    global _proc
    if is_healthy():
        return True
    if not installed():
        return False
    log_path = log_path or (config.ROOT / "llm" / "llama-server.log")
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log = open(log_path, "wb")
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    _proc = subprocess.Popen(command(), stdout=log, stderr=subprocess.STDOUT, cwd=str(server_path().parent), creationflags=flags)
    atexit.register(stop)
    if not wait:
        return True
    deadline = time.time() + cfg()["startup_timeout"]
    while time.time() < deadline:
        if _proc.poll() is not None:      # процесс завершился сам: смотрим llm/llama-server.log
            return False
        if is_healthy():
            return True
        time.sleep(1.0)
    return False


def stop() -> None:
    global _proc
    if _proc and _proc.poll() is None:
        _proc.terminate()
        try:
            _proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            _proc.kill()
    _proc = None


def build_info() -> str:
    return cfg()["llama_cpp_build"]
