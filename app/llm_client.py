"""HTTP-клиент llama-server (OpenAI-совместимый /v1/chat/completions) с ограниченной генерацией по JSON Schema."""
import threading
import time

import httpx

from . import config
from .llm_prompt import SCHEMA, to_grammar


_G = {}


def _grammar() -> str:
    if "g" not in _G:
        _G["g"] = to_grammar()
    return _G["g"]


class ModelUnavailable(Exception):
    """Сервер модели не отвечает (не запущен, грузится, таймаут). Новость остаётся в очереди — это не ошибка новости."""


class ModelBadOutput(Exception):
    """Ответ получен, но он не подходит (не JSON, нарушена схема) даже после повторов."""


# Модель считает одну новость за раз: и фоновая очередь, и «Проверить новость» ждут этой блокировки
MODEL_LOCK = threading.Lock()


class Client:
    def __init__(self, base_url: str | None = None, transport: httpx.BaseTransport | None = None):
        c = config.load()["llm_core"]
        self.cfg = c
        self.base = (base_url or c["base_url"]).rstrip("/")
        self.http = httpx.Client(timeout=httpx.Timeout(c["timeout_seconds"], connect=5.0), transport=transport)

    # ---- состояние
    def available(self) -> bool:
        try:
            r = self.http.get(self.base.rsplit("/v1", 1)[0] + "/health", timeout=3.0)
            return r.status_code == 200
        except Exception:
            return False

    # ---- запрос
    def payload(self, messages: list[dict], schema: dict | None = None, max_tokens: int | None = None, seed_offset: int = 0) -> dict:
        c = self.cfg
        payload = {
            "model": c["model_name"], "messages": messages, "temperature": c["temperature"], "top_p": c["top_p"], "seed": c["seed"] + seed_offset,
            "max_tokens": max_tokens or c["max_tokens"], "stream": False, "cache_prompt": True,
            "chat_template_kwargs": {"enable_thinking": False},
        }
        if schema is None:   # основная схема ответа — компактная грамматика (JSON без отступов, меньше токенов); чужая схема — через response_format
            payload_extra = {"grammar": _grammar()}
        else:
            payload_extra = {"response_format": {"type": "json_schema", "json_schema": {"name": "answer", "strict": True, "schema": schema}}}
        return {**payload, **payload_extra}

    def chat(self, messages: list[dict], schema: dict | None = None, max_tokens: int | None = None, seed_offset: int = 0) -> dict:
        """Один запрос. Возвращает {text, latency_ms, usage, timings}. ModelUnavailable — если сервер не ответил."""
        t0 = time.time()
        try:
            r = self.http.post(self.base + "/chat/completions", json=self.payload(messages, schema, max_tokens, seed_offset))
        except (httpx.TransportError, httpx.TimeoutException) as e:
            raise ModelUnavailable(f"{type(e).__name__}: {str(e)[:160] or 'нет ответа от сервера модели'}") from e
        if r.status_code >= 500 or r.status_code in (404, 408, 429):
            raise ModelUnavailable(f"сервер модели ответил HTTP {r.status_code}: {r.text[:160]}")
        if r.status_code >= 400:
            raise ModelBadOutput(f"сервер модели отклонил запрос (HTTP {r.status_code}): {r.text[:200]}")
        try:
            data = r.json()
            text = data["choices"][0]["message"]["content"] or ""
        except Exception as e:
            raise ModelBadOutput(f"неожиданный формат ответа сервера: {r.text[:200]}") from e
        return {"text": text, "latency_ms": int((time.time() - t0) * 1000), "usage": data.get("usage") or {}, "timings": data.get("timings") or {}}

    def speed_test(self, title: str, text: str) -> dict:
        from .llm_prompt import build_messages
        out = self.chat(build_messages(title, text, "", "", []))
        t, u = out["timings"], out["usage"]
        return {"text": out["text"], "latency_ms": out["latency_ms"], "completion_tokens": u.get("completion_tokens", t.get("predicted_n", 0)),
                "prompt_tokens": u.get("prompt_tokens", t.get("prompt_n", 0)), "gen_tps": t.get("predicted_per_second", 0.0),
                "prompt_tps": t.get("prompt_per_second", 0.0)}
