"""Второе мнение LLM — выключено по умолчанию. Результат хранится отдельно и никогда не заменяет оценку."""
import json

import httpx

from . import config


def second_opinion(title: str, text: str) -> dict | None:
    cfg = config.load()["llm"]
    if not cfg["enabled"]:
        return None
    prompt = ("Оцени влияние новости на золотодобывающую компанию «Альянс Алтын» (Джеруй, Талас). "
              "Ответь JSON: {\"relevant\":0|1,\"impact\":-5..5,\"comment\":\"...\"}.\n" + title + "\n" + (text or "")[:1500])
    try:
        r = httpx.post(cfg["url"], json={"model": cfg["model"], "prompt": prompt, "stream": False, "format": "json"},
                       timeout=cfg["timeout_seconds"])
        r.raise_for_status()
        return json.loads(r.json().get("response", "{}"))
    except Exception:  # таймаут/ошибка: система продолжает работу, новость остаётся с пометкой
        return None


def check_and_store(con, news_id: int, title: str, text: str) -> None:
    res = second_opinion(title, text)
    if res is not None:
        from .pipeline import now_iso
        con.execute("INSERT OR REPLACE INTO llm_checks(news_id,result,created_at) VALUES(?,?,?)",
                    (news_id, json.dumps(res, ensure_ascii=False), now_iso()))
