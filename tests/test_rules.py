import numpy as np

from app import rules, modifiers
from app.reference import Reference
from app.scorer import Scorer, params, CATS
from test_scorer import ref_row, nbs


def score(rows, sims, title, text="", over=None):
    sc = Scorer(Reference(rows, np.zeros((len(rows), 2), dtype="float32")))
    return sc.score_from_neighbors(nbs(rows, sims), title, text, "24.kg", "https://24.kg/x", 0, params(over))


POS = [ref_row(i, "Фабрика Джеруя запущена", 1, 3, (3, 2, 0, 3, 0), expl="ОБЪЯСНЕНИЕ СОСЕДА") for i in range(5)]


def test_critical_markers_force_negative_even_if_neighbors_positive():
    for t in ["Неизвестные подожгли здание рудника «Джеруй»", "Местные жители ограбили предприятие Джеруй",
              "На Джеруе орудуют мародеры", "На Джеруй ворвались неизвестные", "Работа месторождения Джеруй остановлена",
              "Захвачено месторождение Джеруй", "На Джеруе есть раненый, пожар на руднике"]:
        r = score(POS, [0.9] * 5, t)
        assert r["impact"] <= -4, (t, r["impact"])
        assert r["tone"] == "negative" and r["relevant"] == 1


def test_two_marker_groups_give_minus_five():
    assert score(POS, [0.9] * 5, "Джеруй: ограбили и подожгли рудник")["impact"] == -5


def test_reversal_gives_plus():
    neg = [ref_row(i, "Джеруй закрыли на карантин", 1, -4, (1, 1, 2, 0, 3)) for i in range(5)]
    for t in ["На месторождении Джеруй снят карантин", "На руднике Джеруй возобновлены работы", "Работа Джеруя восстановлена"]:
        r = score(neg, [0.9] * 5, t)
        assert r["impact"] > 0, t


def test_not_a_reversal_for_dismissal_or_video():
    assert not rules.analyze("С должности снят замминистра, курировавший Джеруй", "")["reversal"]


def test_negation_and_denial_cancel_critical():
    assert not rules.analyze("Работа на Джеруе не будет остановлена", "")["critical"]
    assert not rules.analyze("KAZ Minerals опровергла захват рудника", "месторождение захвачено, сообщили в соцсетях")["critical"]


def test_other_region_without_anchor_is_irrelevant():
    rows = [ref_row(i, "Перевал закрыт", 1, -3, (0, 0, 0, 3, 2)) for i in range(5)]
    r = score(rows, [0.9] * 5, "В Нарынской области закрыт перевал, подожгли здание")
    assert r["relevant"] == 0 and r["impact"] == 0
    assert score(rows, [0.9] * 5, "Перевал Тоо-Ашуу закрыт, в Нарыне снег")["relevant"] == 1


def test_other_company_and_charity_capped():
    rows = [ref_row(i, "Налоги", 1, -4, (4, 3, 0, 0, 0)) for i in range(5)]
    assert abs(score(rows, [0.9] * 5, "Кумтор заплатит налоги")["impact"]) <= 1
    assert abs(score(rows, [0.9] * 5, "Альянс Алтын передал гумпомощь больнице")["impact"]) <= 1


def test_only_close_neighbors_and_nearest_decide():
    rows = [ref_row(0, "a", 1, -4, (4, 0, 0, 0, 0)), ref_row(1, "b", 1, -4, (4, 0, 0, 0, 0))] + \
           [ref_row(i, "c", 1, 3, (4, 0, 0, 0, 0)) for i in range(2, 7)]
    r = score(rows, [0.90, 0.89, 0.80, 0.80, 0.80, 0.80, 0.80], "Сделка по золоту")   # дальние (<0.85) отброшены
    assert r["impact"] < 0 and r["details"]["close_neighbors"] == 2
    r2 = score(rows, [0.90, 0.89, 0.88, 0.88, 0.88, 0.88, 0.88], "Сделка по золоту")   # все близкие: ближайшие двое решают знак
    assert r2["impact"] < 0 and any("ближайшие" in x for x in r2["details"]["review_reasons"])


def test_explanation_built_from_news_not_copied_from_neighbor():
    r = score(POS, [0.9] * 5, "Неизвестные подожгли здание рудника «Джеруй»")
    e = r["explanation"]
    assert "ОБЪЯСНЕНИЕ СОСЕДА" not in e
    assert "Что случилось" in e and "Статус" in e and "Категория" in e and "Похожие события" in e


def test_status_dictionary_covers_common_verbs_and_first_word_wins():
    assert modifiers.status_factor("Золото выросло в цене. Банк предлагает инвестировать", "")[1] == "done"
    assert modifiers.status_factor("Правительство планирует запуск фабрики", "")[1] == "planned"
    assert modifiers.status_factor("Жители подожгли фабрику", "")[1] == "done"
