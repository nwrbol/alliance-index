"""С реальной моделью (помечены slow): запускаются, только если llama-server отвечает. Проверяют итоговый результат: ответ Qwen + правила."""
import pytest

from app import departments as D, llm_server
from app.llm_core import Scorer

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def scorer():
    if not llm_server.is_healthy():
        pytest.skip("llama-server не отвечает (запустите python run.py или python scripts/setup_llm.py)")
    return Scorer()


def ids(r):
    return [d["id"] for d in r["departments_detail"]]


@pytest.mark.parametrize("title,expect", [
    ("Перевал Өтмөк закрыт из-за лавины", "logistics"),
    ("Веерные отключения электроэнергии в Таласской области", "energy"),
    ("Землетрясение магнитудой 5 в Таласской области", "geotech"),
    ("Неизвестные подожгли склад на Джеруе", "security"),
    ("Повышен налог на добычу золота", "finance"),
])
def test_model_names_expected_department_with_reason(scorer, title, expect):
    r = scorer.score(title, "", "24.kg", "", "2026-12-01")
    assert r["relevant"] == 1 and expect in ids(r) and 1 <= len(ids(r)) <= 4
    assert set(ids(r)) <= set(D.ids())
    assert all(len(d["reason"]) >= D.REASON_MIN for d in r["departments_detail"])


def test_unrelated_news_has_no_departments(scorer):
    r = scorer.score("В Бишкеке открылся новый торговый центр", "", "24.kg", "", "2026-12-01")
    assert r["relevant"] == 0 and r["departments_detail"] == [] and r["departments"] == ""
