"""Дашборды (BI): срезы, плитки KPI, ряды графиков, таблица и CSV. Только читает и агрегирует то, что уже есть в базе:
оценки (уровень 1), индекс (уровень 2), сбор, журнал и роли не меняются. Все расчёты — здесь, фронтенд только рисует.

Два набора данных:
  live    — новости из базы текущего режима, оценённые моделью (в демо-режиме это демо-новости);
  archive — эталонные новости (reference.csv, test.csv) с РАЗМЕТКОЙ КОМАНДЫ. Лежат в отдельной базе data/archive.db той же схемы,
            индекс по дням считается ТОЙ ЖЕ функцией index.compute по архивным новостям (исторических показателей нет, P = 0)."""
import csv
import hashlib
import json
import sqlite3
import threading
import time
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from . import config, db, departments as deps, index, indicators, modifiers, roles, rules
from .llm_core import main_category, tone_of

CATS = ["econ", "polit", "social", "tech", "nature"]
CAT_LABELS = {"econ": "Экономический", "polit": "Политический", "social": "Социальный", "tech": "Технологический", "nature": "Природный"}
TONES = ["positive", "neutral", "negative"]
LANGS = {"ru": "русский", "ky": "кыргызский", "en": "английский"}
DATASETS = {"live": "Оценки модели", "archive": "Разметка команды, исторические данные"}
ARCHIVE_VERSION = "2"   # 2: в схему добавлены представления v_assessment / v_news
csv.field_size_limit(10**9)


# ----------------------------------------------------------------------------- архив: база и история индекса
def archive_path():
    return config.ROOT / config.load()["paths"]["archive_db"]


def _src_signature() -> str:
    h = hashlib.sha1(ARCHIVE_VERSION.encode())
    for key in ("reference", "test"):
        p = config.path(key)
        h.update(f"{p.name}:{p.stat().st_size}:{int(p.stat().st_mtime)}".encode())
    h.update(json.dumps(config.load()["index"], sort_keys=True, default=str).encode())    # веса и затухание индекса — часть расчёта
    return h.hexdigest()[:16]


def _connect(path) -> sqlite3.Connection:
    con = sqlite3.connect(path, timeout=60)
    con.row_factory = sqlite3.Row
    return con


def rebuild_archive(path=None, progress=None) -> dict:
    """Строит архивную базу из reference.csv и test.csv и считает индекс по дням функцией index.compute (та же, что в живом режиме).
    Команда: python -m app.cli rebuild-index-history."""
    path = path or archive_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    con = _connect(path)
    con.executescript(db.SCHEMA)
    con.execute("CREATE TABLE IF NOT EXISTS index_coverage(ts TEXT PRIMARY KEY, coverage REAL)")   # доля весов показателей, доступных на дату
    n = 0
    for fkey in ("reference", "test"):
        for r in csv.DictReader(open(config.path(fkey), encoding="utf-8")):
            if not r.get("date"):
                continue
            title, text = r["title"], r.get("text", "")
            cats = {c: int(r.get("cat_" + c) or 0) for c in CATS}
            impact, relevant = int(r["impact"] or 0), int(r["relevant"] or 0)
            ids = deps.names_to_ids(r.get("departments", ""))
            try:
                detail_src = {d["id"]: d["reason"] for d in json.loads(r.get("departments_detail") or "[]")}
            except ValueError:
                detail_src = {}
            detail = deps.finalize([{"id": i, "reason": detail_src.get(i, ""), "source": "team"} for i in ids]) if relevant else []
            info = rules.analyze(title, text)       # флаг критического события — те же маркеры, что и в живой оценке
            details = {"is_gold_price_news": modifiers.is_gold_price_news(title, text),
                       "rules": {"critical": info["critical"], "gate": info["gate"], "applied": None}, "review_reasons": []}
            nid = con.execute("INSERT INTO news(source,url,title,text,lang,published_at,collected_at,is_demo,score_status,src_count) VALUES(?,?,?,?,?,?,?,0,'scored',1)",
                              (r["source"], r["url"], title, text, r.get("lang") or "ru", r["date"][:10], r["date"][:10])).lastrowid
            con.execute("INSERT INTO scores(news_id,relevant,impact,tone,cat_econ,cat_polit,cat_social,cat_tech,cat_nature,main_category,departments,explanation,"
                        "confidence,needs_review,method,scored_at,details,departments_detail) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (nid, relevant, impact, tone_of(impact), *[cats[c] for c in CATS], main_category(cats) if relevant else "", deps.legacy(detail),
                         r.get("explanation", ""), r.get("confidence") or "team", 0, "team", r["date"][:10], json.dumps(details, ensure_ascii=False),
                         json.dumps(detail, ensure_ascii=False)))
            n += 1
    con.commit()
    lo, hi = con.execute("SELECT MIN(published_at), MAX(published_at) FROM news").fetchone()
    d, end, days = datetime.fromisoformat(lo[:10]), datetime.fromisoformat(hi[:10]), 0
    while d <= end:
        ts = d.date().isoformat()
        res = index.compute(con, ts)
        index.save(con, res)
        _, items = indicators.part(con, ts)
        tot = sum(i["weight"] for i in items) or 1e-9
        con.execute("INSERT OR REPLACE INTO index_coverage(ts,coverage) VALUES(?,?)", (ts, sum(i["weight"] for i in items if i["value"] is not None) / tot))
        d += timedelta(days=1)
        days += 1
        if progress and days % 200 == 0:
            progress(days)
    con.execute("DELETE FROM contributions")        # вклады событий в архиве не нужны (экономит место)
    db.set_meta(con, "archive_signature", _src_signature())
    con.commit()
    con.close()
    _cache.clear()
    _rows_cache.clear()
    return {"news": n, "days": days, "from": lo[:10], "to": hi[:10], "path": str(path)}


_build_lock = threading.Lock()


def ensure_archive() -> None:
    """Архивная база строится один раз (несколько секунд); пересобирается, если изменились reference.csv/test.csv или параметры индекса."""
    with _build_lock:
        p = archive_path()
        if p.exists():
            con = _connect(p)
            try:
                if db.get_meta(con, "archive_signature") == _src_signature():
                    return
            except sqlite3.Error:
                pass
            finally:
                con.close()
        rebuild_archive(p)


# ----------------------------------------------------------------------------- загрузка наборов
_rows_cache: dict = {}
_cache: dict = {}


def clear_cache() -> None:
    _cache.clear()
    _rows_cache.clear()


def _item(r: sqlite3.Row) -> dict:
    d = dict(r)
    det = json.loads(d["details"]) if d.get("details") else {}
    detail = deps.parse_detail(d.get("departments_detail"), d.get("departments") or "")
    cats = {c: d["cat_" + c] or 0 for c in CATS}
    item = {"id": d["id"], "title": d["title"], "source": d["source"] or "", "url": d["url"] or "", "date": d["published_at"][:10], "published_at": d["published_at"],
            "lang": d["lang"] or "ru", "relevant": d["relevant"], "impact": d["impact"], "tone": d["tone"], "cats": cats,
            "cat_econ": cats["econ"], "cat_polit": cats["polit"], "cat_social": cats["social"], "cat_tech": cats["tech"], "cat_nature": cats["nature"],
            "main_category": d["main_category"] or "", "departments_detail": detail, "dept_ids": [x["id"] for x in detail], "details": det,
            "explanation": d["explanation"] or "", "confidence": d["confidence"] or "", "needs_review": d["needs_review"], "method": d["method"] or "",
            "src_count": d.get("src_count") or 1, "is_demo": d.get("is_demo") or 0,
            "critical_override": d.get("critical_override"), "assessment_source": d.get("assessment_source") or "model",
            "edited_by": d.get("edited_by"), "edited_at": d.get("edited_at"), "edited_fields": json.loads(d["edited_fields"]) if d.get("edited_fields") else [],
            "model_changed": bool(d.get("model_changed")),
            "model": {"relevant": d.get("model_relevant"), "tone": d.get("model_tone"), "impact": d.get("model_impact"),
                      "cats": {c: d.get("model_cat_" + c) for c in CATS}, "departments": d.get("model_departments") or "",
                      "explanation": d.get("model_explanation") or ""}}
    item["critical"] = bool(d["relevant"]) and roles.is_critical(item)
    return item


def _load(con) -> list[dict]:
    q = ("SELECT n.id, n.title, n.source, n.url, n.published_at, n.lang, n.is_demo, n.src_count, s.* FROM v_news n JOIN v_assessment s ON s.news_id=n.id "
         "WHERE n.dup_of IS NULL")
    return [_item(r) for r in con.execute(q)]


def rows_of(dataset: str) -> list[dict]:
    """Строки набора (события без дублей с оценкой). Живой набор — база текущего режима (кэш 60 с), архив — data/archive.db (до пересборки)."""
    ttl = config.load()["dashboard"]["cache_seconds"]
    hit = _rows_cache.get(dataset)
    if hit and (dataset == "archive" or time.time() - hit[0] < ttl):
        return hit[1]
    if dataset == "archive":
        ensure_archive()
        con = _connect(archive_path())
        try:
            rows = _load(con)
        finally:
            con.close()
    else:
        with db.session() as con:
            rows = _load(con)
    _rows_cache[dataset] = (time.time(), rows)
    return rows


def index_rows(dataset: str) -> list[dict]:
    """История индекса по дням: live — таблица index_history текущей базы (существующий расчёт), archive — index_history архивной базы
    (посчитана index.compute по архивным новостям). coverage < 1 — показатели доступны не полностью (серая полоса на графике)."""
    if dataset == "archive":
        ensure_archive()
        con = _connect(archive_path())
        try:
            return _index_from(con, with_coverage=True)
        finally:
            con.close()
    with db.session() as con:
        return _index_from(con, with_coverage=False)


def _index_from(con, with_coverage: bool) -> list[dict]:
    cov = {r["ts"]: r["coverage"] for r in con.execute("SELECT ts,coverage FROM index_coverage")} if with_coverage else {}
    out = []
    for r in con.execute("SELECT ts,value,news_part,ind_part FROM index_history ORDER BY ts"):
        out.append({"date": r["ts"][:10], "value": r["value"], "n_part": r["news_part"], "p_part": r["ind_part"], "coverage": cov.get(r["ts"], 1.0)})
    return out


# ----------------------------------------------------------------------------- срезы
@dataclass
class Filters:
    dataset: str = "live"
    dfrom: str = ""
    dto: str = ""
    cat: list = field(default_factory=list)
    dept: list = field(default_factory=list)
    tone: list = field(default_factory=list)
    source: list = field(default_factory=list)
    lang: list = field(default_factory=list)
    critical: bool = False
    impact: list = field(default_factory=list)
    irrelevant: bool = False
    asrc: str = ""             # источник оценки: model — только модель, manual — исправленные вручную (в том числе частично)
    heat: str = "neg"          # значение тепловой карты: neg — сумма негативного влияния, count — число новостей

    def key(self) -> str:
        return json.dumps(self.__dict__, sort_keys=True, ensure_ascii=False)


def _list(v) -> list[str]:
    if v is None:
        return []
    if isinstance(v, (list, tuple)):
        v = ",".join(map(str, v))
    return [x.strip() for x in str(v).split(",") if x.strip()]


def _date(s) -> str:
    try:
        return date.fromisoformat(str(s)[:10]).isoformat()
    except ValueError:
        return ""


def parse_filters(params, sources_known=None) -> Filters:
    """Срезы из параметров запроса (одинаковы для /api/dashboard, /items и /items.csv). Неизвестные значения игнорируются."""
    g = (lambda k: params.get(k)) if hasattr(params, "get") else (lambda k: None)
    f = Filters()
    f.dataset = g("dataset") if g("dataset") in DATASETS else "live"
    f.dfrom, f.dto = _date(g("from") or ""), _date(g("to") or "")
    f.cat = [c for c in _list(g("cat")) if c in CATS]
    f.dept = [d for d in (deps.normalize(x) for x in _list(g("dept"))) if d]
    f.tone = [t for t in _list(g("tone")) if t in TONES]
    f.lang = [l for l in _list(g("lang")) if l in LANGS]
    f.source = _list(g("source"))
    if sources_known is not None:
        f.source = [s for s in f.source if s in sources_known]
    f.critical = str(g("critical") or "") in ("1", "true", "on")
    f.impact = [int(x) for x in _list(g("impact")) if x.lstrip("-").isdigit() and -5 <= int(x) <= 5]
    f.irrelevant = str(g("irrelevant") or "") in ("1", "true", "on")
    f.heat = "count" if g("heat") == "count" else "neg"
    f.asrc = g("asrc") if g("asrc") in ("model", "manual") else ""
    return f


def match(it: dict, f: Filters) -> bool:
    if not it["relevant"] and not f.irrelevant:
        return False
    if f.cat and not any(it["cats"][c] >= 2 for c in f.cat):               # новость попадает в категорию, если её балл ≥ 2
        return False
    if f.dept and not set(f.dept) & set(it["dept_ids"]):
        return False
    if f.tone and it["tone"] not in f.tone:
        return False
    if f.source and it["source"] not in f.source:
        return False
    if f.lang and it["lang"] not in f.lang:
        return False
    if f.critical and not it["critical"]:
        return False
    if f.impact and it["impact"] not in f.impact:
        return False
    if f.asrc and (it["assessment_source"] == "model") != (f.asrc == "model"):
        return False
    return True


def in_period(it: dict, lo: str, hi: str) -> bool:
    return (not lo or it["date"] >= lo) and (not hi or it["date"] <= hi)


def select(rows: list[dict], f: Filters, lo: str, hi: str) -> list[dict]:
    return [it for it in rows if in_period(it, lo, hi) and match(it, f)]


# ----------------------------------------------------------------------------- время
def step_for(lo: str, hi: str) -> str:
    """Шаг графиков по времени: до 60 дней — дни, до года — недели, дальше — месяцы."""
    days = (date.fromisoformat(hi) - date.fromisoformat(lo)).days + 1
    return "day" if days <= 60 else "week" if days <= 366 else "month"


def bucket(d: str, step: str) -> tuple[str, str, str]:
    """(ключ, начало, конец) периода, в который попадает дата."""
    x = date.fromisoformat(d)
    if step == "day":
        return d, d, d
    if step == "week":
        s = x - timedelta(days=x.weekday())
        return s.isoformat(), s.isoformat(), (s + timedelta(days=6)).isoformat()
    s = x.replace(day=1)
    e = (s.replace(year=s.year + 1, month=1) if s.month == 12 else s.replace(month=s.month + 1)) - timedelta(days=1)
    return s.strftime("%Y-%m"), s.isoformat(), e.isoformat()


def buckets(lo: str, hi: str, step: str) -> list[dict]:
    out, seen, d, end = [], set(), date.fromisoformat(lo), date.fromisoformat(hi)
    while d <= end:
        k, s, e = bucket(d.isoformat(), step)
        if k not in seen:
            seen.add(k)
            out.append({"key": k, "start": max(s, lo), "end": min(e, hi), "label": _label(k, s, step)})
        d += timedelta(days=1)
    return out


def _label(key: str, start: str, step: str) -> str:
    if step == "month":
        y, m = key.split("-")
        return f"{['янв', 'фев', 'мар', 'апр', 'май', 'июн', 'июл', 'авг', 'сен', 'окт', 'ноя', 'дек'][int(m) - 1]} {y[2:]}"
    d = date.fromisoformat(start)
    return d.strftime("%d.%m")


# ----------------------------------------------------------------------------- плитки
def _kpi_values(items: list[dict]) -> dict:
    rel = [it for it in items if it["relevant"]]
    neg = [it for it in rel if it["impact"] < 0]
    load = defaultdict(float)
    for it in neg:
        for d in it["dept_ids"]:
            load[d] += abs(it["impact"])
    top = max(load.items(), key=lambda kv: (kv[1], kv[0])) if load else None
    return {"news": len(rel), "neg_share": (len(neg) / len(rel) * 100) if rel else None,
            "critical": sum(1 for it in rel if it["critical"]), "mean_impact": (sum(it["impact"] for it in rel) / len(rel)) if rel else None,
            "busiest": {"id": top[0], "name": deps.name(top[0]), "sum": top[1]} if top else None}


def _delta(cur, prev):
    return None if cur is None or prev is None else cur - prev


def kpis(rows, f, lo, hi, idx) -> dict:
    cur = _kpi_values(select(rows, f, lo, hi))
    n_days = (date.fromisoformat(hi) - date.fromisoformat(lo)).days + 1
    plo = (date.fromisoformat(lo) - timedelta(days=n_days)).isoformat()
    phi = (date.fromisoformat(lo) - timedelta(days=1)).isoformat()
    ds = rows_range(rows)
    has_prev = bool(ds[0]) and ds[0] <= (date.fromisoformat(plo) + timedelta(days=n_days // 2)).isoformat()   # сравниваем, если данные покрывают хотя бы половину прошлого периода
    prev = _kpi_values(select(rows, f, plo, phi)) if has_prev else None
    series = [p for p in idx if lo <= p["date"] <= hi]
    end = series[-1]["value"] if series else None
    start = series[0]["value"] if series else None
    return {
        "index": {"value": end, "delta": _delta(end, start), "zone": index.zone(end) if end is not None else None, "delta_note": "к началу периода"},
        "news": {"value": cur["news"], "delta": _delta(cur["news"], prev["news"]) if prev else None},
        "neg_share": {"value": cur["neg_share"], "delta": _delta(cur["neg_share"], prev["neg_share"]) if prev else None},
        "critical": {"value": cur["critical"], "delta": _delta(cur["critical"], prev["critical"]) if prev else None},
        "mean_impact": {"value": cur["mean_impact"], "delta": _delta(cur["mean_impact"], prev["mean_impact"]) if prev else None},
        "busiest": {"value": cur["busiest"], "delta": None},
        "previous_period": {"from": plo, "to": phi} if prev else None}


def rows_range(rows) -> tuple[str, str]:
    ds = [r["date"] for r in rows]
    return (min(ds), max(ds)) if ds else ("", "")


# ----------------------------------------------------------------------------- графики
def _index_chart(idx, lo, hi, step, sel_critical) -> dict:
    series = [p for p in idx if lo <= p["date"] <= hi]
    if step != "day":      # недели и месяцы: значение на конец периода
        last = {}
        for p in series:
            last[bucket(p["date"], step)[0]] = p
        series = list(last.values())
    z = config.load()["index"]["zones"]
    return {"points": series, "zones": {"good": z["good"], "warn": z["warn"], "bad": z["bad"]},
            "markers": [{"id": it["id"], "date": it["date"], "title": it["title"], "impact": it["impact"]} for it in sel_critical[:300]],
            "incomplete": [{"from": a, "to": b} for a, b in _incomplete_ranges(series)]}


def _incomplete_ranges(series):
    out, start, prev = [], None, None
    for p in series:
        if p["coverage"] < 0.999:
            start = start or p["date"]
        elif start:
            out.append((start, prev))
            start = None
        prev = p["date"]
    if start:
        out.append((start, prev))
    return out


def _heatmap(sel, lo, hi, step, mode) -> dict:
    bks = buckets(lo, hi, step)
    pos = {b["key"]: i for i, b in enumerate(bks)}
    acc = {d["id"]: {"id": d["id"], "name": d["name"], "cells": [{"value": 0, "count": 0} for _ in bks], "total": 0.0, "count": 0} for d in deps.all_departments()}
    for it in sel:
        if not it["relevant"]:
            continue
        i = pos[bucket(it["date"], step)[0]]
        for d in it["dept_ids"]:
            c = acc[d]["cells"][i]
            c["count"] += 1
            acc[d]["count"] += 1
            if it["impact"] < 0:
                c["value"] += abs(it["impact"])
                acc[d]["total"] += abs(it["impact"])
    for a in acc.values():
        for c in a["cells"]:
            if mode == "count":
                c["value"] = c["count"]
    rows = sorted(acc.values(), key=lambda a: (-(a["count"] if mode == "count" else a["total"]), a["name"]))
    return {"periods": bks, "rows": rows, "mode": mode, "max": max([c["value"] for a in rows for c in a["cells"]] or [0])}


def _risk_profile(sel) -> list[dict]:
    rel = [it for it in sel if it["relevant"]]
    return [{"id": c, "label": CAT_LABELS[c], "value": (sum(it["cats"][c] for it in rel) / len(rel)) if rel else 0.0} for c in CATS]


def _tone_time(sel, lo, hi, step) -> dict:
    bks = buckets(lo, hi, step)
    pos = {b["key"]: i for i, b in enumerate(bks)}
    out = {t: [0] * len(bks) for t in TONES}
    for it in sel:
        if it["relevant"]:
            out[it["tone"]][pos[bucket(it["date"], step)[0]]] += 1
    return {"periods": bks, **out}


def _impact_dist(sel) -> list[dict]:
    c = defaultdict(int)
    for it in sel:
        if it["relevant"]:
            c[it["impact"]] += 1
    return [{"value": v, "count": c[v]} for v in range(-5, 6)]


def _sources(sel, top) -> list[dict]:
    acc = defaultdict(lambda: [0, 0])
    for it in sel:
        if it["relevant"]:
            acc[it["source"]][0] += 1
            acc[it["source"]][1] += it["impact"]
    rows = [{"source": s, "count": n, "mean_impact": tot / n} for s, (n, tot) in acc.items() if s]
    return sorted(rows, key=lambda r: (-r["count"], r["source"]))[:top]


def _languages(sel) -> list[dict]:
    c = defaultdict(int)
    for it in sel:
        if it["relevant"]:
            c[it["lang"]] += 1
    return [{"id": k, "label": v, "count": c[k]} for k, v in LANGS.items()]


# ----------------------------------------------------------------------------- ответ /api/dashboard
def resolve_period(f: Filters, rows, today: str) -> tuple[str, str]:
    """Период по умолчанию: живой набор — последние 30 дней до «сегодня», архив — весь период."""
    dmin, dmax = rows_range(rows)
    if f.dataset == "archive":
        lo, hi = f.dfrom or dmin, f.dto or dmax
    else:
        hi = f.dto or today
        lo = f.dfrom or (date.fromisoformat(hi) - timedelta(days=29)).isoformat()
    if not lo or not hi:
        lo = hi = today
    if lo > hi:
        lo, hi = hi, lo
    return lo, hi


def payload(params, today: str) -> dict:
    """Всё для дашборда одним ответом: плитки, ряды графиков, значения срезов, шаг времени, подпись набора. Кэш на cache_seconds по набору срезов."""
    base = params.get("dataset") if hasattr(params, "get") else None
    known = {r["source"] for r in rows_of("archive" if base == "archive" else "live")}
    f = parse_filters(params, known)
    key = f.key() + "|" + today
    ttl = config.load()["dashboard"]["cache_seconds"]
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < ttl:
        return hit[1]
    rows = rows_of(f.dataset)
    idx = index_rows(f.dataset)
    lo, hi = resolve_period(f, rows, today)
    step = step_for(lo, hi)
    sel = select(rows, f, lo, hi)
    crit = [it for it in sel if it["critical"] and it["relevant"]]
    dmin, dmax = rows_range(rows)
    cfg = config.load()
    live_since = min((r["date"] for r in rows_of("live")), default=None) if f.dataset == "live" else None
    rel_n = sum(1 for it in sel if it["relevant"])
    hint = None
    if rel_n < 10:
        hint = ("Живой сбор работает с " + date.fromisoformat(live_since).strftime("%d.%m.%Y") + " — для длинных периодов переключитесь на архив") if (f.dataset == "live" and live_since) \
            else ("Новостей в выборке меньше 10: расширьте период или снимите срезы" if rel_n else "Нет данных по выбранным фильтрам")
    all_rel = [r for r in rows if r["relevant"]]
    srcs = defaultdict(int)
    for r in all_rel:
        if r["source"]:
            srcs[r["source"]] += 1
    out = {
        "dataset": f.dataset, "dataset_label": DATASETS[f.dataset] if not (f.dataset == "live" and cfg["mode"] == "demo") else DATASETS["live"] + " (демо-данные)",
        "dataset_title": ("Архив " + dmin[:4] + "–" + dmax[:4]) if f.dataset == "archive" and dmin else "Живой сбор",
        "datasets": [{"id": "live", "title": "Живой сбор", "label": DATASETS["live"]},
                     {"id": "archive", "title": "Архив " + ((lambda r: r[0][:4] + "–" + r[1][:4])(rows_range(rows_of("archive"))) if rows_of("archive") else "2018–2024"), "label": DATASETS["archive"]}],
        "filters": {"from": lo, "to": hi, "cat": f.cat, "dept": f.dept, "tone": f.tone, "source": f.source, "lang": f.lang, "critical": f.critical,
                    "impact": f.impact, "irrelevant": f.irrelevant, "heat": f.heat, "asrc": [f.asrc] if f.asrc else []},
        "range": {"min": dmin, "max": dmax if f.dataset == "archive" else max(dmax, today) if dmax else today},
        "step": step, "total": rel_n, "hint": hint, "live_since": live_since,
        "kpi": kpis(rows, f, lo, hi, idx),
        "index": _index_chart(idx, lo, hi, step, crit),
        "index_note": ("Индекс считается по всем новостям; срезы влияют на остальные графики"
                       + ("; в архиве нет исторических показателей, поэтому P = 0 и индекс = 0,6·N (серая полоса)" if f.dataset == "archive" else "")),
        "overlay": _overlay(lo, hi) if f.dataset == "live" else {},
        "heatmap": _heatmap(sel, lo, hi, step, f.heat),
        "risk_profile": _risk_profile(sel),
        "tone_time": _tone_time(sel, lo, hi, step),
        "impact_dist": _impact_dist(sel),
        "sources": _sources(sel, cfg["dashboard"]["top_sources"]),
        "languages": _languages(sel),
        "options": {"cat": [{"id": c, "label": CAT_LABELS[c]} for c in CATS],
                    "dept": [{"id": d["id"], "name": d["name"]} for d in deps.all_departments()],
                    "tone": [{"id": "positive", "label": "позитив"}, {"id": "neutral", "label": "нейтрально"}, {"id": "negative", "label": "негатив"}],
                    "source": [{"id": s, "count": n} for s, n in sorted(srcs.items(), key=lambda kv: (-kv[1], kv[0]))],
                    "lang": [{"id": k, "label": v} for k, v in LANGS.items()]},
    }
    _cache[key] = (time.time(), out)
    return out


def _overlay(lo: str, hi: str) -> dict:
    """Наложение на график индекса: цена золота и курс USD/KGS из уже собранных показателей (нет данных — пусто, переключатель неактивен)."""
    out = {}
    try:
        with db.session() as con:
            for name in ("gold", "usdkgs"):
                pts = [{"date": r["ts"][:10], "value": r["value"]} for r in con.execute(
                    "SELECT ts,value FROM indicators WHERE name=? AND ts>=? AND ts<=? ORDER BY ts", (name, lo, hi + "T99"))]
                if len(pts) >= 2:
                    out[name] = {"label": config.load()["indicators"]["labels"][name], "unit": config.load()["indicators"]["units"][name], "points": pts}
    except sqlite3.Error:
        pass
    return out


# ----------------------------------------------------------------------------- таблица и CSV
SORTS = {"date": lambda it: it["published_at"], "title": lambda it: it["title"].lower(), "source": lambda it: it["source"].lower(),
         "tone": lambda it: it["impact"], "impact": lambda it: it["impact"], "category": lambda it: it["cats"].get(it["main_category"], 0) if it["main_category"] else -1,
         "dept": lambda it: (it["departments_detail"][0]["name"].lower() if it["departments_detail"] else "")}


def _rowview(it: dict, dataset: str) -> dict:
    d = it["departments_detail"]
    mc = it["main_category"]
    return {"id": it["id"], "date": it["date"], "published_at": it["published_at"], "title": it["title"], "url": it["url"], "source": it["source"],
            "tone": it["tone"], "impact": it["impact"], "relevant": it["relevant"], "critical": it["critical"],
            "main_category": mc, "main_category_label": CAT_LABELS.get(mc, ""), "main_category_score": it["cats"].get(mc) if mc else None,
            "dept_main": d[0]["name"] if d else "", "dept_more": max(len(d) - 1, 0), "lang": it["lang"],
            "event_url": f"/event/{it['id']}" if dataset == "live" else "",
            "assessment_source": it["assessment_source"], "edited_by": it["edited_by"], "edited_at": it["edited_at"], "edited_fields": it["edited_fields"],
            "model_changed": it["model_changed"],
            "edit_url": f"/item/{it['id']}/edit" if dataset == "live" else ""}   # архивная разметка команды здесь не правится


def items_page(params, today: str, sort: str = "", page: int = 1, order: str = "", limit: int = 0) -> dict:
    """Строки таблицы по текущей выборке. По умолчанию — по |влиянию|, при равенстве свежее выше. limit — «топ-N» без страниц (Руководство)."""
    base = params.get("dataset") if hasattr(params, "get") else None
    f = parse_filters(params, {r["source"] for r in rows_of("archive" if base == "archive" else "live")})
    rows = rows_of(f.dataset)
    lo, hi = resolve_period(f, rows, today)
    sel = select(rows, f, lo, hi)
    key = SORTS.get(sort)
    if key:
        desc = order != "asc"
        sel.sort(key=lambda it: (key(it), it["published_at"]), reverse=desc)
    else:
        sel.sort(key=lambda it: (abs(it["impact"]), it["published_at"]), reverse=True)
    size = config.load()["dashboard"]["page_size"]
    total = len(sel)
    if limit:
        return {"items": [_rowview(it, f.dataset) for it in sel[:limit]], "total": total, "page": 1, "pages": 1, "page_size": limit, "sort": sort or "impact_abs"}
    page = max(int(page or 1), 1)
    return {"items": [_rowview(it, f.dataset) for it in sel[(page - 1) * size: page * size]], "total": total, "page": page,
            "pages": max(1, -(-total // size)), "page_size": size, "sort": sort or "impact_abs", "order": order or "desc"}


CSV_COLUMNS = ["published_at", "title", "url", "source", "lang", "relevant", "tone", "impact", "main_category", "cat_econ", "cat_polit", "cat_social", "cat_tech",
               "cat_nature", "departments", "departments_detail", "explanation", "confidence", "needs_review", "method", "critical", "news_id", "dataset",
               "assessment_source", "edited_fields", "edited_by", "edited_at",
               "model_relevant", "model_tone", "model_impact", "model_cat_econ", "model_cat_polit", "model_cat_social", "model_cat_tech", "model_cat_nature",
               "model_departments", "model_explanation"]


def items_csv(params, today: str) -> str:
    """Выгрузка по текущим срезам: все поля оценки, включая departments_detail (JSON). UTF-8 с BOM — Excel открывает кириллицу."""
    import io
    base = params.get("dataset") if hasattr(params, "get") else None
    f = parse_filters(params, {r["source"] for r in rows_of("archive" if base == "archive" else "live")})
    rows = rows_of(f.dataset)
    lo, hi = resolve_period(f, rows, today)
    sel = select(rows, f, lo, hi)
    sel.sort(key=lambda it: (abs(it["impact"]), it["published_at"]), reverse=True)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(CSV_COLUMNS)
    for it in sel:
        w.writerow([it["published_at"], it["title"], it["url"], it["source"], it["lang"], it["relevant"], it["tone"], it["impact"], it["main_category"],
                    *[it["cat_" + c] for c in CATS], ";".join(d["name"] for d in it["departments_detail"]), json.dumps(it["departments_detail"], ensure_ascii=False),
                    it["explanation"], it["confidence"], it["needs_review"], it["method"], int(it["critical"]), it["id"], f.dataset,
                    it["assessment_source"], ";".join(it["edited_fields"]), it["edited_by"] or "", it["edited_at"] or "",
                    it["model"]["relevant"], it["model"]["tone"], it["model"]["impact"], *[it["model"]["cats"][c] for c in CATS],
                    it["model"]["departments"], it["model"]["explanation"]])
    return "﻿" + buf.getvalue()
