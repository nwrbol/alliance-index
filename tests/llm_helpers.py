"""Общие помощники тестов ядра: подмена сервера модели, маленький эталон, ответы в формате схемы."""
import json

from app import config
from app.llm_client import ModelUnavailable
from app.llm_core import ResponseCache, Reference, Scorer
from app.retrieval import Retriever

CATS = ["econ", "polit", "social", "tech", "nature"]


def ref_row(i, title, relevant, impact, cats=(0, 0, 0, 0, 0), depts="", text="", split="reference", expl="Пояснение команды.", detail=""):
    r = {"id": f"r{i}", "title": title, "text": text, "url": f"https://ref/{i}", "relevant": relevant, "impact": impact, "departments": depts, "departments_detail": detail,
         "explanation": expl, "date": "2020-01-01", "split": split}
    for c, v in zip(CATS, cats):
        r["cat_" + c] = v
    return r


def dept(dep_id, reason=None):
    return {"id": dep_id, "reason": reason or f"по факту из новости ({dep_id})"}


def answer(relevant=1, impact=-3, cats=(0, 0, 0, 3, 2), departments=("logistics",), status="occurred", explanation="Перевал закрыт → срыв поставок."):
    """departments: id или (id, обоснование) или готовый dict {id, reason}."""
    deps = [d if isinstance(d, dict) else dept(*d) if isinstance(d, tuple) else dept(d) for d in departments]
    d = {"relevant": relevant, "impact": impact, "departments": deps, "status": status, "explanation": explanation}
    for c, v in zip(CATS, cats):
        d["cat_" + c] = v
    return d


class FakeClient:
    """Вместо llama-server: отдаёт заготовленные ответы по очереди (строка или dict); исключение в списке — ошибка сервера."""

    def __init__(self, *replies):
        self.replies, self.calls, self.seeds = list(replies), [], []

    def chat(self, messages, schema=None, max_tokens=None, seed_offset=0):
        self.calls.append(messages)
        self.seeds.append(seed_offset)
        r = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        if isinstance(r, Exception):
            raise r
        text = r if isinstance(r, str) else json.dumps(r, ensure_ascii=False)
        return {"text": text, "latency_ms": 7, "usage": {}, "timings": {}}

    def available(self):
        return True


FILLER = ["Спортсмен выиграл турнир по борьбе", "Новый ресторан открылся в центре Бишкека", "Курс доллара вырос на два сома",
          "Депутаты обсудили бюджет на следующий год", "В больнице Оша открыли новое отделение", "Певица выпустила новый альбом",
          "Нацбанк повысил учётную ставку", "Школьники победили на олимпиаде по математике"]


def corpus(*rows):
    """Эталон для тестов: нужные строки плюс разнотемный «наполнитель» (BM25 на корпусе из двух строк даёт нулевой IDF)."""
    return list(rows) + [ref_row(100 + i, t, 0, 0) for i, t in enumerate(FILLER)]


def make_scorer(client, rows=None, monkeypatch=None):
    rows = rows if rows is not None else corpus(ref_row(1, "Перевал Тоо-Ашуу закрыт из-за лавины", 1, -4, (0, 0, 0, 4, 3), "logistics"))
    if monkeypatch is not None:   # без постоянного набора из data/: в синтетическом эталоне таких id нет
        monkeypatch.setitem(config.load()["llm_core"], "fewshot_core", "data/__none__.csv")
    return Scorer(Reference(rows, Retriever(rows)), client=client, cache=ResponseCache(None))


UNAVAILABLE = ModelUnavailable("connection refused")
