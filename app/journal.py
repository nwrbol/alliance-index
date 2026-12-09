"""Журнал сбора: чтение fetch_runs, fetch_items, indicator_runs для страницы /journal и выгрузки CSV."""
import csv
import io
from datetime import datetime, timedelta

from . import config, live, scheduler

PAGE_SIZE = 50
ITEM_COLUMNS = ["collected_at", "published_at", "source_name", "source_group", "title", "url", "status", "impact", "relevant", "news_id", "dup_of", "note"]


def sources_state(con) -> list[dict]:
    since = (datetime.now() - timedelta(hours=24)).isoformat(timespec="seconds")
    out = []
    for src in live.sources():
        last = con.execute("SELECT * FROM fetch_runs WHERE source_name=? AND status!='running' ORDER BY id DESC LIMIT 1", (src["name"],)).fetchone()
        run_now = con.execute("SELECT 1 FROM fetch_runs WHERE source_name=? AND status='running' LIMIT 1", (src["name"],)).fetchone()
        ok = con.execute("SELECT MAX(finished_at) AS t FROM fetch_runs WHERE source_name=? AND status IN ('ok','partial')", (src["name"],)).fetchone()
        if src["enabled"]:
            st = con.execute("SELECT COUNT(*) AS runs, SUM(status IN ('error','robots_denied','no_access')) AS errors, SUM(items_found) AS found, "
                             "SUM(items_new) AS new, SUM(items_relevant) AS relevant FROM fetch_runs "
                             "WHERE source_name=? AND started_at>=?", (src["name"], since)).fetchone()
        else:   # у выключенного источника запусков нет; запись о причине — не запуск и не ошибка
            st = {"runs": 0, "errors": 0, "found": 0, "new": 0, "relevant": 0}
        status = "disabled" if not src["enabled"] else ("running" if run_now else (last["status"] if last else "pending"))
        if not src["enabled"] and last and last["status"] == "no_access":
            status = "no_access"
        out.append({
            "name": src["name"], "group": src["group"], "type": src["type"], "url": src["url"], "enabled": src["enabled"],
            "interval_minutes": src["interval_minutes"], "note": src.get("note", ""),
            "status": status, "last_run": last["started_at"] if last else None, "last_success": ok["t"] if ok else None,
            "next_run": scheduler.next_run(src) if src["enabled"] else None,
            "last_error": (last["error_message"] if last and last["status"] not in ("ok",) else "") or "",
            "http_code": last["http_code"] if last else None,
            "runs_24h": st["runs"] or 0, "errors_24h": st["errors"] or 0, "found_24h": st["found"] or 0,
            "new_24h": st["new"] or 0, "relevant_24h": st["relevant"] or 0,
        })
    return out


def _where(source="", group="", status="", dfrom="", dto="", relevant=0):
    q, args = " WHERE 1=1", []
    if source:
        q += " AND fi.source_name=?"; args.append(source)
    if group:
        q += " AND fi.source_group=?"; args.append(group)
    if status:
        q += " AND fi.status=?"; args.append(status)
    if dfrom:
        q += " AND fi.collected_at>=?"; args.append(dfrom)
    if dto:
        q += " AND fi.collected_at<=?"; args.append(dto + "T99")
    if relevant:
        q += " AND fi.relevant=1"
    return q, args


def items(con, page=1, **flt) -> dict:
    where, args = _where(**flt)
    total = con.execute("SELECT COUNT(*) FROM fetch_items fi" + where, args).fetchone()[0]
    page = max(int(page or 1), 1)
    rows = con.execute(
        "SELECT fi.*, d.title AS dup_title, d.url AS dup_url FROM fetch_items fi LEFT JOIN news d ON d.id=fi.dup_of" + where +
        " ORDER BY fi.collected_at DESC, fi.id DESC LIMIT ? OFFSET ?", args + [PAGE_SIZE, (page - 1) * PAGE_SIZE]).fetchall()
    return {"items": [dict(r) for r in rows], "total": total, "page": page, "pages": max(1, -(-total // PAGE_SIZE)), "page_size": PAGE_SIZE}


def items_csv(con, **flt) -> str:
    where, args = _where(**flt)
    rows = con.execute("SELECT fi.* FROM fetch_items fi" + where + " ORDER BY fi.collected_at DESC, fi.id DESC", args).fetchall()
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(ITEM_COLUMNS)
    for r in rows:
        w.writerow([r[c] for c in ITEM_COLUMNS])
    return "\ufeff" + buf.getvalue()   # BOM: Excel открывает кириллицу правильно


def indicator_history(con, dfrom="", dto="", limit=500) -> list[dict]:
    q, args = "SELECT * FROM indicator_runs WHERE 1=1", []
    if dfrom:
        q += " AND ts>=?"; args.append(dfrom)
    if dto:
        q += " AND ts<=?"; args.append(dto + "T99")
    rows = con.execute(q + " ORDER BY id DESC LIMIT ?", args + [limit]).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["manual"] = r["status"] in ("manual", "stale")
        out.append(d)
    return out


def indicator_sources(con) -> dict:
    """Последний запуск по каждому показателю: источник, адрес, дата значения, статус (для плиток на главной)."""
    out = {}
    for r in con.execute("SELECT * FROM indicator_runs WHERE id IN (SELECT MAX(id) FROM indicator_runs GROUP BY indicator)"):
        out[r["indicator"]] = {"source": r["source_name"], "url": r["request_url"], "status": r["status"], "value_date": r["value_date"], "ts": r["ts"],
                               "manual": r["status"] in ("manual", "stale"), "error": r["error_message"]}
    return out
