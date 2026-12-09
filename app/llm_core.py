"""Ядро оценки новости (уровень 1): Qwen3.5 читает новость и заполняет оценку по схеме кейса.
Наш код: подбор примеров из эталона (BM25), подсказка, схема, валидация, правила согласованности, защита от грубых ошибок
(маркеры из rules.py), кэш, очередь. Модель: чтение текста и заполнение схемы.

Поток: новость → BM25: примеры из эталона → подсказка → Qwen → JSON → проверка → правила-защита → оценка."""
import hashlib
import json
import math
import threading

from pydantic import BaseModel, ValidationError, field_validator

from . import config, departments, llm_prompt, modifiers, rules
from .llm_client import MODEL_LOCK, Client, ModelBadOutput, ModelUnavailable
from .llm_prompt import CAT_KEYS, EXPLANATION_MAX
from .reference import CAT_COLS, Reference, load_reference, read_rows

CATS = ["econ", "polit", "social", "tech", "nature"]
DEPT_SEP = ";"


# ----------------------------------------------------------------------------- проверка ответа модели
class Answer(BaseModel):
    relevant: int
    impact: int
    cat_econ: int
    cat_polit: int
    cat_social: int
    cat_tech: int
    cat_nature: int
    departments: list[dict] = []          # [{id, reason}], главное первым
    status: str = "unknown"
    explanation: str = ""

    @field_validator("relevant")
    @classmethod
    def _rel(cls, v):
        if v not in (0, 1):
            raise ValueError("relevant должен быть 0 или 1")
        return v

    @field_validator("impact")
    @classmethod
    def _imp(cls, v):
        if not -5 <= v <= 5:
            raise ValueError("impact вне диапазона −5…5")
        return v

    @field_validator("cat_econ", "cat_polit", "cat_social", "cat_tech", "cat_nature")
    @classmethod
    def _cat(cls, v):
        if not 0 <= v <= 5:
            raise ValueError("категория вне диапазона 0…5")
        return v

    @field_validator("status")
    @classmethod
    def _status(cls, v):
        if v not in llm_prompt.STATUSES:
            raise ValueError("недопустимый status")
        return v

    @field_validator("departments")
    @classmethod
    def _depts(cls, v):
        return departments.clean(v)       # неизвестные id и повторы отбрасываются, служба без обоснования — ошибка (повтор запроса)

    @field_validator("explanation")
    @classmethod
    def _expl(cls, v):
        v = " ".join((v or "").split())
        return v if len(v) <= EXPLANATION_MAX else v[: EXPLANATION_MAX - 1].rstrip() + "…"


def validate_answer(text: str) -> Answer:
    """Строка JSON → Answer. ValueError, если не JSON или схема нарушена."""
    try:
        data = json.loads(text)
    except ValueError as e:
        raise ValueError(f"не JSON: {e}") from e
    if not isinstance(data, dict):
        raise ValueError("ожидался объект JSON")
    try:
        return Answer.model_validate({k: v for k, v in data.items() if k in Answer.model_fields})
    except ValidationError as e:
        raise ValueError("; ".join(f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors())) from e


# ----------------------------------------------------------------------------- вспомогательное
def rnd(x: float) -> int:
    return int(math.floor(x + 0.5)) if x >= 0 else -int(math.floor(-x + 0.5))


def main_category(cats: dict, raw: dict | None = None) -> str:
    """Максимальная оценка; при равенстве — категория с более медленным затуханием."""
    icfg = config.load()["index"]["categories"]
    best = max(cats.values())
    if best <= 0:
        return ""
    tied = [c for c, v in cats.items() if v == best]
    if raw and len(tied) > 1:
        top = max(raw[c] for c in tied)
        tied = [c for c in tied if raw[c] == top]
    return max(tied, key=lambda c: icfg[c]["half_life_days"])


def tone_of(impact: int) -> str:
    return "positive" if impact > 0 else "negative" if impact < 0 else "neutral"


def flat(res: dict) -> dict:
    """Плоская запись для CSV/БД: cat_* как отдельные поля."""
    out = {k: v for k, v in res.items() if k not in ("cats", "details", "examples", "neighbors", "llm", "departments_detail")}
    for c in CATS:
        out["cat_" + c] = res["cats"][c]
    return out


def emergency_flag(title: str, text: str) -> dict | None:
    """Экстренный флаг без модели: маркеры критических событий (rules.py) и связь с компанией или регионом по ключевым словам.
    Число влияния НЕ выдумываем — только метка «критично, ожидает оценки модели»."""
    info = rules.analyze(title, text)
    if info["critical"] and (info["anchors"] or info["company"] or info["sites"]) and not info["gate"]:
        return {"groups": list(info["critical"]), "anchors": info["anchors"][:3] or info["company"][:3] or info["sites"][:3]}
    return None


class ResponseCache:
    """Кэш сырых ответов модели в JSONL: ключ = хеш(текст новости + модель + версия подсказки + примеры). Повторно не считаем."""

    def __init__(self, path, extra=()):
        """path — свой кэш (дописывается); extra — готовые файлы только для чтения (data/llm_cache_demo.jsonl: ответы на демо-новости, идут в репозитории)."""
        self.path, self.extra, self.lock, self.data = path, list(extra), threading.Lock(), None

    def _load(self):
        if self.data is None:
            self.data = {}
            for p in [*self.extra, self.path]:
                if p and p.exists():
                    for line in p.read_text(encoding="utf-8").splitlines():
                        try:
                            o = json.loads(line)
                            self.data[o["key"]] = o
                        except Exception:
                            continue
        return self.data

    def get(self, key: str):
        with self.lock:
            return self._load().get(key)

    def put(self, key: str, entry: dict) -> None:
        with self.lock:
            self._load()[key] = {"key": key, **entry}
            if self.path:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                with open(self.path, "a", encoding="utf-8") as f:
                    f.write(json.dumps({"key": key, **entry}, ensure_ascii=False) + "\n")


# ----------------------------------------------------------------------------- оценщик
class Scorer:
    def __init__(self, reference: Reference | None = None, client: Client | None = None, cache: ResponseCache | None = None):
        self.ref = reference or load_reference()
        self.client = client or Client()
        self.core = llm_prompt.load_core_examples(self.ref.rows)
        c = config.load()["llm_core"]
        self.cache = cache if cache is not None else ResponseCache(config.ROOT / c["cache"], [config.ROOT / c["cache_demo"]])

    # ---- примеры
    def find_examples(self, title: str, text: str, exclude_ids=(), exclude_urls=()) -> list[dict]:
        c = config.load()["llm_core"]
        found = self.ref.search(title, text, c["k_examples"], exclude_ids=exclude_ids, exclude_urls=exclude_urls)
        core = [r for r in self.core if r["id"] not in exclude_ids and r["url"] not in exclude_urls]
        return llm_prompt.build_examples(found, core)

    @staticmethod
    def cache_key(messages: list[dict]) -> str:
        c = config.load()["llm_core"]
        h = hashlib.sha256()
        for part in (c["model_file"], c["prompt_version"], json.dumps(messages, ensure_ascii=False)):
            h.update(part.encode("utf-8"))
        return h.hexdigest()

    def is_cached(self, title: str, text: str = "", source: str = "", date: str | None = None, exclude_urls=(), exclude_ids=()) -> bool:
        """Есть ли уже ответ модели на эту новость (тогда сервер модели не нужен)."""
        examples = self.find_examples(title, text, exclude_ids=exclude_ids, exclude_urls=exclude_urls)
        return self.cache.get(self.cache_key(llm_prompt.build_messages(title, text, source, date or "", examples))) is not None

    # ---- запрос к модели (с кэшем, повторами и блокировкой «одна новость за раз»)
    def ask(self, messages: list[dict], use_cache: bool = True) -> dict:
        """{text, answer, latency_ms, cached, attempts}. ModelUnavailable — сервер не отвечает; ModelBadOutput — ответ не прошёл проверку."""
        c = config.load()["llm_core"]
        key = self.cache_key(messages)
        hit = self.cache.get(key) if use_cache else None
        if hit:
            try:
                return {"text": hit["text"], "answer": validate_answer(hit["text"]), "latency_ms": hit.get("latency_ms", 0), "cached": True,
                        "attempts": 1}
            except ValueError:
                pass
        last, total = "", 0
        for attempt in range(c["retries"] + 1):
            with MODEL_LOCK:
                out = self.client.chat(messages, seed_offset=attempt)
            total += out["latency_ms"]
            try:
                ans = validate_answer(out["text"])
            except ValueError as e:
                last = f"{e}; ответ: {out['text'][:200]}"
                continue
            self.cache.put(key, {"text": out["text"], "latency_ms": total, "model": c["model_file"], "prompt_version": c["prompt_version"]})
            return {"text": out["text"], "answer": ans, "latency_ms": total, "cached": False, "attempts": attempt + 1}
        raise ModelBadOutput(f"ответ модели не прошёл проверку после {c['retries'] + 1} попыток: {last}")

    def ask_full(self, messages: list[dict], use_cache: bool = True) -> dict:
        """ask + один повторный запрос, если модель написала «касается», но не назвала ни одного подразделения."""
        got = self.ask(messages, use_cache=use_cache)
        a = got["answer"]
        got["dept_retry"] = False
        if a.relevant == 1 and not a.departments:
            retry = messages + [{"role": "assistant", "content": got["text"]},
                                {"role": "user", "content": "Ты не указал ни одного подразделения. Укажи хотя бы одно подразделение (id из списка) "
                                                            "с обоснованием в поле departments. Ответь только JSON по той же схеме."}]
            got["dept_retry"] = True
            try:
                got2 = self.ask(retry, use_cache=use_cache)
            except ModelBadOutput:
                got2 = None
            if got2 and got2["answer"].departments:
                a.departments = got2["answer"].departments
                got["latency_ms"] += got2["latency_ms"]
        return got

    # ---- основной вход
    def score(self, title: str, text: str = "", source: str = "", url: str = "", date: str | None = None, extra_sources: int = 0,
              exclude_urls=(), exclude_ids=(), overrides: dict | None = None, use_cache: bool = True, guard: dict | None = None) -> dict:
        examples = self.find_examples(title, text, exclude_ids=exclude_ids, exclude_urls=exclude_urls)
        messages = llm_prompt.build_messages(title, text, source, date or "", examples)
        got = self.ask_full(messages, use_cache=use_cache)
        return self.finish(got, title, text, examples, guard=guard)

    def finish(self, got: dict, title: str, text: str, examples: list[dict], guard: dict | None = None) -> dict:
        """Ответ модели → оценка: согласованность, тон, главная категория, защита правилами."""
        c = config.load()["llm_core"]
        a: Answer = got["answer"]
        G = {**c["guard"], **(guard or {})}
        K = c["consistency"]
        reasons: list[str] = []
        cats = {k: getattr(a, "cat_" + k) for k in CATS}
        relevant, impact = a.relevant, a.impact
        dept_items = list(a.departments)
        expl = a.explanation
        info = rules.analyze(title, text)
        applied = None
        note = ""

        # --- защита от грубых ошибок (маркеры rules.py); при расхождении берём оценку правил и просим проверить
        kw_status = modifiers.status_factor(title, text)[1]
        weak_status = kw_status in ("planned", "cancelled") or a.status == "cancelled"
        crit_min = config.load()["rules"]["critical"]["min_abs_impact"]
        crit_ok = G["critical"] and rules.critical_applies(info) and not weak_status
        if crit_ok and ((relevant == 0 and info["company"]) or (relevant == 1 and impact > -crit_min)):
            R = config.load()["rules"]["critical"]
            relevant, impact = 1, rules.critical_impact(info, 0.0)
            cats = {k: max(cats[k], int(R["default_cats"][k])) for k in CATS}
            top = max(cats, key=lambda k: (cats[k], config.load()["index"]["categories"][k]["half_life_days"]))
            cats[top] = max(cats[top], abs(impact) - K["max_impact_over_category"])
            applied = "critical"
            note = f"маркеры критического события ({rules.event_phrase(info)}) противоречат ответу модели"
        elif G["reversal"] and relevant == 1 and rules.reversal_applies(info) and impact <= 0 and a.status != "cancelled":
            impact = rules.reversal_impact(abs(impact))
            applied = "reversal"
            note = f"маркеры разворота ({rules.event_phrase(info)}) противоречат ответу модели"
        elif G["gate"] and info["gate"] and relevant == 1:
            gate = info["gate"]
            if gate["cap"] == 0:
                relevant, impact, applied = 0, 0, "gate"
                cats = {k: 0 for k in CATS}
            elif abs(impact) > gate["cap"]:
                impact, applied = int(math.copysign(gate["cap"], impact)), "gate"
            if applied:
                note = f"ограничение правил: {gate['why']}"
        if applied:
            reasons.append("оценка модели поправлена правилами: " + note)
            expl = (expl + " " if expl else "") + f"[Правило: {note}.]"

        # --- согласованность
        if relevant == 0:
            impact, cats = 0, {k: 0 for k in CATS}
            expl = expl or "Не касается компании."
        else:
            maxcat = max(cats.values())
            if impact != 0 and maxcat == 0:
                reasons.append("влияние не нулевое, но все категории равны 0")
            elif abs(impact) > maxcat + K["max_impact_over_category"]:
                reasons.append(f"|влияние| {abs(impact)} больше максимальной категории ({maxcat}) + {K['max_impact_over_category']}")
            if impact == 0 and maxcat == 0:
                reasons.append("модель отметила «касается», но все оценки нулевые")
            if a.status in ("discussed", "planned") and abs(impact) >= K["review_status_abs_impact"] and not applied:
                reasons.append(f"событие только {'обсуждается' if a.status == 'discussed' else 'планируется'}, но |влияние| {abs(impact)}")
        # --- подразделения: ответ модели + правила-связки; relevant = 0 → пусто
        detail, from_rules = [], []
        if relevant:
            hits = departments.rule_hits(title, text, info) if G.get("departments", True) else []
            detail = departments.merge(dept_items, hits)
            from_rules = [d["id"] for d in detail if d["source"] == "rule"]
            if not dept_items:
                reasons.append("модель не назвала подразделений" + (" даже после повторного запроса" if got.get("dept_retry") else "")
                               + ("; взяты по правилам" if detail else ""))
            if not detail:     # ни модели, ни правил: запасной сигнал — ключевые слова справочника
                kw = departments.keyword_hits(title, text)[:1]
                detail = departments.finalize([{"id": i, "reason": "подразделение определено по ключевым словам справочника", "source": "rule"} for i in kw])
                if not detail:
                    reasons.append("подразделения не определены")
        needs_review = bool(reasons)

        # --- уверенность: согласие примеров из эталона с ответом модели
        near = [e["ref"] for e in examples if e.get("source") == "bm25"]
        agree = None
        if near:
            ok = sum(1 for r in near if r["relevant"] == relevant and (relevant == 0 or r["impact"] * impact >= 0))
            agree = ok / len(near)
        conf = "low" if needs_review else ("high" if agree is not None and agree >= K["high_confidence_agreement"] else "medium")

        mc = main_category(cats) if relevant else ""
        det = {"review_reasons": reasons, "llm_status": a.status, "agreement": None if agree is None else round(agree, 3),
               "is_gold_price_news": modifiers.is_gold_price_news(title, text),
               "rules": {"critical": info["critical"], "reversal": info["reversal"], "anchors": info["anchors"], "gate": info["gate"],
                         "applied": applied},
               "departments": {"retried": bool(got.get("dept_retry")), "from_rules": from_rules, "model": [d["id"] for d in dept_items]},
               "model_answer": {"relevant": a.relevant, "impact": a.impact, "cats": {k: getattr(a, "cat_" + k) for k in CATS}}}
        return {
            "relevant": relevant, "impact": impact, "tone": tone_of(impact), "cats": cats, "main_category": mc,
            "departments": departments.legacy(detail), "departments_detail": detail, "explanation": expl, "confidence": conf, "needs_review": int(needs_review),
            "method": "llm", "details": det,
            "examples": [{"ref_id": e["ref"]["id"], "bm25": e["bm25"], "rank": i + 1, "source": e["source"], "title": e["ref"]["title"],
                          "impact": e["ref"]["impact"], "relevant": e["ref"]["relevant"], "url": e["ref"]["url"], "date": e["ref"]["date"],
                          "explanation": e["ref"]["explanation"]} for i, e in enumerate(examples)],
            "llm": {"model": c["model_name"], "build": c["llama_cpp_build"], "latency_ms": got["latency_ms"], "raw": got["text"],
                    "prompt_version": c["prompt_version"], "cached": got["cached"], "status": a.status},
        }


__all__ = ["Scorer", "Reference", "load_reference", "read_rows", "flat", "main_category", "emergency_flag", "ModelUnavailable", "ModelBadOutput",
           "CATS", "CAT_COLS", "DEPT_SEP", "validate_answer", "Answer", "ResponseCache", "tone_of"]
