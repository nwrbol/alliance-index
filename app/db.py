"""SQLite: схема и доступ. Один файл data/app.db."""
import sqlite3
from contextlib import contextmanager

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS news(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  source TEXT, url TEXT UNIQUE, title TEXT, text TEXT, lang TEXT,
  published_at TEXT, collected_at TEXT, dup_of INTEGER,
  src_count INTEGER DEFAULT 1,      -- сколько источников сообщили то же событие
  is_demo INTEGER DEFAULT 0,
  vec BLOB                          -- вектор LaBSE (float32) для поиска дублей-переводов
);
CREATE TABLE IF NOT EXISTS scores(
  news_id INTEGER PRIMARY KEY, relevant INTEGER, impact INTEGER, tone TEXT,
  cat_econ INTEGER, cat_polit INTEGER, cat_social INTEGER, cat_tech INTEGER, cat_nature INTEGER,
  main_category TEXT, departments TEXT, explanation TEXT,
  confidence TEXT, needs_review INTEGER, method TEXT, scored_at TEXT,
  details TEXT                       -- JSON: модификаторы, голоса, числа
);
CREATE TABLE IF NOT EXISTS neighbors(news_id INTEGER, ref_id TEXT, similarity REAL, rank INTEGER);
CREATE TABLE IF NOT EXISTS indicators(name TEXT, ts TEXT, value REAL, score REAL, is_demo INTEGER DEFAULT 0,
  PRIMARY KEY(name, ts));
CREATE TABLE IF NOT EXISTS index_history(ts TEXT PRIMARY KEY, value REAL, news_part REAL, ind_part REAL);
CREATE TABLE IF NOT EXISTS contributions(ts TEXT, kind TEXT, ref_id TEXT, label TEXT, value REAL);
CREATE TABLE IF NOT EXISTS llm_checks(news_id INTEGER PRIMARY KEY, result TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT);
CREATE INDEX IF NOT EXISTS ix_contrib_ts ON contributions(ts);
CREATE INDEX IF NOT EXISTS ix_news_pub ON news(published_at);
"""


def connect() -> sqlite3.Connection:
    p = config.path("db")
    p.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(p, timeout=30)
    con.row_factory = sqlite3.Row
    return con


@contextmanager
def session():
    con = connect()
    try:
        yield con
        con.commit()
    finally:
        con.close()


def init() -> None:
    with session() as con:
        con.executescript(SCHEMA)


def set_meta(con, key: str, value: str) -> None:
    con.execute("INSERT INTO meta(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))


def get_meta(con, key: str, default=None):
    row = con.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    return row["value"] if row else default
