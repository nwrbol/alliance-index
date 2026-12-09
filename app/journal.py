"""Журнал сбора: чтение fetch_runs, fetch_items, indicator_runs для страницы /journal и выгрузки CSV."""
import csv
import io
import json
from datetime import datetime, timedelta

from . import config, live, scheduler

PAGE_SIZE = 50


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


CAT_LABELS = {"econ": "Экономический", "polit": "Политический", "social": "Социальный", "tech": "Технологический", "nature": "Природный"}
TONE_LABELS = {"positive": "положительный", "neutral": "нейтральный", "negative": "отрицательный"}
STATUS_LABELS = {"scored": "оценено", "not_relevant": "не касается", "duplicate": "дубль", "already_seen": "уже было",
                 "older_than_reference": "старше эталона", "extract_failed": "ошибка извлечения"}
STATUS_REASONS = {
    "duplicate": "Это то же событие, о котором уже написало другое СМИ (заголовок похож на ≥ 90 % или вектор почти совпадает). "
                 "Оценка берётся у исходной новости; счётчик источников события увеличен.",
    "already_seen": "Этот адрес уже есть в эталоне или в базе, повторно не оцениваем.",
    "older_than_reference": "Новость не новее последней даты эталона: оценивать её по эталону некорректно, поэтому она пропущена.",
    "extract_failed": "Из страницы не удалось получить текст статьи, оценка не проводилась.",
    "not_relevant": "Оценка не проводилась: новость отсеяна до оценки.",
}
MOD_LABELS = {"status": "Статус события", "scale": "Масштаб", "source": "Источник"}

# pubkey: что считать датой публикации (время, если есть; иначе дата; иначе момент сбора)
_PUB = "COALESCE(NULLIF(fi.published_time,''), NULLIF(fi.published_at,''), fi.collected_at)"
_BASE = ("SELECT fi.id, fi.collected_at, fi.published_at, fi.published_time, fi.source_name, fi.source_group, fi.url, fi.title, fi.status, "
         "fi.news_id, fi.dup_of, fi.note, s.news_id AS scored_id, s.relevant, s.impact, s.tone, s.main_category, s.cat_econ, s.cat_polit, "
         "s.cat_social, s.cat_tech, s.cat_nature, s.needs_review, s.departments, s.explanation, s.confidence, " + _PUB + " AS pubkey "
         "FROM fetch_items fi LEFT JOIN scores s ON s.news_id=COALESCE(fi.dup_of, fi.news_id)")


def _where(source="", group="", status="", dfrom="", dto="", relevant=0, category="", tone="", review=0, q=""):
    w, args = " WHERE 1=1", []
    for cond, val in ((" AND fi.source_name=?", source), (" AND fi.source_group=?", group), (" AND fi.status=?", status),
                      (" AND s.main_category=?", category), (" AND s.tone=?", tone)):
        if val:
            w += cond; args.append(val)
    if dfrom:
        w += f" AND substr({_PUB},1,10)>=?"; args.append(dfrom)
    if dto:
        w += f" AND substr({_PUB},1,10)<=?"; args.append(dto)
    if relevant:
        w += " AND s.relevant=1"
    if review:
        w += " AND s.needs_review=1"
    if q:
        w += " AND lowerpy(fi.title) LIKE ?"; args.append("%" + q.strip().lower() + "%")
    return w, args


def _order(sort="date", order="desc"):
    d = "ASC" if str(order).lower() == "asc" else "DESC"
    if sort == "impact":
        return f" ORDER BY (s.impact IS NULL), s.impact {d}, pubkey DESC, fi.id DESC"
    return f" ORDER BY pubkey {d}, fi.id {d}"


def _con(con):
    con.create_function("lowerpy", 1, lambda v: (v or "").lower())   # LIKE в SQLite не понимает регистр кириллицы
    return con


def _pub_display(r) -> tuple[str, bool]:
    """(дата публикации 'ГГГГ-ММ-ДД[ ЧЧ:ММ]', это_дата_сбора). Нет даты публикации — берём момент сбора с пометкой."""
    collected = (r["collected_at"] or "")[:16].replace("T", " ")
    if (r["note"] or "").startswith("date_from_collect"):
        return collected, True
    if r["published_time"]:
        return r["published_time"].replace("T", " "), False
    if r["published_at"]:
        return r["published_at"], False
    return collected, True


def _row(r) -> dict:
    pub, is_coll = _pub_display(r)
    mc = r["main_category"] or ""
    scored = r["scored_id"] is not None
    return {
        "id": r["id"], "published_at": pub, "date_is_collected": is_coll, "collected_at": r["collected_at"],
        "group": r["source_group"], "source_name": r["source_name"], "url": r["url"], "title": r["title"],
        "main_category": mc if (scored and r["relevant"]) else "",
        "main_category_label": CAT_LABELS.get(mc, "") if (scored and r["relevant"]) else "",
        "main_category_score": r["cat_" + mc] if (scored and r["relevant"] and mc) else None,
        "impact": r["impact"] if scored else None, "tone": r["tone"] if scored else "",
        "tone_label": TONE_LABELS.get(r["tone"], "") if scored else "",
        "status": r["status"], "status_label": STATUS_LABELS.get(r["status"], r["status"]),
        "relevant": bool(r["relevant"]) if scored else False, "needs_review": bool(r["needs_review"]) if scored else False,
        "news_id": r["news_id"], "dup_of": r["dup_of"], "note": r["note"] or "",
    }


def items(con, page=1, sort="date", order="desc", **flt) -> dict:
    _con(con)
    where, args = _where(**flt)
    total = con.execute("SELECT COUNT(*) FROM fetch_items fi LEFT JOIN scores s ON s.news_id=COALESCE(fi.dup_of, fi.news_id)" + where, args).fetchone()[0]
    page = max(int(page or 1), 1)
    rows = con.execute(_BASE + where + _order(sort, order) + " LIMIT ? OFFSET ?", args + [PAGE_SIZE, (page - 1) * PAGE_SIZE]).fetchall()
    return {"items": [_row(r) for r in rows], "total": total, "page": page, "pages": max(1, -(-total // PAGE_SIZE)), "page_size": PAGE_SIZE,
            "sort": sort, "order": order}


CSV_COLUMNS = ["published_at", "date_is_collected", "collected_at", "group", "source_name", "title", "url", "status", "relevant", "tone", "impact",
               "main_category", "cat_econ", "cat_polit", "cat_social", "cat_tech", "cat_nature", "departments", "explanation", "confidence",
               "needs_review", "news_id", "dup_of", "note"]


def items_csv(con, sort="date", order="desc", **flt) -> str:
    """Выгрузка с теми же фильтрами и сортировкой, что в таблице; все поля оценки."""
    _con(con)
    where, args = _where(**flt)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(CSV_COLUMNS)
    for r in con.execute(_BASE + where + _order(sort, order), args):
        d = _row(r)
        scored = r["scored_id"] is not None
        w.writerow([d["published_at"], int(d["date_is_collected"]), d["collected_at"], d["group"], d["source_name"], d["title"], d["url"],
                    d["status_label"], int(d["relevant"]), d["tone_label"], d["impact"] if scored else "", d["main_category_label"],
                    *[r["cat_" + c] if scored else "" for c in CAT_LABELS], (r["departments"] or "") if scored else "",
                    (r["explanation"] or "") if scored else "", (r["confidence"] or "") if scored else "", int(d["needs_review"]),
                    d["news_id"] or "", d["dup_of"] or "", d["note"]])
    return "\ufeff" + buf.getvalue()   # BOM: Excel открывает кириллицу правильно


def _score_block(con, nid: int, refs: dict, n_neighbors: int) -> dict | None:
    r = con.execute("SELECT * FROM scores WHERE news_id=?", (nid,)).fetchone()
    if not r:
        return None
    det = json.loads(r["details"]) if r["details"] else {}
    mods = []
    for k, label in MOD_LABELS.items():
        m = (det.get("modifiers") or {}).get(k)
        if m:
            mods.append({"key": k, "label": label, "factor": m.get("factor"), "phrase": m.get("phrase", "")})
    nb = []
    for n in con.execute("SELECT ref_id,similarity,rank FROM neighbors WHERE news_id=? ORDER BY rank LIMIT ?", (nid, n_neighbors)):
        ref = refs.get(n["ref_id"], {})
        nb.append({"ref_id": n["ref_id"], "similarity": n["similarity"], "title": ref.get("title", ""), "impact": ref.get("impact"),
                   "url": ref.get("url", ""), "date": ref.get("date", "")})
    rule = (det.get("rules") or {}).get("applied")
    return {"relevant": bool(r["relevant"]), "tone": r["tone"], "tone_label": TONE_LABELS.get(r["tone"], r["tone"]), "impact": r["impact"],
            "cats": {c: r["cat_" + c] for c in CAT_LABELS}, "main_category": r["main_category"] or "",
            "main_category_label": CAT_LABELS.get(r["main_category"], ""), "departments": [x for x in (r["departments"] or "").split(";") if x],
            "explanation": r["explanation"], "method": {"knn+rules": "kNN + правила"}.get(r["method"], r["method"]),
            "confidence": r["confidence"], "needs_review": bool(r["needs_review"]), "review_reasons": det.get("review_reasons") or [],
            "modifiers": mods, "rule_applied": rule or "", "neighbors": nb}


def item_detail(con, item_id: int, refs: dict | None = None) -> dict | None:
    """Подробности строки журнала для раскрытия: оценка, как она получена, сбор. Грузится только по клику."""
    refs = refs or {}
    r = con.execute(_BASE + " WHERE fi.id=?", (item_id,)).fetchone()
    if not r:
        return None
    d = _row(r)
    score_nid = r["dup_of"] or r["news_id"]
    score = _score_block(con, score_nid, refs, 5 if r["relevant"] else 3) if score_nid else None
    news = con.execute("SELECT id,title,text,source,url,published_at,src_count FROM news WHERE id=?", (r["news_id"],)).fetchone() if r["news_id"] else None
    original = None
    if r["dup_of"]:
        o = con.execute("SELECT id,title,source,url,published_at FROM news WHERE id=?", (r["dup_of"],)).fetchone()
        if o:
            original = {**dict(o), "event_url": f"/event/{o['id']}"}
    base = r["dup_of"] or r["news_id"]
    dups = []
    if base:
        dups = [dict(x) for x in con.execute("SELECT source,url,title,published_at FROM news WHERE dup_of=? AND id!=? ORDER BY published_at",
                                             (base, r["news_id"] or 0))]
    reason = STATUS_REASONS.get(r["status"], "")
    if r["status"] == "not_relevant":
        reason = "Система оценила: новость не касается компании. Оценка 0 по всем пунктам." if score else (r["note"] or reason)
    elif r["status"] == "extract_failed" and r["note"]:
        reason = f"Текст статьи не получен: {r['note']}. Оценка не проводилась."
    elif r["note"] and r["status"] not in ("scored",) and not r["note"].startswith("date_from_collect"):
        reason += (" " if reason else "") + r["note"]
    text = ""
    if news and news["text"]:
        text = "\n\n".join([p for p in news["text"].split("\n") if p.strip()][:6])[:2000]
    d.update({
        "reason": reason, "score": score, "original": original, "duplicates": dups, "text": text,
        "event_url": f"/event/{r['news_id']}" if (r["status"] == "scored" and r["news_id"]) else "",
        "src_count": news["src_count"] if news else None,
        "published_note": "дата сбора: источник не указал дату публикации" if d["date_is_collected"] else "",
    })
    return d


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
