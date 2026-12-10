"""FastAPI: HTML-страницы (Jinja2) и JSON-эндпоинты."""
import csv
import io
import json
import sqlite3
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from datetime import datetime, timedelta

from fastapi import Body, FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from . import assessment, config, dashboard, db, demo, departments as deps, digest, index, roles, indicators, journal, live, llm_server, scheduler, scoring_queue
from .llm_client import Client, ModelBadOutput, ModelUnavailable
from .llm_core import Scorer, flat

WEB = config.ROOT / "web"
templates = Jinja2Templates(directory=str(WEB / "templates"))
csv.field_size_limit(10**9)
CAT_LABELS = journal.CAT_LABELS


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init()
    app.state.scorer = Scorer()
    if config.load()["mode"] == "demo":
        demo.load(app.state.scorer)
    else:
        try:  # живой режим: на пустой базе страница не должна быть пустой
            live.refresh_index()
        except Exception:
            pass
    threading.Thread(target=dashboard.ensure_archive, daemon=True, name="archive-build").start()   # архив для дашбордов: строится один раз
    scheduler.start(app.state.scorer)
    scoring_queue.start(app.state.scorer)   # фоновая очередь: новости ждут модель и оцениваются по одной
    yield
    scoring_queue.stop()


app = FastAPI(title="Индекс влияния — Альянс Алтын", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=str(WEB / "static")), name="static")


def as_of() -> str:
    """«Сегодня» системы: в демо — последняя дата демо-окна, в живом режиме — текущая дата."""
    if config.load()["mode"] == "demo":
        return config.load()["demo"]["end"]
    return datetime.now().date().isoformat()


_sv = {"t": 0.0, "v": 0}


def static_version() -> int:
    """Версия статики = время изменения самого свежего js/css: браузер не держит старый скрипт после обновления сайта."""
    import time
    if time.time() - _sv["t"] > 5:
        _sv.update(t=time.time(), v=int(max((p.stat().st_mtime for ext in ("js", "css") for p in (WEB / "static").glob(f"**/*.{ext}")), default=0)))
    return _sv["v"]


def page(request: Request, name: str, role_aware: bool = True, **ctx):
    """HTML-страница. role_aware=False (журнал) — страница от роли не зависит и переключателя ролей на ней нет."""
    cfg = config.load()
    role = roles.get_role(request) if role_aware else None
    base = {"static_v": static_version(), "mode": cfg["mode"], "as_of": as_of(), "zones": cfg["index"]["zones"], "cat_labels": CAT_LABELS,
            "marker": cfg["index"]["event_marker_abs_impact"], "marker_mid": cfg["index"]["review_marker_abs_impact"],
            "role": role, "role_switch": role_aware, "roles": roles.public_roles() if role_aware else [],
            "role_name": roles.load_roles()["roles"][role]["name"] if role else "", "role_texts": roles.load_roles()["texts"],
            "index_weights": {"news": cfg["index"]["news_weight"], "indicators": cfg["index"]["indicators_weight"]},
            "edit_roles": assessment.edit_roles(), "can_edit": role in assessment.edit_roles(),
            "dashboard_roles": roles.load_roles()["dashboard_roles"], "dashboard_allowed": role in roles.load_roles()["dashboard_roles"],
            "default_role": roles.default_role(),
            "worker_labels": roles.load_roles()["worker_status"]["labels"], "worker_hours": roles.load_roles()["worker_window_hours"],
            "worker_topics": [{"id": t["id"], "name": t["name"]} for t in roles.load_roles()["worker_topics"]]}
    resp = templates.TemplateResponse(request, name, {**base, **ctx})
    explicit = roles.role_from_query(request) if role_aware else None
    if explicit and request.cookies.get("role") != explicit:   # выбор роли запоминаем на год; адрес важнее cookie
        resp.set_cookie("role", explicit, max_age=365 * 24 * 3600, samesite="lax", path="/")
    return resp


# ---------------- страницы
@app.get("/", response_class=HTMLResponse)
def p_index(request: Request):
    return page(request, "index.html", active="index")


@app.get("/feed", response_class=HTMLResponse)
def p_feed(request: Request):
    return page(request, "feed.html", active="feed", depts=[{"id": d["id"], "name": d["name"]} for d in deps.all_departments()])


@app.get("/event/{event_id}", response_class=HTMLResponse)
def p_event(request: Request, event_id: int):
    return page(request, "event.html", active="feed", event_id=event_id)


@app.get("/item/{item_id}/edit", response_class=HTMLResponse)
def p_edit(request: Request, item_id: int):
    """Экран правки оценки (ссылка открывается напрямую). Роли без права правки видят пояснение вместо формы."""
    return page(request, "edit.html", active="feed", item_id=item_id)


@app.get("/check", response_class=HTMLResponse)
def p_check(request: Request):
    return page(request, "check.html", active="check", batch_limit=config.load()["llm_core"]["queue"]["batch_limit"])


def _gated(request: Request, name: str, active: str, **ctx):
    """Раздел для ролей из dashboard_roles; остальным — плашка с кнопками переключения (не защита, логинов нет)."""
    if roles.get_role(request) not in roles.load_roles()["dashboard_roles"]:
        return page(request, "dashboard_denied.html", active=active)
    return page(request, name, active=active, **ctx)


@app.get("/quality", response_class=HTMLResponse)
def p_quality(request: Request):
    return _gated(request, "quality.html", "quality")


@app.get("/dashboard", response_class=HTMLResponse)
def p_dashboard(request: Request):
    return _gated(request, "dashboard.html", "dashboard")


@app.get("/journal", response_class=HTMLResponse)
def p_journal(request: Request):
    news = [s for s in live.sources() if live.is_news(s)]   # во вкладке «Материалы» только новостные источники (не показатели)
    return page(request, "journal.html", role_aware=False, active="journal", groups=sorted({s["group"] for s in news}),
                statuses=ITEM_STATUSES, sources=[s["name"] for s in news], cat_options=CAT_LABELS, tones=journal.TONE_LABELS)


ITEM_STATUSES = journal.STATUS_LABELS


# ---------------- API
@app.get("/api/status")
def api_status():
    """Режим, время последнего сбора, сколько источников работает, признак «нет связи» — для верхней строки сайта."""
    with db.session() as con:
        out = live.status_summary(con)
        out.update(queue_info(con))
    out["model_download"] = llm_server.download_status()   # None, если модель не скачивается (всё на месте)
    return out


_avail = {"t": 0.0, "v": False}
_probe = Client()


def model_available() -> bool:
    """Отвечает ли сервер модели (проверка не чаще раза в 5 секунд)."""
    import time
    if time.time() - _avail["t"] > 5:
        _avail.update(t=time.time(), v=_probe.available())
    return _avail["v"]


def queue_info(con) -> dict:
    c = config.load()["llm_core"]
    st = scoring_queue.stats(con)
    return {"model_available": model_available(), "model_name": c["model_name"], "llama_cpp_build": c["llama_cpp_build"], **st}


@app.get("/api/journal/sources")
def api_journal_sources():
    with db.session() as con:
        return {"items": journal.sources_state(con), "mode": config.load()["mode"]}


def _jflt(source, group, status, from_, to, relevant, category, tone, review, q, edited=0):
    return dict(source=source, group=group, status=status, dfrom=from_, dto=to, relevant=relevant, category=category, tone=tone,
                review=review, q=q, edited=edited)


@app.get("/api/journal/items")
def api_journal_items(source: str = "", group: str = "", status: str = "", from_: str = Query("", alias="from"), to: str = "",
                      relevant: int = 0, category: str = "", tone: str = "", review: int = 0, q: str = "", edited: int = 0,
                      sort: str = "date", order: str = "desc", page: int = 1):
    """Таблица «Материалы»: по строке на каждую спарсенную новость, с оценкой. Пагинация по 50."""
    with db.session() as con:
        return journal.items(con, page=page, sort=sort, order=order, **_jflt(source, group, status, from_, to, relevant, category, tone, review, q, edited))


@app.get("/api/journal/items.csv")
def api_journal_items_csv(source: str = "", group: str = "", status: str = "", from_: str = Query("", alias="from"), to: str = "",
                          relevant: int = 0, category: str = "", tone: str = "", review: int = 0, q: str = "", edited: int = 0,
                          sort: str = "date", order: str = "desc"):
    with db.session() as con:
        body = journal.items_csv(con, sort=sort, order=order, **_jflt(source, group, status, from_, to, relevant, category, tone, review, q, edited))
    return Response(body, media_type="text/csv; charset=utf-8", headers={"Content-Disposition": 'attachment; filename="journal_items.csv"'})


@app.get("/api/journal/items/{item_id}")
def api_journal_item(item_id: int):
    """Подробности строки для раскрытия (оценка, как получена, сбор). Грузится только при раскрытии."""
    scorer = getattr(app.state, "scorer", None)
    refs = {x["id"]: x for x in scorer.ref.rows} if scorer else {}
    with db.session() as con:
        d = journal.item_detail(con, item_id, refs)
    if not d:
        raise HTTPException(404, "Запись журнала не найдена")
    return d


@app.get("/api/journal/indicators")
def api_journal_indicators(from_: str = Query("", alias="from"), to: str = ""):
    with db.session() as con:
        return {"items": journal.indicator_history(con, from_, to)}


@app.get("/api/index")
def api_index(days: int = 30):
    today = as_of()
    d0 = (datetime.fromisoformat(today) - timedelta(days=days)).date().isoformat()
    with db.session() as con:
        hist = [dict(r) for r in con.execute("SELECT * FROM index_history WHERE ts>=? AND ts<=? ORDER BY ts", (d0, today + "T99"))]
        cur = hist[-1] if hist else {"ts": today, "value": 0.0, "news_part": 0.0, "ind_part": 0.0}
        prev = hist[-2]["value"] if len(hist) > 1 else cur["value"]
        mk = config.load()["index"]["event_marker_abs_impact"]
        markers = [dict(r) for r in con.execute(
            "SELECT n.id, n.title, substr(n.published_at,1,10) AS day, s.impact FROM v_news n JOIN v_assessment s ON s.news_id=n.id "
            "WHERE s.relevant=1 AND ABS(s.impact)>=? AND n.dup_of IS NULL AND n.published_at>=? AND n.published_at<=?",
            (mk, d0, today + "T99"))]
        why = _why(con, cur["ts"])
    return {"history": hist, "current": cur["value"], "news_part": cur["news_part"], "ind_part": cur["ind_part"],
            "delta_day": cur["value"] - prev, "zone": index.zone(cur["value"]), "as_of": today, "markers": markers,
            "why": why, "mode": config.load()["mode"],
            "news_weight": config.load()["index"]["news_weight"], "indicators_weight": config.load()["index"]["indicators_weight"]}


def _why(con, ts: str, n: int = 3) -> list[dict]:
    rows = con.execute("SELECT kind,ref_id,label,value FROM contributions WHERE ts=? ORDER BY ABS(value) DESC LIMIT ?", (ts, n)).fetchall()
    return [dict(r) for r in rows]


@app.get("/api/index/categories")
def api_index_categories(date: str | None = None):
    """Разбор индекса: вклад каждой из 5 категорий в новостную часть (сумма сохранённых вкладов событий по их главной категории) и вклад показателей."""
    with db.session() as con:
        ts = date or (con.execute("SELECT MAX(ts) AS t FROM index_history WHERE ts<=?", (as_of() + "T99",)).fetchone()["t"])
        acc = {c: {"id": c, "label": CAT_LABELS[c], "value": 0.0, "events": 0} for c in CAT_LABELS}
        ind = 0.0
        for r in con.execute("SELECT kind,ref_id,value FROM contributions WHERE ts=?", (ts,)):
            if r["kind"] == "indicator":
                ind += r["value"]
                continue
            s_ = con.execute("SELECT main_category FROM v_assessment WHERE news_id=?", (int(r["ref_id"]),)).fetchone()
            c = (s_["main_category"] if s_ and s_["main_category"] else "econ")
            acc[c]["value"] += r["value"]
            acc[c]["events"] += 1
        h = con.execute("SELECT value,news_part,ind_part FROM index_history WHERE ts=?", (ts,)).fetchone()
    icfg = config.load()["index"]
    return {"ts": ts, "categories": list(acc.values()), "news_total": sum(a["value"] for a in acc.values()), "indicators_total": ind,
            "index": h["value"] if h else None, "news_part": h["news_part"] if h else None, "ind_part": h["ind_part"] if h else None,
            "news_weight": icfg["news_weight"], "indicators_weight": icfg["indicators_weight"], "window_days": icfg["window_days"]}


@app.get("/api/indicators/detail")
def api_indicators_detail(days: int = 30):
    """Показатели для аналитика: последнее значение, изменение, z-оценка (индикаторы.zscore_to_score), оценка и вклад в P, история для графика.
    Только то, что уже собирается; показателя нет в данных — его нет и в ответе."""
    today = as_of()
    d0 = (datetime.fromisoformat(today) - timedelta(days=days)).date().isoformat()
    with db.session() as con:
        part, items = indicators.part(con, today)
        out = []
        for i in items:
            if i["value"] is None:
                continue
            hist = [dict(r) for r in con.execute("SELECT ts,value FROM indicators WHERE name=? AND ts>=? AND ts<=? ORDER BY ts", (i["name"], d0, today + "T99"))]
            prev = [h["value"] for h in hist[:-1]]
            out.append({"name": i["name"], "label": i["label"], "unit": i["unit"], "value": i["value"], "delta": i["delta"], "ts": i["ts"], "stale": i["stale"],
                        "is_demo": i["is_demo"], "weight": i["weight"], "score": i["score"], "share": i["share"],
                        "z": indicators.zscore_to_score(i["value"], prev) if len(prev) >= 3 else None, "history": hist})
    return {"as_of": today, "items": out, "part": part, "indicators_weight": config.load()["index"]["indicators_weight"]}


@app.get("/api/contributions")
def api_contributions(date: str | None = None):
    with db.session() as con:
        ts = date or (con.execute("SELECT MAX(ts) AS t FROM index_history WHERE ts<=?", (as_of() + "T99",)).fetchone()["t"])
        rows = [dict(r) for r in con.execute("SELECT kind,ref_id,label,value FROM contributions WHERE ts=? ORDER BY value", (ts,))]
        h = con.execute("SELECT value FROM index_history WHERE ts=?", (ts,)).fetchone()
        events = {}
        for r in rows:
            if r["kind"] == "news":
                n = con.execute("SELECT n.published_at, s.impact FROM v_news n JOIN v_assessment s ON s.news_id=n.id WHERE n.id=?", (int(r["ref_id"]),)).fetchone()
                if n:
                    r["impact"], r["published_at"] = n["impact"], n["published_at"]
    return {"ts": ts, "items": rows, "sum": sum(r["value"] for r in rows), "index": h["value"] if h else None}


@app.get("/api/indicators")
def api_indicators():
    with db.session() as con:
        part, items = indicators.part(con, as_of())
        srcs = journal.indicator_sources(con)
    for i in items:
        i["source"] = srcs.get(i["name"])
    return {"as_of": as_of(), "items": items, "part": part}


def _event_dict(r) -> dict:
    d = dict(r)
    d["departments_detail"] = deps.parse_detail(d.get("departments_detail"), d.get("departments") or "")
    d["departments"] = [x for x in (d.get("departments") or "").split(";") if x]
    d["details"] = json.loads(d["details"]) if d.get("details") else {}
    d["edited_fields"] = json.loads(d["edited_fields"]) if d.get("edited_fields") else []
    return d


def _now() -> datetime:
    """«Сейчас» системы для ролей: конец дня as_of (в демо — последняя дата демо-окна). Дата без времени у новости — полдень."""
    return datetime.fromisoformat(as_of() + "T23:59:59")


@app.get("/api/events")
def api_events(request: Request, dept: str = "", cat: str = "", from_: str = Query("", alias="from"), to: str = "", review: int = 0, limit: int = 0,
               all: int = 0, topic: str = ""):
    """Лента событий. Порядок — по приоритету роли (?role= → cookie → роль по умолчанию), фильтр роли снимается параметром all=1;
    явный период (from/to) тоже показывает всё. В каждом элементе: priority, critical, для роли «Вахта» ещё worker_status."""
    role = roles.get_role(request)
    return _events(dept, cat, from_, to, review, limit, role=role, all_news=bool(all or from_ or to), topic=topic)


def _query_events(dept="", cat="", dfrom="", dto="", review=0, since: str = "") -> list[dict]:
    """События без дублей, касающиеся компании, не позже «сегодня» (as_of), с разобранными подразделениями и деталями."""
    today = as_of()
    q = ("SELECT n.id, n.title, n.source, n.url, n.published_at, n.src_count, n.lang, n.is_demo, s.* FROM v_news n "
         "JOIN v_assessment s ON s.news_id=n.id WHERE n.dup_of IS NULL AND s.relevant=1 AND n.published_at<=?")
    args = [today + "T99"]
    if dept:   # фильтр по названию или id службы (по полю departments: названия через «;»)
        dep_id = deps.normalize(dept)
        q += " AND (';'||s.departments||';') LIKE ?"
        args.append(f"%;{deps.name(dep_id) if dep_id else dept};%")
    if cat:
        q += " AND s.main_category=?"
        args.append(cat)
    if dfrom or since:
        q += " AND n.published_at>=?"
        args.append(dfrom or since)
    if dto:
        q += " AND n.published_at<=?"
        args.append(dto + "T99")
    if review:
        q += " AND s.needs_review=1"
    with db.session() as con:
        return [_event_dict(r) for r in con.execute(q, args)]


def _events(dept, cat, dfrom, dto, review, limit, role=None, all_news=False, topic=""):
    cfg = config.load()
    today = as_of()
    rows = _query_events(dept, cat, dfrom, dto, review)
    if topic:
        rows = [r for r in rows if roles.topic_matches(r, topic)]
    role = roles.normalize_role(role)
    ranked = roles.rank(rows, role, _now(), all_news=all_news)
    with db.session() as con:   # критичное, но ещё не оценённое моделью: метка без числа влияния
        pending = scoring_queue.pending_critical(con, today) if not (dept or cat or review or topic) else []
    return {"items": ranked[: (limit or cfg["feed"]["default_limit"])], "total": len(ranked), "hidden_by_role": len(rows) - len(ranked),
            "pending": pending, "role": role}


# ---------------- роли: «Требует внимания» (Руководство), плитки «Обстановка» (Вахта), список ролей
@app.get("/api/roles")
def api_roles(request: Request):
    return {"default": roles.default_role(), "current": roles.get_role(request), "roles": roles.public_roles()}


@app.get("/api/attention")
def api_attention(request: Request):
    """Руководство: события за 7 дней с impact ≤ −3 или критические, до 5 штук, по приоритету роли."""
    role = roles.get_role(request)
    rows = _query_events(since=(_now() - timedelta(days=roles.load_roles()["attention"]["days"] + 1)).date().isoformat())
    items = roles.attention(rows, role, _now())
    return {"items": items, "empty_text": roles.load_roles()["texts"]["attention_empty"], "role": role}


@app.get("/api/worker/topics")
def api_worker_topics():
    """Вахта: плитки «Обстановка» (худший статус темы за 48 часов) и плашка-предупреждение, если есть «Опасно». От роли в запросе не зависит."""
    cfg = roles.load_roles()
    now = _now()
    rows = _query_events(since=(now - timedelta(hours=cfg["worker_window_hours"] + 24)).date().isoformat())
    return {"tiles": roles.worker_topics(rows, now), "warning": roles.worker_warning(rows, now), "window_hours": cfg["worker_window_hours"],
            "disclaimer": cfg["texts"]["worker_disclaimer"], "status_labels": cfg["worker_status"]["labels"]}


@app.get("/api/dashboard")
def api_dashboard(request: Request):
    """Дашборд одним ответом: плитки, ряды графиков, значения срезов, шаг времени, подпись набора. От роли не зависит."""
    return dashboard.payload(dict(request.query_params), as_of())


@app.get("/api/dashboard/items")
def api_dashboard_items(request: Request, sort: str = "", order: str = "", page: int = 1, limit: int = 0):
    return dashboard.items_page(dict(request.query_params), as_of(), sort=sort, page=page, order=order, limit=min(max(limit, 0), 100))


@app.get("/api/dashboard/items.csv")
def api_dashboard_items_csv(request: Request):
    body = dashboard.items_csv(dict(request.query_params), as_of())
    return Response(body, media_type="text/csv; charset=utf-8", headers={"Content-Disposition": 'attachment; filename="dashboard_items.csv"'})


@app.get("/api/departments/summary")
def api_departments_summary(days: int = 7):
    """«Кого касается сейчас»: по каждой службе — число событий за последние дни и сумма |влияния| (события без дублей, касающиеся компании)."""
    today = as_of()
    d0 = (datetime.fromisoformat(today) - timedelta(days=days)).date().isoformat()
    acc = {d["id"]: {"id": d["id"], "name": d["name"], "events": 0, "impact_sum": 0, "negative": 0} for d in deps.all_departments()}
    with db.session() as con:
        for r in con.execute("SELECT s.impact, s.departments_detail, s.departments FROM v_news n JOIN v_assessment s ON s.news_id=n.id "
                             "WHERE n.dup_of IS NULL AND s.relevant=1 AND n.published_at>? AND n.published_at<=?", (d0, today + "T99")):
            for d in deps.parse_detail(r["departments_detail"], r["departments"]):
                a = acc.get(d["id"])
                if a:
                    a["events"] += 1
                    a["impact_sum"] += abs(r["impact"])
                    a["negative"] += 1 if r["impact"] < 0 else 0
    items = sorted(acc.values(), key=lambda a: (-a["impact_sum"], -a["events"], a["name"]))
    return {"days": days, "as_of": today, "items": items}


@app.get("/api/events/{event_id}")
def api_event(event_id: int, request: Request):
    with db.session() as con:
        r = con.execute("SELECT n.id, n.title, n.text, n.source, n.url, n.published_at, n.src_count, n.lang, n.is_demo, s.* "
                        "FROM v_news n JOIN v_assessment s ON s.news_id=n.id WHERE n.id=?", (event_id,)).fetchone()
        if not r:
            raise HTTPException(404, "Событие не найдено")
        ev = _event_dict(r)
        # объединение подразделений по всем новостям события: порядок — по числу новостей, обоснование — из самой свежей
        dup_details = [deps.parse_detail(x["departments_detail"], x["departments"]) for x in con.execute(
            "SELECT s.departments_detail, s.departments FROM v_news n JOIN v_assessment s ON s.news_id=n.id WHERE n.dup_of=? AND s.relevant=1 "
            "ORDER BY n.published_at DESC", (event_id,))]
        ev["departments_detail"] = deps.union_for_event([ev["departments_detail"]] + dup_details) if ev["relevant"] else []
        ev["examples"] = journal.prompt_examples(con, event_id, {x["id"]: x for x in app.state.scorer.ref.rows})
        ev["model_label"] = journal.model_label(ev)
        role = roles.get_role(request)
        ev["priority"], ev["critical"] = round(roles.priority(ev, role, _now()), 3), roles.is_critical(ev)
        if role == "worker":
            ev["worker_status"] = roles.worker_status(ev)
        ev["duplicates"] = [dict(d) for d in con.execute(
            "SELECT source,url,title,published_at FROM news WHERE dup_of=? ORDER BY published_at", (event_id,))]
    return ev


# ---------------- ручная правка оценки (слой поверх ответа модели; логика — app/assessment.py)
@app.exception_handler(assessment.AssessmentError)
async def _assessment_error(request: Request, e: assessment.AssessmentError):
    return JSONResponse(status_code=e.status, content={"detail": e.message, "errors": e.errors})


ARCHIVE_NOTE = "Архивная разметка команды, правится в data/reference.csv"


def _edit_gate(request: Request, dataset: str = "") -> None:
    """Архив правке не подлежит (403); править могут роли из roles.yaml → edit_roles. Логинов нет: это учёт, а не защита."""
    if dataset == "archive":
        raise assessment.AssessmentError(403, ARCHIVE_NOTE)
    if not assessment.can_edit_role(roles.get_role(request)):
        raise assessment.AssessmentError(403, "Исправлять оценку могут роли: " + ", ".join(roles.load_roles()["roles"][r]["name"] for r in assessment.edit_roles()))


def _after_edit(con) -> None:
    """После правки: сброс кэшей дашбордов и дайджест (индекс уже пересчитан в assessment)."""
    dashboard.clear_cache()
    try:
        digest.write_files(con)
    except OSError:
        pass


@app.get("/api/items/{item_id}/assessment")
def api_assessment(item_id: int, request: Request, dataset: str = ""):
    """Модельная, ручная и итоговая оценки, version, история и справочники для формы."""
    if dataset == "archive":
        raise assessment.AssessmentError(403, ARCHIVE_NOTE)
    with db.session() as con:
        out = assessment.get_assessment(con, item_id)
        today = as_of()
        out["index_now"] = index.compute(con, today[:10])["value"]
    role = roles.get_role(request)
    out.update(can_edit=assessment.can_edit_role(role), role=role, labels=assessment.LABELS, as_of=today,
               departments_catalog=[{"id": d["id"], "name": d["name"]} for d in deps.all_departments()],
               limits={"explanation": assessment.EXPLANATION_MAX, "title": assessment.TITLE_MAX, "reason_min": deps.REASON_MIN, "reason_max": deps.REASON_MAX,
                       "max_departments": deps.max_departments()},
               groups=assessment.GROUPS, langs=assessment.LANGS, cat_labels=CAT_LABELS, editable=not out["material"]["dup_of"])
    return out


def _fields(body: dict) -> dict:
    return {k: v for k, v in body.items() if k not in ("editor", "reason", "version", "dataset")}


@app.put("/api/items/{item_id}/assessment")
def api_assessment_save(item_id: int, request: Request, body: dict = Body(...)):
    """Сохранить правку: изменённые поля + reason + editor + version. Ответ — новая итоговая оценка и индекс до/после."""
    _edit_gate(request, body.get("dataset", ""))
    with live.WRITE_LOCK, db.session() as con:
        out = assessment.save(con, item_id, _fields(body), body.get("editor", ""), body.get("reason", ""), body.get("version"), as_of())
        _after_edit(con)
    return out


@app.post("/api/items/{item_id}/assessment/preview")
def api_assessment_preview(item_id: int, request: Request, body: dict = Body(...)):
    """Предпросмотр: индекс до и после правки (та же функция index.compute), в базу ничего не пишется."""
    _edit_gate(request, body.get("dataset", ""))
    with live.WRITE_LOCK, db.session() as con:
        return assessment.preview(con, item_id, _fields(body), as_of())


@app.delete("/api/items/{item_id}/assessment")
def api_assessment_revert(item_id: int, request: Request, body: dict = Body(...)):
    """Вернуть оценку модели (editor и reason — в теле): ручной слой удаляется, история остаётся."""
    _edit_gate(request, body.get("dataset", ""))
    with live.WRITE_LOCK, db.session() as con:
        out = assessment.revert(con, item_id, body.get("editor", ""), body.get("reason", ""), body.get("version"), as_of())
        _after_edit(con)
    return out


@app.post("/api/items/{item_id}/to-reference")
def api_to_reference(item_id: int, request: Request, body: dict = Body(...)):
    """Добавить новость с ручной оценкой в data/reference.csv (test.csv не трогается; совпадение с тестом — отказ)."""
    _edit_gate(request, body.get("dataset", ""))
    with live.WRITE_LOCK, db.session() as con:
        return assessment.to_reference(con, item_id, body.get("editor", ""), getattr(app.state, "scorer", None))


@app.get("/api/corrections.csv")
def api_corrections_csv():
    with db.session() as con:
        body = assessment.corrections_csv(con)
    return Response(body, media_type="text/csv; charset=utf-8", headers={"Content-Disposition": 'attachment; filename="corrections.csv"'})


@app.get("/api/corrections/stats")
def api_corrections_stats():
    with db.session() as con:
        return assessment.stats(con)


class ScoreIn(BaseModel):
    title: str
    text: str = ""
    source: str = ""
    date: str = ""
    url: str = ""


UNAVAILABLE = ("Модель оценки сейчас недоступна (сервер llama-server не отвечает), поэтому оценить новость нельзя. "
               "Запустите сайт командой python run.py или установите модель: python scripts/setup_llm.py.")
JOBS: dict[str, dict] = {}
_pool = ThreadPoolExecutor(max_workers=1)   # «Проверить новость» идёт в одну очередь с моделью; сайт при этом не блокируется
_jobs_lock = threading.Lock()


def _score_one(item: dict) -> dict:
    res = app.state.scorer.score(item.get("title", ""), item.get("text", ""), item.get("source", ""), item.get("url", ""), item.get("date"))
    out = flat(res)
    out.update(departments_detail=res["departments_detail"], examples=res["examples"], details=res["details"], title=item.get("title", ""), llm={k: v for k, v in res["llm"].items() if k != "raw"},
               model_label=journal.model_label({"llm_model": res["llm"].get("model"), "method": res["method"]}))
    out["existing_id"] = None
    try:   # новость уже есть в базе (тот же заголовок): на экране можно перейти к правке её оценки
        with db.session() as con:
            row = con.execute("SELECT n.id FROM v_news n JOIN v_assessment s ON s.news_id=n.id WHERE n.dup_of IS NULL AND lower(n.title)=lower(?) "
                              "ORDER BY n.id DESC LIMIT 1", (item.get("title", "").strip(),)).fetchone()
        out["existing_id"] = row["id"] if row else None
    except sqlite3.Error:
        pass
    return out


def _run_job(job: dict, items: list[dict]) -> None:
    job["state"] = "running"
    out = []
    try:
        for i, item in enumerate(items):
            job["progress"] = {"done": i, "total": len(items)}
            out.append(_score_one(item))
        job.update(state="done", items=out, progress={"done": len(items), "total": len(items)})
    except ModelUnavailable:
        job.update(state="error", error=UNAVAILABLE)
    except ModelBadOutput as e:
        job.update(state="error", error=f"Модель вернула ответ, который не прошёл проверку: {e}")
    except Exception as e:  # noqa: BLE001
        job.update(state="error", error=f"{type(e).__name__}: {e}")


def _start_job(items: list[dict]) -> dict:
    with _jobs_lock:
        for k in list(JOBS)[:-40]:   # старые задачи не копим
            JOBS.pop(k, None)
        job = {"id": uuid.uuid4().hex, "state": "queued", "progress": {"done": 0, "total": len(items)}}
        JOBS[job["id"]] = job
    _pool.submit(_run_job, job, items)
    return job


@app.post("/api/score")
def api_score(body: ScoreIn):
    """Оценка новости из формы; в базу не сохраняется. Асинхронно: возвращает job, результат — GET /api/score/{job}."""
    if not body.title.strip():
        raise HTTPException(422, "Нужен заголовок")
    return {"job": _start_job([body.model_dump()])["id"]}


@app.get("/api/score/{job_id}")
def api_score_job(job_id: str):
    job = JOBS.get(job_id)
    if not job:
        raise HTTPException(404, "Задача не найдена (возможно, сервер перезапускался)")
    out = {k: job.get(k) for k in ("id", "state", "progress", "error")}
    if job["state"] == "done":
        out["items"] = job["items"]
        out["result"] = job["items"][0] if len(job["items"]) == 1 else None
    return out


@app.post("/api/score/batch")
async def api_score_batch(file: UploadFile = File(...)):
    raw = (await file.read()).decode("utf-8-sig", errors="replace")
    rows = [r for r in csv.DictReader(io.StringIO(raw)) if (r.get("title") or "").strip()]
    if not rows:
        raise HTTPException(422, "В CSV нет строк с колонкой title (ожидаются title,text,source,date)")
    limit = config.load()["llm_core"]["queue"]["batch_limit"]
    job = _start_job([{**r, "date": r.get("date", "")} for r in rows[:limit]])
    return {"job": job["id"], "total": min(len(rows), limit), "truncated": len(rows) > limit, "limit": limit}


@app.get("/api/digest")
def api_digest():
    with db.session() as con:
        return digest.build(con, as_of())


@app.get("/api/metrics")
def api_metrics():
    """Метрики качества: текущие (Qwen) и базовые (прежняя система, data/metrics_knn_baseline.json) — для таблицы «было → стало»."""
    p = config.path("metrics")
    if not p.exists():
        return {"available": False}
    out = {"available": True, **json.loads(p.read_text(encoding="utf-8"))}
    out.pop("predictions", None)
    out.pop("predictions_no_rules", None)
    bd = config.ROOT / "data" / "metrics_departments_before.json"
    if bd.exists():
        out["departments_before"] = json.loads(bd.read_text(encoding="utf-8"))
    b = config.ROOT / "data" / "metrics_knn_baseline.json"
    if b.exists():
        base = json.loads(b.read_text(encoding="utf-8"))
        out["baseline"] = {k: base.get(k) for k in ("label", "test", "no_rules")}
    return out


@app.get("/api/health")
def api_health():
    with db.session() as con:
        n_news = con.execute("SELECT COUNT(*) FROM news").fetchone()[0]
        return {"status": "ok", "model_available": model_available(), "model": config.load()["llm_core"]["model_name"], "mode": config.load()["mode"],
                "as_of": as_of(), "news": n_news, "reference_size": len(app.state.scorer.ref.rows),
                "last_collect": db.get_meta(con, "last_collect"), "collect": live.status_summary(con), **queue_info(con)}
