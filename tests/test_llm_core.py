"""Ядро оценки (Qwen) с подменой сервера модели: схема ответа, проверка, согласованность, защита правилами, примеры из эталона, дубли, отсев шума."""
import csv
import json

import httpx
import pytest

from app import config, dedup, departments, llm_prompt, prefilter, rules
from app.llm_client import Client, ModelBadOutput, ModelUnavailable
from app.llm_core import load_reference, read_rows, validate_answer
from app.retrieval import Retriever
from llm_helpers import FakeClient, UNAVAILABLE, answer, corpus, make_scorer, ref_row

csv.field_size_limit(10**9)


# ---------------------------------------------------------------- валидный ответ
def test_valid_answer_gives_score(monkeypatch):
    sc = make_scorer(FakeClient(answer()), monkeypatch=monkeypatch)
    r = sc.score("Перевал Тоо-Ашуу закрыт из-за схода лавины", "Движение остановлено.", "24.kg", "https://24.kg/x", "2026-12-01")
    assert r["relevant"] == 1 and r["impact"] == -3 and r["tone"] == "negative" and r["method"] == "llm"
    assert r["cats"]["tech"] == 3 and r["main_category"] == "tech" and r["departments"].startswith(departments.name("logistics"))
    assert r["llm"]["model"] == config.load()["llm_core"]["model_name"] and r["llm"]["build"] and r["llm"]["latency_ms"] == 7
    assert json.loads(r["llm"]["raw"])["impact"] == -3 and r["llm"]["prompt_version"]
    assert r["examples"] and r["examples"][0]["ref_id"] == "r1"          # BM25 нашёл похожий пример из эталона
    assert not r["needs_review"] and r["confidence"] in ("medium", "high")


def test_prompt_contains_system_rules_examples_and_news(monkeypatch):
    cl = FakeClient(answer())
    make_scorer(cl, monkeypatch=monkeypatch).score("Перевал Тоо-Ашуу закрыт", "Лавина.", "24.kg", "", "2026-12-01")
    msgs = cl.calls[0]
    assert msgs[0]["role"] == "system" and "Альянс Алтын" in msgs[0]["content"] and "Приложение" not in msgs[0]["content"]
    for d in departments.all_departments():
        assert f"- {d['id']} — {d['name']}: {d['description']}" in msgs[0]["content"]       # все 18 подразделений из справочника
    assert "Пример 1" in msgs[1]["content"] and "Перевал Тоо-Ашуу закрыт из-за лавины" in msgs[1]["content"]
    assert "Оценка команды" in msgs[1]["content"] and "Заголовок: Перевал Тоо-Ашуу закрыт" in msgs[1]["content"]


def test_request_uses_json_schema_and_no_thinking():
    seen = {}

    def handler(req: httpx.Request):
        seen.update(json.loads(req.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(answer())}}], "usage": {}, "timings": {}})

    cl = Client(transport=httpx.MockTransport(handler))
    out = cl.chat([{"role": "user", "content": "x"}])
    assert json.loads(out["text"])["impact"] == -3
    assert "response_format" not in seen and "grammar" in seen            # основная схема идёт компактной грамматикой (JSON без отступов)
    g = seen["grammar"]
    for dep_id in departments.ids():
        assert f'"\\"{dep_id}\\""' in g                                   # enum id из справочника
    assert '"\\"id\\":"' in g and '"\\"reason\\":"' in g and "{0,3}" in g      # объекты {id, reason}, не больше 4 служб
    sch = llm_prompt.SCHEMA["properties"]["departments"]
    assert sch["items"]["properties"]["id"]["enum"] == departments.ids() and sch["maxItems"] == 4 and sch["items"]["required"] == ["id", "reason"]
    assert seen["chat_template_kwargs"] == {"enable_thinking": False} and seen["temperature"] == 0 and seen["seed"] == config.load()["llm_core"]["seed"]


# ---------------------------------------------------------------- невалидный ответ и недоступный сервер
def test_invalid_json_retries_then_raises(monkeypatch):
    cl = FakeClient("{не json")
    sc = make_scorer(cl, monkeypatch=monkeypatch)
    with pytest.raises(ModelBadOutput):
        sc.score("Перевал закрыт", "", "", "", "2026-12-01")
    assert len(cl.calls) == config.load()["llm_core"]["retries"] + 1
    assert cl.seeds == [0, 1, 2][: len(cl.calls)]                        # каждый повтор — другой seed, иначе ответ тот же


def test_retry_succeeds_on_second_attempt(monkeypatch):
    cl = FakeClient("{не json", answer())
    r = make_scorer(cl, monkeypatch=monkeypatch).score("Перевал закрыт", "", "", "", "2026-12-01")
    assert r["impact"] == -3 and len(cl.calls) == 2


def test_out_of_range_values_are_invalid(monkeypatch):
    for bad in (answer(impact=7), answer(relevant=2), answer(cats=(0, 0, 0, 9, 0)), answer(status="maybe")):
        with pytest.raises(ValueError):
            validate_answer(json.dumps(bad))


def test_server_down_raises_unavailable(monkeypatch):
    sc = make_scorer(FakeClient(UNAVAILABLE), monkeypatch=monkeypatch)
    with pytest.raises(ModelUnavailable):
        sc.score("Перевал закрыт", "", "", "", "2026-12-01")


def test_connection_refused_is_unavailable_with_real_client():
    cl = Client(base_url="http://127.0.0.1:9/v1")      # порт, на котором ничего нет
    with pytest.raises(ModelUnavailable):
        cl.chat([{"role": "user", "content": "x"}])
    assert cl.available() is False


# ---------------------------------------------------------------- согласованность
def test_irrelevant_with_nonzero_fields_is_zeroed(monkeypatch):
    bad = answer(relevant=0, impact=-4, cats=(3, 0, 0, 4, 0), departments=("mine",), explanation="Спорт.")
    r = make_scorer(FakeClient(bad), monkeypatch=monkeypatch).score("Футбольный матч", "", "", "", "2026-12-01")
    assert r["relevant"] == 0 and r["impact"] == 0 and r["tone"] == "neutral" and all(v == 0 for v in r["cats"].values())
    assert r["departments"] == "" and r["departments_detail"] == [] and r["main_category"] == ""


def test_impact_above_max_category_plus_one_needs_review(monkeypatch):
    r = make_scorer(FakeClient(answer(impact=-5, cats=(0, 0, 0, 2, 0))), monkeypatch=monkeypatch).score("Перевал закрыт", "", "", "", "2026-12-01")
    assert r["needs_review"] == 1 and r["confidence"] == "low" and r["impact"] == -5      # не урезаем молча


def test_nonzero_impact_with_all_zero_categories_needs_review(monkeypatch):
    r = make_scorer(FakeClient(answer(impact=-2, cats=(0, 0, 0, 0, 0))), monkeypatch=monkeypatch).score("Что-то про Талас", "", "", "", "2026-12-01")
    assert r["needs_review"] == 1


def test_discussed_with_big_impact_needs_review_not_cut(monkeypatch):
    r = make_scorer(FakeClient(answer(impact=-4, cats=(4, 3, 0, 0, 0), status="discussed")), monkeypatch=monkeypatch).score(
        "Власти обсуждают повышение налога на золото", "", "", "", "2026-12-01")
    assert r["impact"] == -4 and r["needs_review"] == 1


def test_tone_follows_impact_sign_and_main_category_tie(monkeypatch):
    r = make_scorer(FakeClient(answer(impact=3, cats=(3, 0, 0, 3, 0), status="occurred")), monkeypatch=monkeypatch).score("Цена золота", "", "", "", "2026-12-01")
    assert r["tone"] == "positive" and r["main_category"] == "econ"       # при равенстве — категория, затухающая медленнее (эк. 5 дн. против тех. 3 дн.)


# ---------------------------------------------------------------- защита правилами
def test_critical_marker_beats_positive_model_answer(monkeypatch):
    sc = make_scorer(FakeClient(answer(impact=2, cats=(2, 1, 0, 0, 0), status="occurred")), monkeypatch=monkeypatch)
    r = sc.score("Неизвестные подожгли здание рудника «Джеруй»", "", "24.kg", "", "2026-12-01")
    assert r["impact"] <= -4 and r["tone"] == "negative" and r["relevant"] == 1
    assert r["needs_review"] == 1 and r["details"]["rules"]["applied"] == "critical" and r["details"]["model_answer"]["impact"] == 2
    assert "Правило" in r["explanation"] and "поджог" in r["explanation"]


def test_critical_marker_overrides_model_saying_not_relevant_when_company_named(monkeypatch):
    sc = make_scorer(FakeClient(answer(relevant=0, impact=0, cats=(0, 0, 0, 0, 0), departments=())), monkeypatch=monkeypatch)
    r = sc.score("На Джеруе орудуют мародеры", "", "24.kg", "", "2026-12-01")
    assert r["relevant"] == 1 and r["impact"] <= -4 and r["needs_review"] == 1


def test_critical_marker_agreeing_model_is_not_overridden(monkeypatch):
    sc = make_scorer(FakeClient(answer(impact=-5, cats=(3, 0, 3, 3, 0), departments=("security",))), monkeypatch=monkeypatch)
    r = sc.score("Неизвестные подожгли здание рудника «Джеруй»", "", "24.kg", "", "2026-12-01")
    assert r["impact"] == -5 and r["details"]["rules"]["applied"] is None and r["departments"].startswith(departments.name("security"))


def test_other_company_fire_is_not_forced_critical(monkeypatch):
    sc = make_scorer(FakeClient(answer(relevant=0, impact=0, cats=(0, 0, 0, 0, 0), departments=())), monkeypatch=monkeypatch)
    r = sc.score("Неизвестные подожгли офис другой компании в Бишкеке", "", "24.kg", "", "2026-12-01")
    assert r["relevant"] == 0 and r["details"]["rules"]["applied"] is None


def test_reversal_marker_fixes_negative_answer(monkeypatch):
    sc = make_scorer(FakeClient(answer(impact=-3, cats=(0, 0, 0, 3, 2), status="occurred")), monkeypatch=monkeypatch)
    r = sc.score("На руднике Джеруй возобновлены работы", "", "24.kg", "", "2026-12-01")
    assert r["impact"] > 0 and r["tone"] == "positive" and r["needs_review"] == 1 and r["details"]["rules"]["applied"] == "reversal"


def test_guard_can_be_switched_off(monkeypatch):
    sc = make_scorer(FakeClient(answer(impact=2, cats=(2, 1, 0, 0, 0))), monkeypatch=monkeypatch)
    r = sc.score("Неизвестные подожгли здание рудника «Джеруй»", "", "24.kg", "", "2026-12-01",
                 guard={"critical": False, "reversal": False, "gate": False})
    assert r["impact"] == 2 and r["details"]["rules"]["applied"] is None


def test_rules_markers_negation_and_denial():
    assert not rules.analyze("Работа на Джеруе не будет остановлена", "")["critical"]
    assert not rules.analyze("KAZ Minerals опровергла захват рудника", "месторождение захвачено, сообщили в соцсетях")["critical"]
    assert not rules.analyze("С должности снят замминистра, курировавший Джеруй", "")["reversal"]


# ---------------------------------------------------------------- пример из эталона: только split = reference
def test_bm25_never_returns_test_rows():
    rows = corpus(ref_row(1, "Перевал Тоо-Ашуу закрыт из-за лавины", 1, -4), ref_row(2, "Перевал Тоо-Ашуу закрыт для фур", 1, -3, split="test"),
                  ref_row(3, "Цена золота выросла", 1, 3))
    r = Retriever(rows)
    got = r.search("Перевал Тоо-Ашуу закрыт", "", 5)
    assert got and got[0]["ref"]["id"] == "r1" and "r2" not in [g["ref"]["id"] for g in got]
    assert all(g["ref"]["split"] == "reference" for g in got)


def test_prompt_builder_rejects_non_reference_example():
    with pytest.raises(ValueError):
        llm_prompt.build_examples([{"ref": ref_row(9, "x", 1, 1, split="test"), "bm25": 1.0, "rank": 1}], [])


def test_real_reference_has_no_test_rows_in_examples_or_core():
    ref = load_reference()
    test = read_rows(config.path("test"))
    assert not ({r["id"] for r in ref.rows} & {r["id"] for r in test}) and not ({r["url"] for r in ref.rows} & {r["url"] for r in test})
    core = llm_prompt.load_core_examples(ref.rows)                     # бросит ValueError, если там есть id не из эталона
    assert 8 <= len(core) <= 10
    for t in test[:15]:                                                # по любым тестовым новостям BM25 отдаёт только эталон
        for f in ref.search(t["title"], t["text"], 7):
            assert f["ref"]["split"] == "reference" and f["ref"]["id"] not in {x["id"] for x in test}


def test_core_examples_fill_up_when_bm25_finds_too_few(monkeypatch):
    sc = make_scorer(FakeClient(answer(relevant=0, impact=0, cats=(0, 0, 0, 0, 0), departments=())), monkeypatch=monkeypatch)
    sc.core = [ref_row(50 + i, f"набор {i}", 0, 0) for i in range(6)]
    ex = sc.find_examples("Абсолютно незнакомая тема без общих слов", "")
    assert len(ex) == config.load()["llm_core"]["k_examples"] and all(e["source"] == "core" for e in ex)


# ---------------------------------------------------------------- кэш
def test_cache_prevents_second_call(monkeypatch):
    cl = FakeClient(answer())
    sc = make_scorer(cl, monkeypatch=monkeypatch)
    a = sc.score("Перевал закрыт", "Лавина", "24.kg", "", "2026-12-01")
    b = sc.score("Перевал закрыт", "Лавина", "24.kg", "", "2026-12-01")
    assert len(cl.calls) == 1 and a["impact"] == b["impact"] and b["llm"]["cached"] is True and a["llm"]["cached"] is False


# ---------------------------------------------------------------- отсев шума
def test_prefilter_skips_no_relevant_reference_news():
    rows = [r for f in ("reference", "test") for r in read_rows(config.path(f))]
    skipped = [r for r in rows if prefilter.check(r["title"], r["text"], r["url"])]
    assert skipped and not [r for r in skipped if r["relevant"] == 1]   # ни одна релевантная новость не отсеивается
    assert prefilter.check("Футбольный матч: сборная выиграла турнир", "", "https://24.kg/sport/1")
    assert prefilter.check("Что-то про Талас и сборную", "", "") is None           # ориентир региона защищает от отсева


def test_prefilter_never_skips_company_or_critical():
    assert prefilter.check("Джеруй: фильм о руднике", "", "https://x.kg/show/1") is None
    assert prefilter.check("На рудник ворвались, фестиваль остановлен", "", "") is None


# ---------------------------------------------------------------- дубли без нейросети
def test_dedup_finds_same_event_in_different_media_from_reference():
    ref = {r["id"]: r for r in read_rows(config.path("reference"), only_split="reference")}
    a, b = ref["n0339"], ref["n0341"]      # «Марипову показали, как производят золото на Джеруе» / «Марипов приехал на Джеруй — отлили слиток»
    assert a["source"] != b["source"]
    assert dedup.compare(a["title"], a["text"], b["title"], b["text"])["duplicate"]


def test_dedup_does_not_merge_different_events_or_daily_series():
    ref = {r["id"]: r for r in read_rows(config.path("reference"), only_split="reference")}
    launch, rally = ref["n0285"], ref["n0287"]                         # запуск фабрики и митинг в один день
    assert not dedup.compare(launch["title"], launch["text"], rally["title"], rally["text"])["duplicate"]
    rates = [r for r in ref.values() if r["title"].startswith("Курс доллара") and r["source"] == "economist.kg"][:2]
    if len(rates) == 2:
        assert not dedup.compare(rates[0]["title"], rates[0]["text"], rates[1]["title"], rates[1]["text"])["duplicate"]


def test_dedup_title_ratio_and_copy_with_changed_ending():
    assert dedup.title_ratio("Правительство объявило о запуске проекта в Таласе", "Правительство объявило о запуске проекта в Таласе.") >= 90
    body = "Правительство Кыргызстана объявило о запуске нового проекта в Таласской области, сообщили в пресс-службе кабинета министров. " * 3
    assert dedup.compare("Запуск проекта", body, "Совсем другой заголовок", body + " Подробности позже.")["duplicate"]
