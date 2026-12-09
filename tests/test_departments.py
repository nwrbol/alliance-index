"""Подразделения: справочник, схема, чистка ответа, повторный запрос, правила-связки, обоснования (ответ модели подменён заглушкой)."""
import json

import pytest

from app import config, departments as D
from app.llm_core import load_reference, read_rows, validate_answer
from llm_helpers import FakeClient, answer, dept, make_scorer


def score(title, reply, text="", client=None, **kw):
    cl = client or FakeClient(reply)
    return make_scorer(cl, monkeypatch=kw.pop("mp")).score(title, text, "24.kg", "", "2026-12-01", **kw), cl


# ---------------------------------------------------------------- справочник
def test_directory_has_18_departments_with_case_names():
    d = D.all_departments()
    assert len(d) == 18 and len({x["id"] for x in d}) == 18
    for x in d:
        assert x["name"] and x["description"] and x["keywords"]
    assert D.name("camp") == "Вахтовый посёлок и административно-хозяйственная часть" and D.name("it") == "Управление по ИТ и АСУ"
    assert D.normalize("Вахтовый посёлок и АХЧ") == "camp" and D.normalize("GR и PR") == "gr_pr" and D.normalize("логистика?") is None


def test_reference_and_test_use_only_directory_ids_and_relevant_have_one():
    for path in ("reference", "test"):
        for r in read_rows(config.path(path)):
            ids = [i for i in r["departments"].split(";") if i]
            assert set(ids) <= set(D.ids()), (r["id"], ids)
            assert (r["relevant"] == 0 and not ids) or (r["relevant"] == 1 and ids), r["id"]


def test_reference_reasons_cover_chosen_departments_when_present():
    for r in load_reference().rows:
        if r.get("departments_detail"):
            got = {d["id"] for d in json.loads(r["departments_detail"])}
            assert got == {i for i in r["departments"].split(";") if i}, r["id"]
            assert all(len(d["reason"]) >= D.REASON_MIN for d in json.loads(r["departments_detail"]))


# ---------------------------------------------------------------- чистка ответа
def test_unknown_id_removed_duplicates_removed_and_trimmed_to_4(monkeypatch):
    deps = [dept("logistics"), dept("нет_такого"), dept("logistics", "дубль"), dept("camp"), dept("hr"), dept("finance"), dept("gr_pr")]
    r, _ = score("Перевал закрыт", answer(departments=deps), mp=monkeypatch)
    ids = [d["id"] for d in r["departments_detail"]]
    assert ids == ["logistics", "camp", "hr", "finance"] and r["departments"].count(";") == 3
    assert all(d["name"] == D.name(d["id"]) for d in r["departments_detail"])


def test_every_chosen_department_has_non_empty_reason(monkeypatch):
    r, _ = score("Перевал Өтмөк закрыт из-за лавины", answer(departments=[("logistics", "перевал закрыт — грузы на рудник не дойдут"), "camp"]),
                 mp=monkeypatch)
    assert r["departments_detail"] and all(len(d["reason"]) >= D.REASON_MIN for d in r["departments_detail"])
    assert [d["rank"] for d in r["departments_detail"]] == list(range(1, len(r["departments_detail"]) + 1))
    with pytest.raises(ValueError):
        validate_answer(json.dumps(answer(departments=[{"id": "logistics", "reason": ""}])))


def test_irrelevant_news_has_no_departments_even_if_rules_match(monkeypatch):
    r, _ = score("Спортсмен выиграл турнир возле перевала", answer(relevant=0, impact=0, cats=(0, 0, 0, 0, 0), departments=[]), mp=monkeypatch)
    assert r["relevant"] == 0 and r["departments"] == "" and r["departments_detail"] == []


# ---------------------------------------------------------------- пустой список → повторный запрос → правила
def test_empty_list_triggers_one_retry_then_uses_second_answer(monkeypatch):
    cl = FakeClient(answer(departments=[]), answer(departments=[("logistics", "перевал закрыт — грузы не дойдут")]))
    r, cl = score("Перевал закрыт", None, mp=monkeypatch, client=cl)
    assert len(cl.calls) == 2 and "хотя бы одно подразделение" in cl.calls[1][-1]["content"]
    assert [d["id"] for d in r["departments_detail"]] == ["logistics"] and r["details"]["departments"]["retried"] is True
    assert r["needs_review"] == 0


def test_still_empty_after_retry_takes_rules_and_needs_review(monkeypatch):
    cl = FakeClient(answer(departments=[]), answer(departments=[]))
    r, cl = score("Перевал Өтмөк закрыт для проезда сотрудников", None, mp=monkeypatch, client=cl)
    assert len(cl.calls) == 2
    ids = [d["id"] for d in r["departments_detail"]]
    assert ids[:2] == ["logistics", "camp"] and all(d["source"] == "rule" for d in r["departments_detail"])
    assert r["needs_review"] == 1 and any("подразделений" in x for x in r["details"]["review_reasons"])


def test_no_model_no_departments_and_item_stays_queued(monkeypatch):
    """Сервер модели недоступен: оценки (и подразделений) нет — scorer бросает ModelUnavailable, очередь оставляет новость в queued."""
    from app.llm_client import ModelUnavailable
    from llm_helpers import UNAVAILABLE
    sc = make_scorer(FakeClient(UNAVAILABLE), monkeypatch=monkeypatch)
    with pytest.raises(ModelUnavailable):
        sc.score("Перевал закрыт", "", "", "", "2026-12-01")


# ---------------------------------------------------------------- правила-связки
def test_rule_adds_missing_department_at_the_end_and_keeps_model_choice(monkeypatch):
    r, _ = score("Перевал Өтмөк закрыт для проезда сотрудников", answer(departments=[("hr", "вахта не сможет сменить смену")]), mp=monkeypatch)
    d = r["departments_detail"]
    assert [x["id"] for x in d] == ["hr", "logistics", "camp"] and [x["source"] for x in d] == ["llm", "rule", "rule"]
    assert d[1]["reason"].startswith("правило:") and d[1]["rule"] == "pass_logistics"


def test_rule_does_not_duplicate_or_override_model_reason(monkeypatch):
    r, _ = score("Перевал закрыт", answer(departments=[("logistics", "свой пояснительный текст модели")]), mp=monkeypatch)
    d = [x for x in r["departments_detail"] if x["id"] == "logistics"]
    assert len(d) == 1 and d[0]["source"] == "llm" and d[0]["reason"] == "свой пояснительный текст модели"


def test_overflow_keeps_first_three_of_model_and_most_important_rule():
    model = [{"id": i, "reason": "причина из ответа модели"} for i in ("finance", "gr_pr", "hr", "capex")]
    hits = D.rule_hits("Перевал Өтмөк закрыт для проезда сотрудников", "")      # logistics (важнее), camp
    got = D.merge(model, hits)
    assert [x["id"] for x in got] == ["finance", "gr_pr", "hr", "logistics"] and got[-1]["source"] == "rule"


@pytest.mark.parametrize("title,text,expect", [
    ("Перевал Өтмөк закрыт из-за лавины", "", "logistics"),
    ("Веерные отключения электроэнергии в Таласской области", "", "energy"),
    ("Землетрясение магнитудой 5 в Таласской области", "", "geotech"),
    ("Землетрясение магнитудой 5 в Таласской области", "", "hse"),
    ("Неизвестные подожгли склад на Джеруе", "", "security"),
    ("Неизвестные подожгли склад на Джеруе", "", "management"),
    ("Повышен налог на добычу золота", "", "finance"),
    ("В Таласе вспыхнула эпидемия, объявлен карантин", "", "medical"),
    ("Хакеры атаковали корпоративные системы: кибератака на золотодобытчиков", "", "it"),
    ("Жители Таласа вышли на митинг у рудника", "", "gr_pr"),
])
def test_rules_cover_obvious_cases(title, text, expect):
    assert expect in [h["id"] for h in D.rule_hits(title, text)]


def test_rules_do_not_fire_on_unrelated_news_or_other_regions():
    assert D.rule_hits("В Бишкеке открылся новый торговый центр", "") == []
    assert "security" not in [h["id"] for h in D.rule_hits("Подожгли склад на рынке в Бишкеке", "")]     # нет компании: не «объект компании»


def test_keyword_fallback_is_available():
    assert "logistics" in D.keyword_hits("Закрыт перевал, задерживаются поставки", "")


# ---------------------------------------------------------------- как показывать
def test_legacy_field_is_names_joined_by_semicolon():
    detail = D.finalize([{"id": "logistics", "reason": "x" * 6}, {"id": "camp", "reason": "y" * 6}])
    assert D.legacy(detail) == f"{D.name('logistics')};{D.name('camp')}"
