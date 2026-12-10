#!/usr/bin/env python3
"""Ставит локальную модель оценки: llama-server (llama.cpp, фиксированная сборка из config.yaml) в llm/bin/ и
GGUF-файл Qwen3.5 в models/qwen/. Затем делает пробный запрос и печатает скорость.

  python scripts/setup_llm.py                  # всё сразу
  python scripts/setup_llm.py --variant vulkan # сборка llama-server для видеокарты без CUDA
  python scripts/setup_llm.py --no-test        # только скачать

Нужен интернет один раз: llama-server ~25–40 МБ, модель Qwen3.5-4B Q4_K_M ~3 ГБ. Размер модели и сборка меняются в config.yaml
(llm/manifest.json — те же ссылки, размеры и SHA-256 для справки; их совпадение с config.yaml проверяет tests/test_manifest.py).
Скачивание докачивается после обрыва (файл .part), проверяется по SHA-256, токены Hugging Face не нужны (модель публичная).
Ход скачивания пишется в llm/download.json: по нему сайт показывает «Модель загружается: 45%» и работает в демо-режиме."""
import argparse
import hashlib
import json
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
MODEL_URL = "https://huggingface.co/{repo}/resolve/main/{file}"
USER_AGENT = {"User-Agent": "alliance-index-setup/1.0"}
RETRIES = 6          # обрыв соединения: столько раз пробуем докачать с того же места


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_progress(**kw) -> None:
    """llm/download.json: состояние для шапки сайта (см. llm_server.download_status)."""
    p = llm_server.progress_path()
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps({**kw, "updated": time.time()}, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, p)
    except OSError:
        pass   # прогресс — удобство, а не условие работы


def download(url: str, dst: Path, label: str = "", stage: str = "") -> None:
    """Скачивает url в dst через dst.part. Если .part уже есть (обрыв, повторный запуск) — докачивает с того же места (HTTP Range).
    При обрыве сети пробует снова до RETRIES раз. Готовый файл появляется под своим именем только после полного скачивания."""
    part = dst.with_name(dst.name + ".part")
    dst.parent.mkdir(parents=True, exist_ok=True)
    last_err = None
    for attempt in range(1, RETRIES + 1):
        start = part.stat().st_size if part.exists() else 0
        headers = dict(USER_AGENT)
        if start:
            headers["Range"] = f"bytes={start}-"
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as r:
                if start and r.status != 206:       # сервер не поддержал докачку: начинаем сначала
                    start = 0
                length = int(r.headers.get("Content-Length") or 0)
                total = start + length if length else 0
                if start:
                    print(f"  докачиваю с {start / 1e6:.1f} МБ", flush=True)
                done, t0, shown = start, time.time(), 0.0
                with open(part, "ab" if start else "wb") as f:
                    while True:
                        chunk = r.read(1 << 20)
                        if not chunk:
                            break
                        f.write(chunk)
                        done += len(chunk)
                        if time.time() - shown > 0.5:
                            shown = time.time()
                            pct = done / total * 100 if total else 0
                            print(f"\r  {done / 1e6:8.1f} / {total / 1e6:.1f} МБ ({pct:.0f}%)", end="", flush=True)
                            write_progress(state="downloading", stage=stage, label=label, done=done, total=total, percent=round(pct, 1))
                if total and done < total:
                    raise ConnectionError(f"получено {done} из {total} байт")
            print(f"\r  скачано {done / 1e6:.1f} МБ" + " " * 24, flush=True)
            os.replace(part, dst)
            return
        except (OSError, ConnectionError) as e:   # URLError, обрыв, таймаут
            last_err = e
            print(f"\n  обрыв загрузки ({type(e).__name__}: {e}); попытка {attempt} из {RETRIES}, продолжу с места обрыва", flush=True)
            write_progress(state="downloading", stage=stage, label=label, note="обрыв, повторяю", done=part.stat().st_size if part.exists() else 0, total=0, percent=0)
            time.sleep(min(2 * attempt, 15))
    write_progress(state="error", stage=stage, label=label, error=str(last_err))
    raise SystemExit(f"Не удалось скачать {url}: {last_err}\nПовторите команду: недокачанная часть сохранена и будет продолжена.")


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
        download(url, arc, label="llama-server", stage="server")
        write_progress(state="verifying", stage="server", label="llama-server")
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
        write_progress(state="verifying", stage="model", label=c["model_name"])
        got = sha256_of(dst)
        if got == c["model_sha256"]:
            print(f"Модель уже скачана и проверена: {dst}")
            llm_server.progress_path().unlink(missing_ok=True)
            return dst
        print("Файл модели есть, но контрольная сумма не совпала — скачиваю заново")
        dst.unlink()
    url = MODEL_URL.format(repo=c["model_repo"], file=c["model_file"])
    print(f"Скачиваю модель {c['model_repo']} / {c['model_file']} (~3 ГБ для 4B Q4_K_M) с Hugging Face…")
    print(f"  {url}")
    part = dst.with_name(dst.name + ".part")
    if force and part.exists():
        part.unlink()
    download(url, dst, label=c["model_name"], stage="model")
    write_progress(state="verifying", stage="model", label=c["model_name"])
    got = sha256_of(dst)
    if got != c["model_sha256"]:
        dst.unlink()
        write_progress(state="error", stage="model", label=c["model_name"], error="контрольная сумма не совпала")
        raise SystemExit(f"Контрольная сумма модели не совпала.\n  ожидали {c['model_sha256']}\n  получили {got}\n"
                         "Файл удалён. Проверьте model_sha256 в config.yaml и llm/manifest.json (мог измениться файл в репозитории) и повторите.")
    print("  SHA-256 модели совпал")
    llm_server.progress_path().unlink(missing_ok=True)
    return dst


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
    llm_server.progress_path().unlink(missing_ok=True)
    return 0 if a.no_test else smoke_test()


if __name__ == "__main__":
    sys.exit(main())
