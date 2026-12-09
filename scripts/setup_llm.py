#!/usr/bin/env python3
"""Ставит локальную модель оценки: llama-server (llama.cpp, фиксированная сборка из config.yaml) в llm/bin/ и
GGUF-файл Qwen3.5 в models/qwen/. Затем делает пробный запрос и печатает скорость.

  python scripts/setup_llm.py                  # всё сразу
  python scripts/setup_llm.py --variant vulkan # сборка llama-server для видеокарты без CUDA
  python scripts/setup_llm.py --no-test        # только скачать

Нужен интернет один раз: llama-server ~25–40 МБ, модель Qwen3.5-4B Q4_K_M ~3 ГБ. Размер модели и сборка меняются в config.yaml."""
import argparse
import hashlib
import os
import shutil
import sys
import tarfile
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app import config, llm_server  # noqa: E402

RELEASE_URL = "https://github.com/ggml-org/llama.cpp/releases/download/{build}/{file}"
USER_AGENT = {"User-Agent": "alliance-index-setup/1.0"}


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download(url: str, dst: Path) -> None:
    req = urllib.request.Request(url, headers=USER_AGENT)
    with urllib.request.urlopen(req, timeout=60) as r, open(dst, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done, t0 = 0, time.time()
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            if total:
                print(f"\r  {done / 1e6:7.1f} / {total / 1e6:.1f} МБ", end="", flush=True)
        print(f"\r  скачано {done / 1e6:.1f} МБ за {time.time() - t0:.0f} с" + " " * 20)


def ensure_server(variant: str | None = None, force: bool = False) -> Path:
    c = config.load()["llm_core"]
    if variant:
        c["llama_variant"] = variant
    exe = llm_server.server_path()
    stamp = exe.parent / ".build"
    want = f"{c['llama_cpp_build']}/{c['llama_variant']}"
    if exe.exists() and not force and stamp.exists() and stamp.read_text().strip() == want:
        print(f"llama-server уже установлен: сборка {want} ({exe})")
        return exe
    key = llm_server.platform_key()
    asset = c["llama_cpp_assets"].get(key)
    if not asset:
        raise SystemExit(f"В config.yaml нет сборки llama.cpp для «{key}» (llm_core.llama_cpp_assets)")
    url = RELEASE_URL.format(build=c["llama_cpp_build"], file=asset["file"])
    print(f"Скачиваю llama-server {c['llama_cpp_build']} ({key}): {url}")
    with tempfile.TemporaryDirectory() as tmp:
        arc = Path(tmp) / asset["file"]
        download(url, arc)
        got = sha256_of(arc)
        if got != asset["sha256"]:
            raise SystemExit(f"Контрольная сумма архива не совпала.\n  ожидали {asset['sha256']}\n  получили {got}\nФайл не установлен.")
        print("  SHA-256 совпал")
        out = Path(tmp) / "x"
        out.mkdir()
        if arc.suffix == ".zip":
            with zipfile.ZipFile(arc) as z:
                z.extractall(out)
        else:
            with tarfile.open(arc) as t:
                t.extractall(out, filter="data")
        found = next(out.rglob(exe.name), None)
        if not found:
            raise SystemExit(f"В архиве нет {exe.name}")
        if exe.parent.exists():
            shutil.rmtree(exe.parent)
        shutil.copytree(found.parent, exe.parent)
    if os.name != "nt":
        exe.chmod(0o755)
    stamp.write_text(want)
    print("llama-server установлен:", exe)
    return exe


def ensure_model(force: bool = False) -> Path:
    c = config.load()["llm_core"]
    dst = llm_server.model_path()
    if dst.exists() and not force:
        got = sha256_of(dst)
        if got == c["model_sha256"]:
            print(f"Модель уже скачана и проверена: {dst}")
            return dst
        print("Файл модели есть, но контрольная сумма не совпала — скачиваю заново")
        dst.unlink()
    from huggingface_hub import hf_hub_download
    print(f"Скачиваю модель {c['model_repo']} / {c['model_file']} (~3 ГБ для 4B Q4_K_M)…")
    dst.parent.mkdir(parents=True, exist_ok=True)
    path = hf_hub_download(repo_id=c["model_repo"], filename=c["model_file"], local_dir=str(dst.parent))   # только этот файл
    got = sha256_of(Path(path))
    if got != c["model_sha256"]:
        raise SystemExit(f"Контрольная сумма модели не совпала.\n  ожидали {c['model_sha256']}\n  получили {got}\n"
                         "Проверьте model_sha256 в config.yaml (мог измениться файл в репозитории) и повторите.")
    print("  SHA-256 модели совпал")
    return Path(path)


def smoke_test() -> int:
    from app import llm_client
    print("Запускаю llama-server и делаю пробный запрос…")
    t0 = time.time()
    if not llm_server.start():
        print("Сервер не поднялся за", config.load()["llm_core"]["startup_timeout"], "с. Журнал: llm/llama-server.log")
        return 1
    print(f"  сервер готов за {time.time() - t0:.0f} с")
    cl = llm_client.Client()
    news = ("В Таласской области закрыт перевал Тоо-Ашуу из-за схода лавины",
            "Движение по трассе Бишкек — Талас остановлено, МЧС расчищает дорогу. Вахтовые автобусы идут в объезд.")
    out = cl.speed_test(*news)
    print(f"  ответ за {out['latency_ms'] / 1000:.1f} с; сгенерировано {out['completion_tokens']} ток. ({out['gen_tps']:.1f} ток/с), "
          f"промпт {out['prompt_tokens']} ток. ({out['prompt_tps']:.1f} ток/с)")
    print("  ответ модели:", out["text"][:300].replace("\n", " "))
    llm_server.stop()
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", choices=["cpu", "vulkan"], help="сборка llama-server (по умолчанию из config.yaml)")
    ap.add_argument("--force", action="store_true", help="скачать заново")
    ap.add_argument("--no-test", action="store_true")
    a = ap.parse_args()
    ensure_server(a.variant, a.force)
    ensure_model(a.force)
    return 0 if a.no_test else smoke_test()


if __name__ == "__main__":
    sys.exit(main())
