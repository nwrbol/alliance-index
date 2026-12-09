"""Подбор похожих новостей из эталона — лексический поиск BM25 (без нейросети): rank-bm25 + стемминг snowballstemmer.
Найденные примеры идут в подсказку Qwen и показываются на сайте («Примеры из эталона, которые видела модель»)."""
import re

import snowballstemmer
from rank_bm25 import BM25Okapi

from . import config

_RU = snowballstemmer.stemmer("russian")
_EN = snowballstemmer.stemmer("english")
_WORD = re.compile(r"[a-zа-яөүңё0-9]+", re.I)
_STOP = set("и в во не что он на я с со как а то все она так его но да ты к у же вы за бы по только ее мне было вот от меня еще нет о из ему "
            "теперь когда даже ну вдруг ли если уже или ни быть был него до вас нибудь опять уж вам ведь там потом себя ничего ей может они "
            "тут где есть надо ней для мы тебя их чем была сам чтоб без будто чего раз тоже себе под будет ж тогда кто этот того потому этого "
            "какой совсем ним здесь этом один почти мой тем чтобы нее сейчас были куда зачем всех никогда можно при наконец два об другой хоть "
            "после над больше тот через эти нас про всего них какая много разве три эту моя впрочем хорошо свою этой перед иногда лучше чуть "
            "том нельзя такой им более всегда конечно всю между the of to in and a for on at is are was by with as from that this it".split())


def tokenize(text: str) -> list[str]:
    toks = []
    for w in _WORD.findall((text or "").lower().replace("ё", "е")):
        if w in _STOP or len(w) < 2:
            continue
        if w.isdigit():
            toks.append(w)
        elif re.search(r"[а-я]", w):
            toks.append(_RU.stemWord(w))
        else:
            toks.append(_EN.stemWord(w))
    return toks


def _doc_tokens(title: str, text: str, c: dict) -> list[str]:
    t = tokenize(title)
    return t * int(c["title_weight"]) + tokenize((text or "")[: c["doc_text_chars"]])


class Retriever:
    """BM25 по строкам эталона. Строки с split != reference в индекс не попадают никогда."""

    def __init__(self, rows: list[dict]):
        self.c = config.load()["retrieval"]
        self.rows = [r for r in rows if r.get("split", "reference") == "reference"]
        self.bm25 = BM25Okapi([_doc_tokens(r["title"], r["text"], self.c) for r in self.rows]) if self.rows else None

    def search(self, title: str, text: str, k: int, exclude_ids=(), exclude_urls=()) -> list[dict]:
        """Топ-k эталонных новостей: [{ref, bm25, rank}], по убыванию балла. exclude_* — для leave-one-out и оценки качества."""
        if not self.bm25:
            return []
        q = tokenize(title) * int(self.c["title_weight"]) + tokenize((text or "")[: self.c["query_text_chars"]])
        if not q:
            return []
        scores = self.bm25.get_scores(q)
        order = sorted(range(len(self.rows)), key=lambda i: -scores[i])
        out = []
        for i in order:
            r = self.rows[i]
            if scores[i] <= self.c["min_score"] or r["id"] in exclude_ids or r["url"] in exclude_urls:
                continue
            out.append({"ref": r, "bm25": round(float(scores[i]), 3), "rank": len(out) + 1})
            if len(out) >= k:
                break
        return out
