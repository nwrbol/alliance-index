FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PYTHONUTF8=1
# libgomp1 — OpenMP для llama.cpp (сборка для CPU)
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
# llama-server (llama.cpp, сборка из config.yaml) и модель Qwen3.5 скачиваются при сборке образа,
# чтобы запуск работал без интернета. Нужно ~4 ГБ на диске при сборке, не меньше 8 ГБ памяти при работе (для 4B Q4_K_M).
RUN python scripts/setup_llm.py --no-test
ENV ALLIANCE_NO_VENV=1 HF_HUB_OFFLINE=1
EXPOSE 8000
# run.py поднимает llama-server внутри контейнера (127.0.0.1:8081), ждёт /health и запускает сайт
CMD ["python", "run.py", "--no-browser"]
