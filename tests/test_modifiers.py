from app import modifiers
from app.preprocess import extract_numbers


def test_status_done_planned_cancelled():
    assert modifiers.status_factor("Налог на золото повышен: закон принят", "")[0] == 1.0
    f, key, _ = modifiers.status_factor("Обсуждают повышение налога на золото", "")
    assert key == "planned" and abs(f - 0.6) < 1e-9
    assert modifiers.status_factor("Информация о закрытии перевала опровергнута", "")[0] == 0.0


def test_scale_clamped_and_directional():
    big = modifiers.scale_factor(extract_numbers("Землетрясение 7 баллов, перевал закрыт на 10 дней, ущерб 50 %"))[0]
    small = modifiers.scale_factor(extract_numbers("Перевал закрыт на 2 часа"))[0]
    assert 1.0 < big <= 1.3
    assert 0.7 <= small < 1.0
    assert modifiers.scale_factor([])[0] == 1.0


def test_source_factor_and_bonus():
    assert modifiers.source_factor("mchs.gov.kg", "https://mchs.gov.kg/n/1")[0] == 1.0
    assert abs(modifiers.source_factor("24.kg", "https://24.kg/a")[0] - 0.9) < 1e-9
    assert abs(modifiers.source_factor("t.me/x", "https://t.me/x/1")[0] - 0.6) < 1e-9
    f = modifiers.source_factor("24.kg", "https://24.kg/a", extra_sources=10)[0]
    assert abs(f - 1.2) < 1e-9  # потолок ×1.2


def test_extract_numbers_kinds():
    kinds = {n["kind"] for n in extract_numbers("5 баллов, 12%, 3 дня, 6 часов, $300 млн")}
    assert {"points", "percent", "days", "hours", "money_mln_usd"} <= kinds
