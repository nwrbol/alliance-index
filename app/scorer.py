"""Оценка новости целиком: kNN по эталону + правила-модификаторы + объяснение (раздел 5.3–5.8)."""
import json
import math
import re
from datetime import datetime

import numpy as np

from . import config, embedder, modifiers, rules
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
        info = rules.analyze(title, text)
        gate = info["gate"]
        R = config.load()["rules"]
        best = nb[0]["similarity"] if nb else 0.0
        # --- 5.2 только близкие соседи: сходство не ниже (лучшее − close_margin); вес = сходство ** weight_power
        close = [n for n in nb if n["similarity"] >= best - P["close_margin"]] or nb[:1]
        w = [max(n["similarity"], 0.0) ** P["weight_power"] for n in close]
        wsum = sum(w) or 1e-9
        rel_flags = [n["ref"]["relevant"] == 1 for n in close]
        share = sum(wi for wi, f in zip(w, rel_flags) if f) / wsum

        # --- 5.3 касается ли компании: сначала место/контекст, потом соседи
        relevant_knn = share >= P["relevant_share"] and best >= P["min_similarity"]
        forced = rules.critical_applies(info) and bool(info["company"])     # назвали компанию и описали погром — касается точно
        relevant = relevant_knn or forced
        if gate and gate["cap"] == 0:
            relevant = False
        lo, hi = P["review_band"]
        if not gate and lo <= share <= hi:
            reasons.append(f"доля релевантных соседей {share:.2f} близка к границе")
        if not gate and best < P["review_similarity"] and not forced:
            reasons.append(f"низкое сходство с эталоном ({best:.2f})")

        mods = modifiers.apply_all(title, text, source, url, extra_sources)
        use_reversal = relevant and rules.reversal_applies(info)
        if use_reversal:   # «снят карантин», «возобновлены работы»: событие произошло, статус «отменён» не обнуляет влияние
            mods["status"] = {"factor": 1.0, "key": "reversal", "phrase": "Развернулось прежнее ограничение: влияние в полную силу"}
            mods["total"] = mods["scale"]["factor"] * mods["source"]["factor"]
        use_critical = (relevant and not use_reversal and rules.critical_applies(info)
                        and mods["status"]["key"] not in ("planned", "cancelled"))
        result = {"relevant": 0, "impact": 0, "tone": "neutral", "cats": {c: 0 for c in CATS},
                  "main_category": "", "departments": "", "method": "knn+rules"}
        det = {"relevant_share": round(share, 3), "best_similarity": round(best, 3), "k": P["k"], "close_neighbors": len(close),
               "modifiers": mods, "is_gold_price_news": modifiers.is_gold_price_news(title, text),
               "rules": {"critical": info["critical"], "reversal": info["reversal"], "anchors": info["anchors"],
                         "gate": gate, "applied": None}}
        similar = close[:2]

        if not relevant:
            why = gate["why"] if gate else "ближайшие новости эталона не влияют на её работу"
            expl = self._explain_irrelevant(title, why, similar)
        else:
            rel_nb = [(n, wi) for n, wi, f in zip(close, w, rel_flags) if f]
            rw = sum(wi for _, wi in rel_nb) or 1e-9
            if rel_nb:
                # --- 5.4 категории: взвешенное среднее по релевантным близким соседям
                raw = {c: sum(wi * n["ref"]["cat_" + c] for n, wi in rel_nb) / rw for c in CATS}
            else:
                raw = {c: float(v) for c, v in R["critical"]["default_cats"].items()}
            cats = {c: max(0, min(5, rnd(v))) for c, v in raw.items()}
            # --- 5.5 влияние: знак — взвешенное большинство; если ближайшие соседи единодушны и спорят с остальными — решают они
            pos = sum(wi for n, wi in rel_nb if n["ref"]["impact"] > 0)
            neg = sum(wi for n, wi in rel_nb if n["ref"]["impact"] < 0)
            votes = pos + neg
            sign, strength = 0, 0.0
            if votes > 0:
                sign = 1 if pos >= neg else -1
                nearest = [n["ref"]["impact"] for n, _ in rel_nb[: P["nearest_decide_n"]] if n["ref"]["impact"] != 0]
                if nearest and all(x * nearest[0] > 0 for x in nearest) and nearest[0] * sign < 0:
                    sign = 1 if nearest[0] > 0 else -1
                    reasons.append("знак по ближайшим соседям отличается от остальных — решили ближайшие")
                elif abs(pos - neg) / votes < P["sign_margin"]:
                    reasons.append("голоса «+» и «−» соседей почти равны")
                side = [(abs(n["ref"]["impact"]), wi) for n, wi in rel_nb if n["ref"]["impact"] * sign > 0]
                strength = sum(a * wi for a, wi in side) / (sum(wi for _, wi in side) or 1e-9)
            mtot = mods["total"]
            impact = max(-5, min(5, rnd(sign * min(5.0, strength * mtot))))
            applied = None
            if use_critical:
                neg_side = [(abs(n["ref"]["impact"]), wi) for n, wi in rel_nb if n["ref"]["impact"] < 0]
                s_neg = sum(a * wi for a, wi in neg_side) / (sum(wi for _, wi in neg_side) or 1e-9) if neg_side else 0.0
                impact = rules.critical_impact(info, s_neg)
                applied = "critical"
            elif use_reversal:
                all_abs = [(abs(n["ref"]["impact"]), wi) for n, wi in rel_nb if n["ref"]["impact"] != 0]
                s_all = sum(a * wi for a, wi in all_abs) / (sum(wi for _, wi in all_abs) or 1e-9) if all_abs else 0.0
                impact = rules.reversal_impact(s_all)
                applied = "reversal"
            elif gate:
                pass
            if applied:
                reasons = [r for r in reasons if "голоса" not in r and "ближайшим" not in r]
                # категории согласуем с силой события
                if applied == "critical":
                    for c, v in R["critical"]["default_cats"].items():
                        cats[c] = max(cats[c], int(v))
                top_c = max(cats, key=lambda c: (cats[c], raw[c]))
                cats[top_c] = max(cats[top_c], abs(impact) - P["max_impact_over_category"])
            if gate and gate["cap"] is not None:
                if abs(impact) > gate["cap"]:
                    impact = int(math.copysign(gate["cap"], impact)) if impact else 0
                    applied = (applied or "") + f" +cap_{gate['kind']}"
            det["rules"]["applied"] = applied
            # согласованность с категориями (как в разметке эталона) — только для пути «соседи»
            maxcat = max(cats.values())
            if not applied:
                limit = maxcat + P["max_impact_over_category"]
                if abs(impact) > limit:
                    impact = int(math.copysign(limit, impact))
                if impact != 0 and maxcat == 0:
                    top_c = max(raw, key=raw.get)
                    cats[top_c] = 1
                    maxcat = 1
                check = min(5.0, maxcat * mtot)
                det["impact_check"] = round(check, 2)
                if not gate and abs(abs(impact) - check) > P["check_gap"]:
                    reasons.append(f"|impact|={abs(impact)} расходится с проверкой по категориям ({check:.1f})")
            det["votes"] = {"pos": round(pos / rw, 3), "neg": round(neg / rw, 3), "strength": round(strength, 2)}
            # --- 5.6 подразделения
            dw: dict[str, float] = {}
            for n, wi in rel_nb:
                for d in [x for x in n["ref"]["departments"].split(DEPT_SEP) if x]:
                    dw[d] = dw.get(d, 0.0) + wi
            depts = [d for d, v in sorted(dw.items(), key=lambda kv: -kv[1]) if v / rw > P["dept_share"]]
            if applied == "critical" and not depts:
                depts = list(R["critical"]["departments"])
            # --- 5.7 главная категория
            mc = main_category(cats, raw)
            result.update(relevant=1, impact=impact, tone="positive" if impact > 0 else "negative" if impact < 0 else "neutral",
                          cats=cats, departments=DEPT_SEP.join(depts), main_category=mc)
            # --- 5.8 объяснение: из самой новости (что случилось + статус + категория); соседи — только «похожие события»
            expl = self._explain(impact, title, info, applied, mods, cats, mc, similar, gate)

        needs_review = bool(reasons)
        conf = "low" if needs_review else ("high" if best >= P["high_confidence_similarity"] else "medium")
        det["review_reasons"] = reasons
        result.update(explanation=expl, confidence=conf, needs_review=int(needs_review))
        result["details"] = det
        result["neighbors"] = [{"ref_id": n["ref"]["id"], "similarity": round(n["similarity"], 4), "rank": n["rank"],
                                "title": n["ref"]["title"], "impact": n["ref"]["impact"], "relevant": n["ref"]["relevant"],
                                "explanation": n["ref"]["explanation"], "url": n["ref"]["url"], "date": n["ref"]["date"],
                                "close": n["similarity"] >= best - P["close_margin"]}
                               for n in nb]
        return result

    @staticmethod
    def _headline(title: str, limit: int = 130) -> str:
        t = clean_text(title)
        t = re.sub(r"[.\s]*(?:ФОТО|ВИДЕО|Фото|Видео|ФОТО/ВИДЕО)(?:[,\s]*(?:ФОТО|ВИДЕО|Фото|Видео))*\s*(?:\([^)]*\))?\s*$", "", t).strip()
        return t if len(t) <= limit else t[: limit - 1].rstrip() + "…"

    @staticmethod
    def _similar_phrase(similar: list[dict]) -> str:
        """«Похожие события» — только названия и оценки соседей, их объяснения не переносим."""
        def short(t):
            t = clean_text(t)
            return t if len(t) <= 70 else t[:67] + "…"
        if not similar:
            return ""
        return "Похожие события: " + "; ".join(f"«{short(n['ref']['title'])}» ({n['ref']['impact']:+d})" for n in similar) + "."

    @classmethod
    def _explain_irrelevant(cls, title: str, why: str, similar: list[dict]) -> str:
        parts = [f"0. Не касается компании: {why}.", f"Что случилось: «{cls._headline(title)}»."]
        sp = cls._similar_phrase(similar)
        return " ".join(parts + ([sp] if sp else []))

    @classmethod
    def _explain(cls, impact: int, title: str, info: dict, applied: str | None, mods: dict, cats: dict, main_cat: str,
                 similar: list[dict], gate: dict | None) -> str:
        """«{влияние}. Что случилось: «заголовок» (тип события). Статус: … Категория: … Похожие события: …»"""
        icfg = config.load()["index"]["categories"]
        head = f"{impact:+d}" if impact else "0"
        parts = [f"Что случилось: «{cls._headline(title)}»"]
        ev = rules.event_phrase(info)
        if applied and applied.startswith("critical") and ev:
            parts[0] += f" ({ev}; критическое событие, влияние не слабее −4)"
        elif applied and applied.startswith("reversal") and ev:
            parts[0] += f" ({ev}; разворот — влияние положительное)"
        parts[0] += "."
        status_key = mods["status"]["key"]
        parts.append("Статус: " + ("ограничение снято или работа возобновлена" if status_key == "reversal"
                                   else modifiers.STATUS_LABEL.get(status_key, "не указан")) + ".")
        if main_cat:
            parts.append(f"Категория: {icfg[main_cat]['label']} ({cats[main_cat]}/5).")
        if gate:
            parts.append(f"Ограничение: {gate['why']} — влияние не больше ±{gate['cap']}.")
        sp = cls._similar_phrase(similar)
        if sp:
            parts.append(sp)
        return f"{head}. " + " ".join(parts)


def flat(res: dict) -> dict:
    """Плоская запись для CSV/БД: cat_* как отдельные поля."""
    out = {k: v for k, v in res.items() if k not in ("cats", "details", "neighbors")}
    for c in CATS:
        out["cat_" + c] = res["cats"][c]
    return out
