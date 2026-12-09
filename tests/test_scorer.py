import numpy as np
import pytest

from app.reference import Reference
from app.scorer import Scorer, params, CATS


def ref_row(i, title, relevant, impact, cats=(0, 0, 0, 0, 0), depts="", expl="Пояснение."):
    r = {"id": f"r{i}", "title": title, "text": "", "url": f"u{i}", "relevant": relevant, "impact": impact,
         "departments": depts, "explanation": expl, "date": "2020-01-01"}
    for c, v in zip(CATS, cats):
        r["cat_" + c] = v
    return r


def nbs(rows, sims):
    return [{"ref": r, "similarity": s, "rank": i + 1} for i, (r, s) in enumerate(zip(rows, sims))]


def run(rows, sims, title="Тест", text="", source="24.kg", over=None):
    sc = Scorer(Reference(rows, np.zeros((len(rows), 2), dtype="float32")))
    return sc.score_from_neighbors(nbs(rows, sims), title, text, source, "https://24.kg/x", 0, params(over))


def test_irrelevant_gives_zeros():
    rows = [ref_row(i, "Спорт", 0, 0) for i in range(5)]
    r = run(rows, [0.9, 0.8, 0.8, 0.7, 0.7])
    assert r["relevant"] == 0 and r["impact"] == 0 and r["tone"] == "neutral"
    assert all(v == 0 for v in r["cats"].values()) and r["departments"] == ""


def test_low_similarity_is_not_relevant_and_flagged():
    rows = [ref_row(i, "Перевал закрыт", 1, -4, (0, 0, 0, 4, 3)) for i in range(5)]
    r = run(rows, [0.2] * 5)
    assert r["relevant"] == 0 and r["needs_review"] == 1 and r["confidence"] == "low"


def test_negative_sign_and_ranges():
    rows = [ref_row(i, "Перевал Өтмөк закрыт", 1, -4, (0, 0, 0, 4, 3), "Рудник;Закупки и логистика") for i in range(7)]
    r = run(rows, [0.9] * 7, title="Перевал закрыт из-за лавины на 3 дня")
    assert r["relevant"] == 1 and r["impact"] < 0 and r["tone"] == "negative"
    assert -5 <= r["impact"] <= 5 and all(0 <= v <= 5 for v in r["cats"].values())
    assert r["main_category"] == "tech"
    assert "Рудник" in r["departments"]
    assert abs(r["impact"]) <= max(r["cats"].values()) + 1


def test_positive_sign():
    rows = [ref_row(i, "Цена золота рекорд", 1, 4, (4, 0, 0, 0, 0)) for i in range(7)]
    r = run(rows, [0.85] * 7, title="Цена золота обновила максимум")
    assert r["impact"] > 0 and r["tone"] == "positive"


def test_planned_weaker_than_done():
    rows = [ref_row(i, "Налог на золото", 1, -4, (4, 3, 0, 0, 0)) for i in range(7)]
    done = run(rows, [0.9] * 7, title="Принят закон о повышении налога на золото")
    plan = run(rows, [0.9] * 7, title="Обсуждают повышение налога на золото")
    assert abs(plan["impact"]) < abs(done["impact"])


def test_cancelled_zeroes_impact():
    rows = [ref_row(i, "Перевал закрыт", 1, -4, (0, 0, 0, 4, 3)) for i in range(7)]
    r = run(rows, [0.9] * 7, title="Информация о закрытии перевала опровергнута")
    assert r["impact"] == 0 and r["tone"] == "neutral"


def test_tie_votes_need_review():
    rows = [ref_row(0, "a", 1, 3, (3, 0, 0, 0, 0)), ref_row(1, "b", 1, -3, (3, 0, 0, 0, 0))] * 3
    r = run(rows, [0.9] * 6)
    assert r["needs_review"] == 1
