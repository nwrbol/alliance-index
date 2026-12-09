"""SQLite: схема и доступ. Демо и живые данные — разные файлы (data/app_demo.db, data/app_live.db)."""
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

-- Журнал сбора
CREATE TABLE IF NOT EXISTS fetch_runs(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  started_at TEXT, finished_at TEXT, source_name TEXT, source_group TEXT, request_url TEXT,
  status TEXT,            -- ok | partial | error | robots_denied | no_access | disabled
  http_code INTEGER, items_found INTEGER DEFAULT 0, items_new INTEGER DEFAULT 0, items_duplicate INTEGER DEFAULT 0,
  items_relevant INTEGER DEFAULT 0, duration_ms INTEGER, error_message TEXT
);
CREATE TABLE IF NOT EXISTS fetch_items(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  run_id INTEGER, collected_at TEXT, published_at TEXT, source_name TEXT, source_group TEXT,
  url TEXT,               -- ссылка на первоисточник
  title TEXT,
  status TEXT,            -- scored | duplicate | already_seen | older_than_reference | not_relevant | extract_failed
  news_id INTEGER, dup_of INTEGER, relevant INTEGER, impact INTEGER, note TEXT
);
CREATE TABLE IF NOT EXISTS indicator_runs(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT, indicator TEXT, source_name TEXT, request_url TEXT,
  status TEXT,            -- ok | error | no_access | manual | stale | disabled
  value REAL, unit TEXT, value_date TEXT, error_message TEXT
);
CREATE INDEX IF NOT EXISTS ix_fi_url ON fetch_items(url);
CREATE INDEX IF NOT EXISTS ix_fi_time ON fetch_items(collected_at);
CREATE INDEX IF NOT EXISTS ix_fr_src ON fetch_runs(source_name, started_at);
CREATE INDEX IF NOT EXISTS ix_ir_time ON indicator_runs(ts);
"""


def connect() -> sqlite3.Connection:
    p = config.path("db")
    p.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(p, timeout=60)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")   # чтения журнала не мешают записи сборщиков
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
