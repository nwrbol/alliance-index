import json
import sqlite3

import pytest

from app import config, db, index


@pytest.fixture()
def con():
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    c.executescript(db.SCHEMA)
    yield c
    c.close()


def add(con, nid, day, impact, cat, title="Событие", gold=False):
    con.execute("INSERT INTO news(id,source,url,title,text,lang,published_at,src_count) VALUES(?,?,?,?,?,?,?,1)",
                (nid, "24.kg", f"u{nid}", title, "", "ru", day, ))
    con.execute("INSERT INTO scores(news_id,relevant,impact,main_category,details) VALUES(?,?,?,?,?)",
                (nid, 1, impact, cat, json.dumps({"is_gold_price_news": gold})))


def test_halving_after_half_life():
    for cat, c in config.load()["index"]["categories"].items():
        T = c["half_life_days"]
        assert index.event_weight(-4, cat, T) == pytest.approx(index.event_weight(-4, cat, 0) / 2)


def test_index_in_range_for_extreme_input(con):
    for i in range(200):
        add(con, i + 1, "2021-03-10", -5, "econ")
    res = index.compute(con, "2021-03-10")
    assert -5 <= res["value"] <= 5 and -5 <= res["news_part"] <= 5


def test_event_fades_over_time(con):
    add(con, 1, "2021-03-01", -5, "nature")  # полураспад 2 дня
    v0 = abs(index.compute(con, "2021-03-01")["value"])
    v10 = abs(index.compute(con, "2021-03-11")["value"])
    assert v10 < v0 * 0.1


def test_contributions_sum_to_index(con):
    add(con, 1, "2021-03-08", -4, "tech")
    add(con, 2, "2021-03-09", 3, "econ")
    add(con, 3, "2021-03-10", -2, "polit")
    for name, vals in {"gold": [1800, 1810, 1790, 1820, 1900], "diesel": [55, 55.5, 56, 56.2, 58]}.items():
        for i, v in enumerate(vals):
            from app import indicators
            indicators.upsert(con, name, f"2021-03-0{6 + i}", v, 1)
    res = index.compute(con, "2021-03-10")
    assert sum(c["value"] for c in res["contributions"]) == pytest.approx(res["value"], abs=1e-9)
    assert res["contributions"]


def test_gold_price_news_not_counted(con):
    add(con, 1, "2021-03-10", 4, "econ", gold=True)
    assert index.compute(con, "2021-03-10")["news_part"] == 0


def test_duplicates_and_irrelevant_ignored(con):
    add(con, 1, "2021-03-10", -4, "econ")
    con.execute("UPDATE news SET dup_of=99 WHERE id=1")
    assert index.compute(con, "2021-03-10")["news_part"] == 0


def test_zones():
    assert index.zone(1.5) == "good" and index.zone(0) == "neutral" and index.zone(-1.5) == "warn" and index.zone(-3) == "bad"
