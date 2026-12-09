"""Оценка новости целиком: kNN по эталону + правила-модификаторы + объяснение (раздел 5.3–5.8)."""
import json
import math
from datetime import datetime

import numpy as np

from . import config, embedder, modifiers
from .preprocess import model_text, detect_lang, clean_text
from .reference import Reference, load_reference, CAT_COLS

CATS = ["econ", "polit", "social", "tech", "nature"]
DEPT_SEP = ";"


def rnd(x: float) -> int:
    return int(math.floor(x + 0.5)) if x >= 0 else -int(math.floor(-x + 0.5))


def params(overrides: dict | None = None) -> dict:
    p = dict(config.load()["neighbors"])
    p.update(overrides or {})
    return p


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


class Scorer:
    def __init__(self, reference: Reference | None = None):
        self.ref = reference or load_reference()

    # ---- основной вход
    def score(self, title: str, text: str = "", source: str = "", url: str = "", date: str | None = None,
              extra_sources: int = 0, exclude_urls=(), qvec: np.ndarray | None = None, overrides: dict | None = None) -> dict:
        P = params(overrides)
        if qvec is None:
            qvec = embedder.embed(model_text(title, text))[0]
        nb = self.ref.search(qvec, P["k"], exclude_urls=exclude_urls)
        return self.score_from_neighbors(nb, title, text, source, url, extra_sources, P)

    def score_from_neighbors(self, nb: list[dict], title, text, source, url, extra_sources, P) -> dict:
        reasons = []
        sims = [n["similarity"] for n in nb]
        w = [max(s, 0.0) ** P["weight_power"] for s in sims]
        wsum = sum(w) or 1e-9
        rel_flags = [n["ref"]["relevant"] == 1 for n in nb]
        share = sum(wi for wi, f in zip(w, rel_flags) if f) / wsum
        best = sims[0] if sims else 0.0

        # --- 5.3 касается ли компании
        relevant = share >= P["relevant_share"] and best >= P["min_similarity"]
        lo, hi = P["review_band"]
        if lo <= share <= hi:
            reasons.append(f"доля релевантных соседей {share:.2f} близка к границе")
        if best < P["review_similarity"]:
            reasons.append(f"низкое сходство с эталоном ({best:.2f})")

        mods = modifiers.apply_all(title, text, source, url, extra_sources)
        result = {"relevant": 0, "impact": 0, "tone": "neutral", "cats": {c: 0 for c in CATS},
                  "main_category": "", "departments": "", "method": "knn+rules"}
        det = {"relevant_share": round(share, 3), "best_similarity": round(best, 3), "k": P["k"],
               "modifiers": mods, "is_gold_price_news": modifiers.is_gold_price_news(title, text)}

        top = nb[:2]
        if not relevant:
            names = "; ".join(f"«{n['ref']['title'][:60]}»" for n in top)
            expl = f"0. Не касается компании: ближайшие новости эталона ({names}) не влияют на её работу."
        else:
            rel_nb = [(n, wi) for n, wi, f in zip(nb, w, rel_flags) if f]
            rw = sum(wi for _, wi in rel_nb) or 1e-9
            # --- 5.4 категории: взвешенное среднее по релевантным соседям (нерелевантные дали бы нули и размыли оценку)
            raw = {c: sum(wi * n["ref"]["cat_" + c] for n, wi in rel_nb) / rw for c in CATS}
            cats = {c: max(0, min(5, rnd(v))) for c, v in raw.items()}
            # --- 5.5 влияние: знак — взвешенное большинство, сила — средний |impact| голосов этого знака
            pos = sum(wi for n, wi in rel_nb if n["ref"]["impact"] > 0)
            neg = sum(wi for n, wi in rel_nb if n["ref"]["impact"] < 0)
            votes = pos + neg
            if votes <= 0:
                sign, strength = 0, 0.0
            else:
                sign = 1 if pos >= neg else -1
                side = [(abs(n["ref"]["impact"]), wi) for n, wi in rel_nb if n["ref"]["impact"] * sign > 0]
                strength = sum(a * wi for a, wi in side) / (sum(wi for _, wi in side) or 1e-9)
                if abs(pos - neg) / votes < P["sign_margin"]:
                    reasons.append("голоса «+» и «−» соседей почти равны")
            mtot = mods["total"]
            impact = rnd(sign * min(5.0, strength * mtot))
            impact = max(-5, min(5, impact))
            # согласованность с категориями (как в разметке эталона)
            maxcat = max(cats.values())
            limit = maxcat + P["max_impact_over_category"]
            if abs(impact) > limit:
                impact = int(math.copysign(limit, impact))
            if impact != 0 and maxcat == 0:
                top_c = max(raw, key=raw.get)
                cats[top_c] = 1
                maxcat = 1
            check = min(5.0, maxcat * mtot)
            det["impact_check"] = round(check, 2)
            if abs(abs(impact) - check) > P["check_gap"]:
                reasons.append(f"|impact|={abs(impact)} расходится с проверкой по категориям ({check:.1f})")
            det["votes"] = {"pos": round(pos / rw, 3), "neg": round(neg / rw, 3), "strength": round(strength, 2)}
            # --- 5.6 подразделения
            dw: dict[str, float] = {}
            for n, wi in rel_nb:
                for d in [x for x in n["ref"]["departments"].split(DEPT_SEP) if x]:
                    dw[d] = dw.get(d, 0.0) + wi
            depts = [d for d, v in sorted(dw.items(), key=lambda kv: -kv[1]) if v / rw > P["dept_share"]]
            # --- 5.7 главная категория
            result.update(relevant=1, impact=impact, tone="positive" if impact > 0 else "negative" if impact < 0 else "neutral",
                          cats=cats, departments=DEPT_SEP.join(depts), main_category=main_category(cats, raw))
            # --- 5.8 объяснение
            expl = self._explain(impact, [n for n, _ in rel_nb][:2] or top, mods)

        needs_review = bool(reasons)
        conf = "low" if needs_review else ("high" if best >= P["high_confidence_similarity"] else "medium")
        det["review_reasons"] = reasons
        result.update(explanation=expl, confidence=conf, needs_review=int(needs_review))
        result["details"] = det
        result["neighbors"] = [{"ref_id": n["ref"]["id"], "similarity": round(n["similarity"], 4), "rank": n["rank"],
                                "title": n["ref"]["title"], "impact": n["ref"]["impact"], "relevant": n["ref"]["relevant"],
                                "explanation": n["ref"]["explanation"], "url": n["ref"]["url"], "date": n["ref"]["date"]}
                               for n in nb]
        return result

    @staticmethod
    def _explain(impact: int, top: list[dict], mods: dict) -> str:
        """Шаблон: «{impact}. Похоже на «{сосед1}» ({impact1}) и «{сосед2}» ({impact2}). {статус}. {источник}. {объяснение соседа}»"""
        def short(t):
            t = clean_text(t)
            return t if len(t) <= 70 else t[:67] + "…"
        head = f"{impact:+d}" if impact else "0"
        parts = []
        if top:
            s = f"Похоже на «{short(top[0]['ref']['title'])}» ({top[0]['ref']['impact']:+d})"
            if len(top) > 1:
                s += f" и «{short(top[1]['ref']['title'])}» ({top[1]['ref']['impact']:+d})"
            parts.append(s)
        parts += [mods["status"]["phrase"], mods["source"]["phrase"]]
        if top and top[0]["ref"]["explanation"]:
            parts.append(top[0]["ref"]["explanation"].rstrip("."))
        return f"{head}. " + ". ".join(p.rstrip(".") for p in parts) + "."


def flat(res: dict) -> dict:
    """Плоская запись для CSV/БД: cat_* как отдельные поля."""
    out = {k: v for k, v in res.items() if k not in ("cats", "details", "neighbors")}
    for c in CATS:
        out["cat_" + c] = res["cats"][c]
    return out
