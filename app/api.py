"""FastAPI: HTML-страницы (Jinja2) и JSON-эндпоинты."""
import csv
import io
import json
from contextlib import asynccontextmanager
from datetime import datetime, timedelta

from fastapi import FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from . import config, db, demo, digest, embedder, index, indicators, journal, live, scheduler
from .preprocess import model_text
from .scorer import Scorer, flat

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
    scheduler.start(app.state.scorer)
    yield


app = FastAPI(title="Индекс влияния — Альянс Алтын", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=str(WEB / "static")), name="static")


def as_of() -> str:
    """«Сегодня» системы: в демо — последняя дата демо-окна, в живом режиме — текущая дата."""
    if config.load()["mode"] == "demo":
        return config.load()["demo"]["end"]
    return datetime.now().date().isoformat()


def page(request: Request, name: str, **ctx):
    cfg = config.load()
    base = {"mode": cfg["mode"], "as_of": as_of(), "zones": cfg["index"]["zones"], "cat_labels": CAT_LABELS,
            "marker": cfg["index"]["event_marker_abs_impact"], "marker_mid": cfg["index"]["review_marker_abs_impact"]}
    return templates.TemplateResponse(request, name, {**base, **ctx})


# ---------------- страницы
@app.get("/", response_class=HTMLResponse)
def p_index(request: Request):
    return page(request, "index.html", active="index")


@app.get("/feed", response_class=HTMLResponse)
def p_feed(request: Request):
    with db.session() as con:
        depts = sorted({d for r in con.execute("SELECT departments FROM scores WHERE departments!=''") for d in r[0].split(";") if d})
    return page(request, "feed.html", active="feed", depts=depts)


@app.get("/event/{event_id}", response_class=HTMLResponse)
def p_event(request: Request, event_id: int):
    return page(request, "event.html", active="feed", event_id=event_id)


@app.get("/check", response_class=HTMLResponse)
def p_check(request: Request):
    return page(request, "check.html", active="check")


@app.get("/quality", response_class=HTMLResponse)
def p_quality(request: Request):
    return page(request, "quality.html", active="quality")


@app.get("/journal", response_class=HTMLResponse)
def p_journal(request: Request):
    news = [s for s in live.sources() if live.is_news(s)]   # во вкладке «Материалы» только новостные источники (не показатели)
    return page(request, "journal.html", active="journal", groups=sorted({s["group"] for s in news}),
                statuses=ITEM_STATUSES, sources=[s["name"] for s in news], cat_options=CAT_LABELS, tones=journal.TONE_LABELS)


@app.get("/settings", response_class=HTMLResponse)
def p_settings(request: Request):
    return page(request, "settings.html", active="settings", cfg=config.load())


ITEM_STATUSES = journal.STATUS_LABELS


# ---------------- API
@app.get("/api/status")
def api_status():
    """Режим, время последнего сбора, сколько источников работает, признак «нет связи» — для верхней строки сайта."""
    with db.session() as con:
        return live.status_summary(con)


@app.get("/api/journal/sources")
def api_journal_sources():
    with db.session() as con:
        return {"items": journal.sources_state(con), "mode": config.load()["mode"]}


def _jflt(source, group, status, from_, to, relevant, category, tone, review, q):
    return dict(source=source, group=group, status=status, dfrom=from_, dto=to, relevant=relevant, category=category, tone=tone,
                review=review, q=q)


@app.get("/api/journal/items")
def api_journal_items(source: str = "", group: str = "", status: str = "", from_: str = Query("", alias="from"), to: str = "",
                      relevant: int = 0, category: str = "", tone: str = "", review: int = 0, q: str = "",
                      sort: str = "date", order: str = "desc", page: int = 1):
    """Таблица «Материалы»: по строке на каждую спарсенную новость, с оценкой. Пагинация по 50."""
    with db.session() as con:
        return journal.items(con, page=page, sort=sort, order=order, **_jflt(source, group, status, from_, to, relevant, category, tone, review, q))


@app.get("/api/journal/items.csv")
def api_journal_items_csv(source: str = "", group: str = "", status: str = "", from_: str = Query("", alias="from"), to: str = "",
                          relevant: int = 0, category: str = "", tone: str = "", review: int = 0, q: str = "",
                          sort: str = "date", order: str = "desc"):
    with db.session() as con:
        body = journal.items_csv(con, sort=sort, order=order, **_jflt(source, group, status, from_, to, relevant, category, tone, review, q))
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
            "SELECT n.id, n.title, substr(n.published_at,1,10) AS day, s.impact FROM news n JOIN scores s ON s.news_id=n.id "
            "WHERE s.relevant=1 AND ABS(s.impact)>=? AND n.dup_of IS NULL AND n.published_at>=? AND n.published_at<=?",
            (mk, d0, today + "T99"))]
        why = _why(con, cur["ts"])
    return {"history": hist, "current": cur["value"], "news_part": cur["news_part"], "ind_part": cur["ind_part"],
            "delta_day": cur["value"] - prev, "zone": index.zone(cur["value"]), "as_of": today, "markers": markers,
            "why": why, "mode": config.load()["mode"]}


def _why(con, ts: str, n: int = 3) -> list[dict]:
    rows = con.execute("SELECT kind,ref_id,label,value FROM contributions WHERE ts=? ORDER BY ABS(value) DESC LIMIT ?", (ts, n)).fetchall()
    return [dict(r) for r in rows]


@app.get("/api/contributions")
def api_contributions(date: str | None = None):
    with db.session() as con:
        ts = date or (con.execute("SELECT MAX(ts) AS t FROM index_history WHERE ts<=?", (as_of() + "T99",)).fetchone()["t"])
        rows = [dict(r) for r in con.execute("SELECT kind,ref_id,label,value FROM contributions WHERE ts=? ORDER BY value", (ts,))]
        h = con.execute("SELECT value FROM index_history WHERE ts=?", (ts,)).fetchone()
        events = {}
        for r in rows:
            if r["kind"] == "news":
                n = con.execute("SELECT n.published_at, s.impact FROM news n JOIN scores s ON s.news_id=n.id WHERE n.id=?", (int(r["ref_id"]),)).fetchone()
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
    d["departments"] = [x for x in (d.get("departments") or "").split(";") if x]
    d["details"] = json.loads(d["details"]) if d.get("details") else {}
    return d


@app.get("/api/events")
def api_events(dept: str = "", cat: str = "", from_: str = Query("", alias="from"), to: str = "", review: int = 0, limit: int = 0):
    return _events(dept, cat, from_, to, review, limit)


def _events(dept, cat, dfrom, dto, review, limit):
    cfg = config.load()
    today = as_of()
    q = ("SELECT n.id, n.title, n.source, n.url, n.published_at, n.src_count, n.lang, n.is_demo, s.* FROM news n "
         "JOIN scores s ON s.news_id=n.id WHERE n.dup_of IS NULL AND s.relevant=1 AND n.published_at<=?")
    args = [today + "T99"]
    if dept:
        q += " AND (';'||s.departments||';') LIKE ?"
        args.append(f"%;{dept};%")
    if cat:
        q += " AND s.main_category=?"
        args.append(cat)
    if dfrom:
        q += " AND n.published_at>=?"
        args.append(dfrom)
    if dto:
        q += " AND n.published_at<=?"
        args.append(dto + "T99")
    if review:
        q += " AND s.needs_review=1"
    with db.session() as con:
        rows = [_event_dict(r) for r in con.execute(q, args)]
    hl = cfg["feed"]["freshness_half_life_days"]
    for r in rows:
        age = max((datetime.fromisoformat(today) - datetime.fromisoformat(r["published_at"][:10])).days, 0)
        r["rank_score"] = abs(r["impact"]) * 0.5 ** (age / hl)
    rows.sort(key=lambda r: (-r["rank_score"], r["published_at"]))
    return {"items": rows[: (limit or cfg["feed"]["default_limit"])], "total": len(rows)}


@app.get("/api/events/{event_id}")
def api_event(event_id: int):
    with db.session() as con:
        r = con.execute("SELECT n.id, n.title, n.text, n.source, n.url, n.published_at, n.src_count, n.lang, n.is_demo, s.* "
                        "FROM news n JOIN scores s ON s.news_id=n.id WHERE n.id=?", (event_id,)).fetchone()
        if not r:
            raise HTTPException(404, "Событие не найдено")
        ev = _event_dict(r)
        refs = {x["id"]: x for x in app.state.scorer.ref.rows}
        ev["neighbors"] = []
        for n in con.execute("SELECT ref_id,similarity,rank FROM neighbors WHERE news_id=? ORDER BY rank", (event_id,)):
            ref = refs.get(n["ref_id"], {})
            ev["neighbors"].append({"ref_id": n["ref_id"], "similarity": n["similarity"], "rank": n["rank"],
                                    "title": ref.get("title", ""), "impact": ref.get("impact"), "url": ref.get("url", ""),
                                    "relevant": ref.get("relevant"), "date": ref.get("date", "")})
        ev["duplicates"] = [dict(d) for d in con.execute(
            "SELECT source,url,title,published_at FROM news WHERE dup_of=? ORDER BY published_at", (event_id,))]
        llm = con.execute("SELECT result FROM llm_checks WHERE news_id=?", (event_id,)).fetchone()
        ev["llm"] = json.loads(llm["result"]) if llm else None
    return ev


class ScoreIn(BaseModel):
    title: str
    text: str = ""
    source: str = ""
    date: str = ""
    url: str = ""


def _score_one(item: dict, qvec=None) -> dict:
    res = app.state.scorer.score(item.get("title", ""), item.get("text", ""), item.get("source", ""), item.get("url", ""),
                                 item.get("date"), qvec=qvec)
    out = flat(res)
    out.update(neighbors=res["neighbors"][:5], details=res["details"], title=item.get("title", ""))
    return out


@app.post("/api/score")
def api_score(body: ScoreIn):
    """Оценка новости из формы; в базу не сохраняется."""
    if not body.title.strip():
        raise HTTPException(422, "Нужен заголовок")
    return _score_one(body.model_dump())


@app.post("/api/score/batch")
async def api_score_batch(file: UploadFile = File(...)):
    raw = (await file.read()).decode("utf-8-sig", errors="replace")
    rows = [r for r in csv.DictReader(io.StringIO(raw)) if (r.get("title") or "").strip()]
    if not rows:
        raise HTTPException(422, "В CSV нет строк с колонкой title (ожидаются title,text,source,date)")
    vecs = embedder.embed([model_text(r.get("title", ""), r.get("text", "")) for r in rows[:200]])
    return {"items": [_score_one({**r, "date": r.get("date", "")}, v) for r, v in zip(rows[:200], vecs)]}


@app.get("/api/digest")
def api_digest():
    with db.session() as con:
        return digest.build(con, as_of())


@app.get("/api/metrics")
def api_metrics():
    p = config.path("metrics")
    if not p.exists():
        return {"available": False}
    return {"available": True, **json.loads(p.read_text(encoding="utf-8"))}


@app.get("/api/health")
def api_health():
    with db.session() as con:
        n_news = con.execute("SELECT COUNT(*) FROM news").fetchone()[0]
        return {"status": "ok", "model_loaded": embedder.is_loaded(), "mode": config.load()["mode"], "as_of": as_of(),
                "news": n_news, "reference_size": len(app.state.scorer.ref.rows),
                "last_collect": db.get_meta(con, "last_collect"), "collect": live.status_summary(con)}
