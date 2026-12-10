#!/usr/bin/env python3
"""Единая точка входа: python run.py   (из любой папки, в том числе кнопкой Run в VS Code).

Сначала автоподготовка (только стандартная библиотека): папка проекта, версия Python, окружение .venv,
библиотеки из requirements.txt, локальная модель Qwen3.5 (llama-server + GGUF, scripts/setup_llm.py). Затем: сервер модели →
база → эталон → сайт, и браузер открывается сам. Если модель не поднялась, сайт всё равно стартует: новости ждут в очереди.

Использование: python run.py [--port 8000] [--host H] [--mode demo|live] [--no-browser]
"""
import hashlib
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)  # работает из любой текущей папки
sys.path.insert(0, str(ROOT))

VENV = ROOT / ".venv"
REQ = ROOT / "requirements.txt"
WHEELS = ROOT / "wheels"
SUPPORTED = ((3, 11), (3, 12))
CHILD_ENV = "ALLIANCE_RUN_CHILD"   # внутренний: run.py уже перезапущен из .venv
NO_VENV_ENV = "ALLIANCE_NO_VENV"   # =1: не создавать .venv (Docker, свой venv)


def say(msg):
    print("[подготовка] " + msg, flush=True)


def pause_and_exit(code=1):
    try:
        input("\nНажмите Enter, чтобы закрыть окно…")
    except (EOFError, KeyboardInterrupt, RuntimeError):
        pass
    sys.exit(code)


def fail(title, what, todo):
    print("\n" + "=" * 70, flush=True)
    print("ОШИБКА: " + title, flush=True)
    print("Что случилось: " + what, flush=True)
    print("Что сделать:   " + todo, flush=True)
    print("=" * 70, flush=True)
    pause_and_exit(1)


def venv_python():
    return VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def in_project_venv():
    try:
        return Path(sys.prefix).resolve() == VENV.resolve()
    except OSError:
        return False


def python_version_of(py):
    """(major, minor) интерпретатора py или None, если он не запускается."""
    try:
        out = subprocess.run([str(py), "-c", "import sys;print(sys.version_info[0], sys.version_info[1])"],
                             capture_output=True, text=True, timeout=60)
        if out.returncode != 0:
            return None
        a, b = out.stdout.split()[:2]
        return int(a), int(b)
    except Exception:
        return None


def check_python():
    v = sys.version_info
    ver = "%d.%d.%d" % (v[0], v[1], v[2])
    if (v[0], v[1]) not in SUPPORTED:
        fail("не подходит версия Python (%s)" % ver,
             "проекту нужен Python 3.12 (подходит и 3.11). Библиотеки для более новых версий (например 3.14) "
             "ещё не собраны, установка на них падает.",
             "установите Python 3.12 с https://www.python.org/downloads/ (галочка «Add python.exe to PATH») "
             "и запустите:  py -3.12 run.py")
    say("Python %s — ок" % ver)


def deps_hash():
    data = REQ.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def pip(py, args):
    cmd = [str(py), "-m", "pip", "--disable-pip-version-check"] + args
    return subprocess.call(cmd, env=dict(os.environ, PYTHONUTF8="1", PIP_NO_INPUT="1"))


def ensure_venv():
    """Создаёт .venv (или пересоздаёт, если он сломан или от другого Python). Возвращает путь к его python."""
    py = venv_python()
    if py.exists():
        ver = python_version_of(py)
        if ver in SUPPORTED:
            return py
        say("окружение .venv не работает на этом компьютере (создано другим Python) — пересоздаю…")
        shutil.rmtree(VENV, ignore_errors=True)
    say("создаю окружение .venv…")
    import venv
    try:
        venv.create(str(VENV), with_pip=True)
    except Exception as e:  # noqa: BLE001
        shutil.rmtree(VENV, ignore_errors=True)
        fail("не удалось создать окружение .venv", str(e),
             "проверьте, что в папке проекта есть место и права на запись; при установке Python "
             "должна быть включена опция «pip»")
    if not py.exists():
        fail("окружение .venv создано неполностью", "нет файла " + str(py),
             "удалите папку .venv и запустите python run.py ещё раз")
    return py


def ensure_deps(py):
    if not REQ.exists():
        fail("нет файла requirements.txt", "в папке проекта не найден requirements.txt",
             "распакуйте архив проекта целиком и запустите python run.py ещё раз")
    marker = VENV / ".deps_hash"
    want = deps_hash()
    have = marker.read_text(encoding="utf-8").strip() if marker.exists() else ""
    if have == want:
        say("библиотеки установлены — ок")
        return
    say("ставлю библиотеки (первый раз — несколько минут)…")
    rc = None
    if WHEELS.is_dir():
        say("пробую установить без интернета из папки wheels/…")
        rc = pip(py, ["install", "--no-index", "--find-links", str(WHEELS), "-r", str(REQ)])
        if rc != 0:
            say("из wheels/ установить не удалось — пробую через интернет…")
    if rc != 0:
        rc = pip(py, ["install", "-r", str(REQ)])
    if rc != 0:
        fail("не удалось установить библиотеки (код %s)" % rc,
             "pip завершился с ошибкой — чаще всего нет интернета или он блокирует pypi.org.",
             "проверьте подключение и запустите python run.py ещё раз; без интернета положите рядом с run.py "
             "папку wheels/ с нужными пакетами")
    marker.write_text(want, encoding="utf-8")
    say("библиотеки установлены")


def prepare_and_relaunch():
    """Всё, что делается до импорта сторонних библиотек. В обычном случае не возвращается:
    перезапускает run.py интерпретатором .venv. Возвращается только когда уже работаем в .venv."""
    if os.environ.get(NO_VENV_ENV) or os.environ.get(CHILD_ENV):
        return  # Docker / повторный запуск из .venv: подготовка уже сделана
    check_python()
    if in_project_venv():
        ensure_deps(Path(sys.executable))
        return
    py = ensure_venv()
    ensure_deps(py)
    say("запускаю сайт в окружении .venv…")
    try:
        rc = subprocess.call([str(py), str(Path(__file__).resolve())] + sys.argv[1:],
                             env=dict(os.environ, **{CHILD_ENV: "1"}))
    except KeyboardInterrupt:
        rc = 0
    sys.exit(rc)


def ensure_llm():
    """Ставит llama-server и модель Qwen3.5, если их ещё нет (нужен интернет один раз). Возвращает True, если всё на месте."""
    from app import llm_server
    if llm_server.installed():
        say("локальная модель найдена: " + llm_server.model_path().name)
        return True
    say("локальной модели нет — скачиваю llama-server (~25 МБ) и Qwen3.5 (~3 ГБ для 4B Q4_K_M), нужен интернет, это один раз. "
        "Сайт уже работает в демо-режиме; ход загрузки виден в шапке сайта…")
    rc = subprocess.call([sys.executable, str(ROOT / "scripts" / "setup_llm.py"), "--no-test"], env=dict(os.environ, PYTHONUTF8="1"))
    if rc != 0 or not llm_server.installed():
        say("ПРЕДУПРЕЖДЕНИЕ: модель не установлена (код %s). Сайт запустится, но новости будут ждать в очереди. "
            "Повторите: python scripts/setup_llm.py" % rc)
        return False
    say("модель установлена")
    return True


def port_is_free(host, port):
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", port)) != 0


def open_browser_later(port):
    def worker():
        import socket
        import webbrowser
        for _ in range(240):  # ждём старта сервера до 2 минут
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(0.5)
                if s.connect_ex(("127.0.0.1", port)) == 0:
                    break
            time.sleep(0.5)
        else:
            return
        time.sleep(1.0)
        webbrowser.open("http://localhost:%d" % port)
    threading.Thread(target=worker, daemon=True).start()


def serve():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--host")
    ap.add_argument("--port", type=int)
    ap.add_argument("--mode", choices=["demo", "live"], help="переопределяет mode из config.yaml")
    ap.add_argument("--no-browser", action="store_true", help="не открывать браузер")
    a = ap.parse_args()

    from app import config, db, llm_server
    cfg = config.load()
    if a.mode:
        cfg["mode"] = a.mode
    host = a.host or cfg["server"]["host"]
    port = a.port or cfg["server"]["port"]
    if not port_is_free(host, port):
        fail("порт %d занят" % port, "на этом порту уже работает другая программа (возможно, сайт уже запущен).",
             "закройте её или запустите на другом порту:  python run.py --port %d" % (port + 1))

    llm_ok = False
    if llm_server.installed():
        say("локальная модель найдена: " + llm_server.model_path().name)
        say("запускаю сервер модели (llama.cpp %s)…" % cfg["llm_core"]["llama_cpp_build"])
        llm_ok = llm_server.start()
        say("сервер модели готов" if llm_ok else "сервер модели не поднялся (журнал: llm/llama-server.log) — сайт запустится, новости будут ждать в очереди")
    else:
        # первый запуск: модель качается в фоне, сайт открывается сразу (демо работает на готовых ответах data/llm_cache_demo.jsonl),
        # а когда загрузка закончится, сервер модели поднимается сам и очередь начинает оценивать новости
        def install_in_background():
            if ensure_llm():
                say("запускаю сервер модели (llama.cpp %s)…" % cfg["llm_core"]["llama_cpp_build"])
                ok = llm_server.start()
                say("сервер модели готов: новости из очереди оцениваются" if ok else "сервер модели не поднялся (журнал: llm/llama-server.log)")
        threading.Thread(target=install_in_background, daemon=True, name="llm-install").start()

    db.init()
    print("[1/4] База данных готова:", config.path("db"), flush=True)
    from app.llm_core import load_reference
    ref = load_reference()
    print(f"[2/4] Эталон: {len(ref.rows)} новостей (подбор примеров BM25, без нейросети)", flush=True)
    mname = cfg["llm_core"]["model_name"]
    print(f"[3/4] Режим: {cfg['mode']}; модель оценки {mname}: " + ("работает" if llm_ok else
          "загружается в фоне, пока работает демо" if not llm_server.installed() else "недоступна, новости ждут в очереди"), flush=True)
    print("[4/4] Запускаю сайт: http://localhost:%d  (остановка: Ctrl+C)" % port, flush=True)
    if not a.no_browser:
        open_browser_later(port)
    import uvicorn
    try:
        uvicorn.run("app.api:app", host=host, port=port, log_level="info")
    finally:
        llm_server.stop()   # llama-server гасим вместе с сайтом


def main():
    try:
        for stream in (sys.stdout, sys.stderr):
            if hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass
    try:
        prepare_and_relaunch()
        serve()
    except KeyboardInterrupt:
        print("\nОстановлено.")
    except SystemExit:
        raise
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        fail("непредвиденная ошибка при запуске", "%s: %s" % (type(e).__name__, e),
             "перешлите текст выше разработчику; можно попробовать удалить папку .venv и запустить ещё раз")


if __name__ == "__main__":
    main()
