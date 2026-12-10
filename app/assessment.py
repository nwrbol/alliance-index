"""Ручная правка оценки: отдельный слой поверх ответа модели.

Ответ модели (таблица scores) и тестовый набор никогда не меняются. Правка лежит в manual_assessments: поле NULL — «не правили, берётся
от модели». Читают оценки ТОЛЬКО через представления v_assessment (оценка) и v_news (заголовок, дата и язык новости): в них для каждого поля
стоит ручное значение, если оно есть, иначе модельное. Напрямую scores читают лишь этот модуль (экран правки) и сравнение качества.

Что здесь: схема (TABLES_SQL, VIEWS_SQL), проверки, сохранение, откат, предпросмотр индекса, история, выгрузка правок, добавление в эталон."""
import csv
import io
import json
import re
from datetime import datetime, timedelta

from . import config, departments as deps, roles

CATS = ["econ", "polit", "social", "tech", "nature"]
TONES = ["positive", "neutral", "negative"]
GROUPS = ["company", "relevant_context", "hard_negative", "easy_negative"]
LANGS = ["ru", "ky", "en"]
EXPLANATION_MAX = 300
TITLE_MAX = 300
# поля, которые можно править (имена — как в API, истории и списке edited_fields)
FIELDS = ["relevant", "tone", "impact", *[f"cat_{c}" for c in CATS], "departments", "explanation", "critical", "group", "title", "published_at", "lang"]
LABELS = {"relevant": "Касается компании", "tone": "Тон", "impact": "Влияние", "departments": "Подразделения", "explanation": "Объяснение",
          "critical": "Критическое событие", "group": "Группа", "title": "Заголовок", "published_at": "Дата публикации", "lang": "Язык",
          **{f"cat_{c}": f"Категория: {n}" for c, n in zip(CATS, ["экономика", "политика", "социальная", "технологическая", "природная"])}}
FORBIDDEN = {"text": "Текст статьи", "url": "Ссылка на источник", "source": "Источник"}   # доказательство, откуда взялась новость
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2})?)?$")

# --------------------------------------------------------------------------- схема
TABLES_SQL = """
CREATE TABLE IF NOT EXISTS manual_assessments(
  item_id INTEGER PRIMARY KEY, url TEXT,
  relevant INTEGER, tone TEXT, impact INTEGER,
  cat_econ INTEGER, cat_polit INTEGER, cat_social INTEGER, cat_tech INTEGER, cat_nature INTEGER,
  main_category TEXT, departments TEXT, departments_detail TEXT, explanation TEXT, critical INTEGER, grp TEXT,
  title TEXT, published_at TEXT, lang TEXT,
  edited_fields TEXT, editor TEXT, reason TEXT, created_at TEXT, updated_at TEXT,
  version INTEGER NOT NULL DEFAULT 0,
  model_changed INTEGER DEFAULT 0, model_changed_at TEXT);
CREATE TABLE IF NOT EXISTS assessment_history(
  id INTEGER PRIMARY KEY AUTOINCREMENT, item_id INTEGER, url TEXT, field TEXT, old_value TEXT, new_value TEXT,
  editor TEXT, reason TEXT, at TEXT, action TEXT);   -- action: edit | revert | to_reference
CREATE INDEX IF NOT EXISTS ix_ah_item ON assessment_history(item_id);
"""

_ALL_SET = " AND ".join(f"m.{c} IS NOT NULL" for c in ("relevant", "tone", "impact", "cat_econ", "cat_polit", "cat_social", "cat_tech", "cat_nature",
                                                         "departments_detail", "explanation", "critical", "grp", "title", "published_at", "lang"))
VIEWS_SQL = f"""
DROP VIEW IF EXISTS v_assessment;
CREATE VIEW v_assessment AS
SELECT s.news_id AS news_id,
  COALESCE(m.relevant, s.relevant) AS relevant, COALESCE(m.impact, s.impact) AS impact, COALESCE(m.tone, s.tone) AS tone,
  COALESCE(m.cat_econ, s.cat_econ) AS cat_econ, COALESCE(m.cat_polit, s.cat_polit) AS cat_polit, COALESCE(m.cat_social, s.cat_social) AS cat_social,
  COALESCE(m.cat_tech, s.cat_tech) AS cat_tech, COALESCE(m.cat_nature, s.cat_nature) AS cat_nature,
  COALESCE(m.main_category, s.main_category) AS main_category, COALESCE(m.departments, s.departments) AS departments,
  COALESCE(m.explanation, s.explanation) AS explanation, s.confidence AS confidence,
  CASE WHEN m.item_id IS NOT NULL THEN 0 ELSE s.needs_review END AS needs_review,   -- человек проверил: «требует проверки» снимается
  s.method AS method, s.scored_at AS scored_at, s.details AS details, s.llm_model AS llm_model, s.llm_build AS llm_build,
  s.llm_latency_ms AS llm_latency_ms, s.llm_raw AS llm_raw, s.prompt_version AS prompt_version, s.llm_status AS llm_status,
  COALESCE(m.departments_detail, s.departments_detail) AS departments_detail,
  m.critical AS critical_override, m.grp AS group_override, m.title AS title_override, m.published_at AS published_override, m.lang AS lang_override,
  CASE WHEN m.item_id IS NULL THEN 'model' WHEN {_ALL_SET} THEN 'manual' ELSE 'mixed' END AS assessment_source,
  m.edited_fields AS edited_fields, m.editor AS edited_by, m.updated_at AS edited_at, m.reason AS edit_reason, COALESCE(m.model_changed, 0) AS model_changed,
  s.relevant AS model_relevant, s.impact AS model_impact, s.tone AS model_tone, s.cat_econ AS model_cat_econ, s.cat_polit AS model_cat_polit,
  s.cat_social AS model_cat_social, s.cat_tech AS model_cat_tech, s.cat_nature AS model_cat_nature, s.departments AS model_departments,
  s.explanation AS model_explanation
FROM scores s LEFT JOIN manual_assessments m ON m.item_id = s.news_id;
DROP VIEW IF EXISTS v_news;
CREATE VIEW v_news AS
SELECT n.id AS id, n.source AS source, n.url AS url, COALESCE(m.title, n.title) AS title, n.text AS text, COALESCE(m.lang, n.lang) AS lang,
  COALESCE(m.published_at, n.published_at) AS published_at, n.collected_at AS collected_at, n.dup_of AS dup_of, n.src_count AS src_count,
  n.is_demo AS is_demo, n.score_status AS score_status, n.attempts AS attempts, n.queue_error AS queue_error, n.queued_at AS queued_at,
  n.emergency AS emergency
FROM news n LEFT JOIN manual_assessments m ON m.item_id = n.id;
"""


class AssessmentError(Exception):
    """status: 404 | 403 | 409 | 422; errors — по полю → понятный текст."""

    def __init__(self, status: int, message: str, errors: dict | None = None):
        super().__init__(message)
        self.status, self.message, self.errors = status, message, errors or {}


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def edit_roles() -> list[str]:
    return list(roles.load_roles().get("edit_roles") or [])


def can_edit_role(role: str) -> bool:
    return role in edit_roles()


# --------------------------------------------------------------------------- чтение слоёв
def _model_group(title: str, text: str, relevant: int) -> str:
    """Ответ модели группы не содержит; по умолчанию группа выводится правилами (упомянута компания → company)."""
    if not relevant:
        return "hard_negative"
    from . import rules
    info = rules.analyze(title or "", text or "")
    return "company" if (info["company"] or info["sites"]) else "relevant_context"


def model_layer(con, item_id: int) -> dict | None:
    """Ответ модели как есть (таблица scores) + данные материала. None — оценки модели ещё нет."""
    r = con.execute("SELECT n.id, n.title, n.text, n.source, n.url, n.lang, n.published_at, n.is_demo, n.dup_of, s.* FROM news n "
                    "JOIN scores s ON s.news_id=n.id WHERE n.id=?", (item_id,)).fetchone()
    if not r:
        return None
    det = json.loads(r["details"]) if r["details"] else {}
    detail = deps.parse_detail(r["departments_detail"], r["departments"] or "")
    out = {"relevant": int(r["relevant"] or 0), "tone": r["tone"] or "neutral", "impact": int(r["impact"] or 0),
           **{f"cat_{c}": int(r[f"cat_{c}"] or 0) for c in CATS},
           "departments": [{"id": d["id"], "reason": d.get("reason", "")} for d in detail] if r["relevant"] else [],
           "explanation": r["explanation"] or "", "title": r["title"], "published_at": r["published_at"], "lang": r["lang"] or "ru"}
    out["critical"] = bool(r["relevant"]) and roles.is_critical({"details": det, "impact": out["impact"]})
    out["group"] = _model_group(r["title"], r["text"], out["relevant"])
    return out


def _manual_row(con, item_id: int):
    return con.execute("SELECT * FROM manual_assessments WHERE item_id=?", (item_id,)).fetchone()


def manual_layer(con, item_id: int) -> dict | None:
    """Только исправленные поля (остальные — не ключи). None — ручной правки нет."""
    m = _manual_row(con, item_id)
    if not m:
        return None
    out = {}
    for f in FIELDS:
        col = {"departments": "departments_detail", "group": "grp"}.get(f, f)
        if m[col] is None:
            continue
        if f == "departments":
            out[f] = [{"id": d["id"], "reason": d.get("reason", "")} for d in deps.parse_detail(m[col])]
        elif f in ("relevant", "critical"):
            out[f] = bool(m[col]) if f == "critical" else int(m[col])
        else:
            out[f] = m[col]
    return out


def _overlay(model: dict, manual: dict | None) -> dict:
    return {**model, **(manual or {})}


def get_effective(con, item_id: int) -> dict | None:
    """Итоговая оценка: ручное значение, если есть, иначе модельное. Плюс source (model | manual | mixed) и edited_fields."""
    model = model_layer(con, item_id)
    if model is None:
        return None
    manual = manual_layer(con, item_id)
    eff = _overlay(model, manual)
    m = _manual_row(con, item_id)
    v = con.execute("SELECT assessment_source FROM v_assessment WHERE news_id=?", (item_id,)).fetchone()
    eff["source"] = v["assessment_source"] if v else "model"
    eff["edited_fields"] = json.loads(m["edited_fields"]) if m and m["edited_fields"] else []
    eff["edited_by"], eff["edited_at"] = (m["editor"], m["updated_at"]) if m else (None, None)
    return eff


def effective_query(columns: str = "*", where: str = "1=1") -> str:
    """SQL «итоговые оценки + данные материала» для модулей, которым нужен свой запрос: всегда через представления."""
    return f"SELECT {columns} FROM v_news n JOIN v_assessment s ON s.news_id=n.id WHERE {where}"


def version(con, item_id: int) -> int:
    """Токен одновременной правки: номер последней записи истории по новости (0 — правок не было). Растёт при любой правке и откате."""
    return con.execute("SELECT COALESCE(MAX(id),0) FROM assessment_history WHERE item_id=?", (item_id,)).fetchone()[0]


def history(con, item_id: int) -> list[dict]:
    return [dict(r) for r in con.execute("SELECT id, field, old_value, new_value, editor, reason, at, action FROM assessment_history "
                                         "WHERE item_id=? ORDER BY id DESC", (item_id,))]


def get_assessment(con, item_id: int) -> dict:
    """Всё для экрана правки: модельная, ручная и итоговая оценки, version, история, данные материала."""
    model = model_layer(con, item_id)
    if model is None:
        raise AssessmentError(404, "Новость не найдена или ещё не оценена моделью")
    n = con.execute("SELECT id, source, url, text, collected_at, is_demo, dup_of, src_count, title, published_at, lang FROM news WHERE id=?", (item_id,)).fetchone()
    m = _manual_row(con, item_id)
    eff = get_effective(con, item_id)
    return {"item_id": item_id, "model": model, "manual": manual_layer(con, item_id), "effective": eff, "version": version(con, item_id),
            "material": {"id": n["id"], "source": n["source"], "url": n["url"], "text": n["text"], "collected_at": n["collected_at"],
                         "is_demo": n["is_demo"], "dup_of": n["dup_of"], "src_count": n["src_count"], "title": eff["title"], "published_at": eff["published_at"],
                         "lang": eff["lang"], "model_title": n["title"], "model_published_at": n["published_at"], "model_lang": n["lang"]},
            "edit": ({"editor": m["editor"], "reason": m["reason"], "created_at": m["created_at"], "updated_at": m["updated_at"],
                      "model_changed": bool(m["model_changed"]), "model_changed_at": m["model_changed_at"]} if m else None),
            "history": history(con, item_id)}


# --------------------------------------------------------------------------- проверки
def _int(v, lo, hi, name, errors):
    if isinstance(v, bool) or not (isinstance(v, int) or (isinstance(v, float) and v == int(v)) or (isinstance(v, str) and re.fullmatch(r"-?\d+", v.strip()))):
        errors[name] = "нужно целое число"
        return None
    v = int(v)
    if not lo <= v <= hi:
        errors[name] = f"значение вне диапазона {lo}…{hi}"
        return None
    return v


def _flag(v) -> int | None:
    if isinstance(v, bool):
        return int(v)
    if v in (0, 1, "0", "1", "true", "false", "да", "нет"):
        return 1 if v in (1, "1", "true", "да") else 0
    return None


def parse_payload(payload: dict, current: dict) -> tuple[dict, dict]:
    """Поля из запроса → значения (только присланные). Возвращает (значения, ошибки по полям)."""
    errors, out = {}, {}
    for k in payload:
        if k in FORBIDDEN:
            errors[k] = f"{FORBIDDEN[k]} править нельзя: это доказательство, откуда взялась новость"
    cats = payload.get("cats") if isinstance(payload.get("cats"), dict) else {}
    src = {**{f"cat_{c}": cats[c] for c in cats if c in CATS}, **payload}
    if "relevant" in src:
        f = _flag(src["relevant"])
        if f is None:
            errors["relevant"] = "нужно да или нет"
        else:
            out["relevant"] = f
    if "tone" in src:
        if src["tone"] in TONES:
            out["tone"] = src["tone"]
        else:
            errors["tone"] = "тон: positive, neutral или negative"
    if "impact" in src:
        v = _int(src["impact"], -5, 5, "impact", errors)
        if v is not None:
            out["impact"] = v
    for c in CATS:
        if f"cat_{c}" in src:
            v = _int(src[f"cat_{c}"], 0, 5, f"cat_{c}", errors)
            if v is not None:
                out[f"cat_{c}"] = v
    if "departments" in src:
        items = src["departments"]
        if not isinstance(items, list):
            errors["departments"] = "нужен список служб"
        else:
            res, seen = [], set()
            for i, it in enumerate(items):
                dep = deps.normalize(it.get("id", "")) if isinstance(it, dict) else None
                if not dep:
                    errors["departments"] = f"служба «{it.get('id', '') if isinstance(it, dict) else it}» не из справочника"
                    break
                if dep in seen:
                    errors["departments"] = f"служба «{deps.name(dep)}» указана дважды"
                    break
                seen.add(dep)
                reason = " ".join(str(it.get("reason", "")).split())
                if not deps.REASON_MIN <= len(reason) <= deps.REASON_MAX:
                    errors["departments"] = f"обоснование службы «{deps.name(dep)}»: от {deps.REASON_MIN} до {deps.REASON_MAX} символов"
                    break
                res.append({"id": dep, "reason": reason})
            else:
                out["departments"] = res
    if "explanation" in src:
        e = " ".join(str(src["explanation"] or "").split())
        if len(e) > EXPLANATION_MAX:
            errors["explanation"] = f"объяснение длиннее {EXPLANATION_MAX} символов"
        else:
            out["explanation"] = e
    if "critical" in src:
        f = _flag(src["critical"])
        if f is None:
            errors["critical"] = "нужно да или нет"
        else:
            out["critical"] = bool(f)
    if "group" in src:
        if src["group"] in GROUPS:
            out["group"] = src["group"]
        else:
            errors["group"] = "группа: " + ", ".join(GROUPS)
    if "title" in src:
        t = " ".join(str(src["title"] or "").split())
        if not t or len(t) > TITLE_MAX:
            errors["title"] = f"заголовок: от 1 до {TITLE_MAX} символов"
        else:
            out["title"] = t
    if "published_at" in src:
        p = str(src["published_at"] or "").strip().replace(" ", "T")
        try:
            if not _DATE.match(p):
                raise ValueError
            datetime.fromisoformat(p)
            out["published_at"] = p
        except ValueError:
            errors["published_at"] = "дата: ГГГГ-ММ-ДД или ГГГГ-ММ-ДДTЧЧ:ММ"
    if "lang" in src:
        if src["lang"] in LANGS:
            out["lang"] = src["lang"]
        else:
            errors["lang"] = "язык: ru, ky или en"
    return out, errors


def finalize_state(state: dict) -> tuple[dict, dict, list, list]:
    """Итоговое состояние → проверка правил (те же, что для ответа модели). Возвращает (состояние, ошибки, предупреждения, что обнулено)."""
    errors, warnings, normalized = {}, [], []
    s = dict(state)
    if not s["relevant"]:   # «не касается»: влияние 0, категории 0, служб нет, тон нейтрально
        for k, zero in (("impact", 0), ("tone", "neutral"), ("departments", []), ("critical", False), *[(f"cat_{c}", 0) for c in CATS]):
            if s[k] != zero:
                normalized.append(k)
                s[k] = zero
        if s["group"] in ("company", "relevant_context"):
            normalized.append("group")
            s["group"] = "hard_negative"
        if not s["explanation"]:
            s["explanation"] = "Не касается компании."
        return s, errors, warnings, normalized
    if s["group"] in ("hard_negative", "easy_negative"):
        errors["group"] = "для новости, которая касается компании, группа — company или relevant_context"
    if not 1 <= len(s["departments"]) <= deps.max_departments():
        errors["departments"] = f"нужна хотя бы одна служба (не больше {deps.max_departments()})"
    if not s["explanation"]:
        errors["explanation"] = "для новости, которая касается компании, нужно объяснение"
    want = "positive" if s["impact"] > 0 else "negative" if s["impact"] < 0 else "neutral"
    if s["tone"] != want:
        warnings.append(f"Тон «{s['tone']}» расходится со знаком влияния ({s['impact']:+d}). Сохранить можно.")
    if s["impact"] != 0 and max(s[f"cat_{c}"] for c in CATS) == 0:
        warnings.append("Влияние не нулевое, но все категории равны 0.")
    return s, errors, warnings, normalized


def _plan(con, item_id: int, payload: dict) -> dict:
    """Применяет присланные поля к текущей итоговой оценке, проверяет и считает, что в итоге отличается от ответа модели."""
    model = model_layer(con, item_id)
    if model is None:
        raise AssessmentError(404, "Новость не найдена или ещё не оценена моделью")
    cur = _overlay(model, manual_layer(con, item_id))
    vals, errors = parse_payload(payload, cur)
    if errors:
        raise AssessmentError(422, "Оценка не сохранена: " + "; ".join(f"{LABELS.get(k, k)} — {v}" for k, v in errors.items()), errors)
    state, errors, warnings, normalized = finalize_state({**cur, **vals})
    if errors:
        raise AssessmentError(422, "Оценка не сохранена: " + "; ".join(f"{LABELS.get(k, k)} — {v}" for k, v in errors.items()), errors)
    # ручным становится поле, которое уже было исправлено, которое прислали в запросе или которое теперь отличается от модели
    # (форма присылает только изменённые поля, поэтому «подсвечены» именно они); остальные берутся от модели
    sent = {("departments" if k == "departments" else k) for k in vals}
    pins = set(manual_layer(con, item_id) or {}) | sent | {f for f in FIELDS if _norm(f, state[f]) != _norm(f, model[f])}
    diff = {f: state[f] for f in FIELDS if f in pins}
    return {"model": model, "current": cur, "state": state, "diff": diff, "warnings": warnings, "normalized": normalized}


def _norm(field: str, v):
    if field == "departments":
        return [(d["id"], d["reason"]) for d in v]
    return v


def _ser(v) -> str:
    if v is None:
        return ""
    if isinstance(v, (list, dict)):
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, bool):
        return "да" if v else "нет"
    return str(v)


def _columns(diff: dict, state: dict) -> dict:
    """Поля правки → столбцы manual_assessments (производные main_category и departments пересчитываются)."""
    from .llm_core import main_category
    cols = {}
    for f, v in diff.items():
        if f == "departments":
            continue
        cols["grp" if f == "group" else f] = int(v) if f in ("relevant", "critical") else v
    if "departments" in diff or "relevant" in diff:
        detail = deps.finalize([{"id": d["id"], "reason": d["reason"], "source": "manual"} for d in state["departments"]]) if state["relevant"] else []
        cols["departments_detail"] = json.dumps(detail, ensure_ascii=False)
        cols["departments"] = deps.legacy(detail)
    if any(k in diff for k in ("relevant", *[f"cat_{c}" for c in CATS])):
        cols["main_category"] = main_category({c: state[f"cat_{c}"] for c in CATS}) if state["relevant"] else ""
    return cols


# --------------------------------------------------------------------------- сохранение, откат
def _check_who(editor: str, reason: str) -> dict:
    errors = {}
    if not (editor or "").strip():
        errors["editor"] = "укажите, кто правит"
    if not (reason or "").strip():
        errors["reason"] = "укажите причину правки"
    return errors


def _check_version(con, item_id: int, ver):
    cur = version(con, item_id)
    if ver is None or int(ver) != cur:
        last = con.execute("SELECT editor, at FROM assessment_history WHERE item_id=? ORDER BY id DESC LIMIT 1", (item_id,)).fetchone()
        who = f"{last['editor']} в {last['at'][11:16]}" if last else "кто-то другой"
        raise AssessmentError(409, f"Оценку уже изменил {who} — обновите страницу")


def _index_day_span(*dates) -> tuple[str, str]:
    days = [d[:10] for d in dates if d]
    win = config.load()["index"]["window_days"]
    return min(days), (datetime.fromisoformat(max(days)) + timedelta(days=win)).date().isoformat()


def recompute_index(con, dates, today: str) -> float:
    """Индекс за даты, на которые влияет новость (от даты новости до конца окна затухания), и на «сегодня». Та же функция, что везде: index.compute."""
    from . import index
    lo, hi = _index_day_span(*dates)
    hi = min(hi, today[:10])
    days = {r[0][:10] for r in con.execute("SELECT ts FROM index_history WHERE substr(ts,1,10)>=? AND substr(ts,1,10)<=?", (lo, hi))}
    days.add(today[:10])
    for d in sorted(days):
        index.save(con, index.compute(con, d))
    return index.compute(con, today[:10])["value"]


def save(con, item_id: int, payload: dict, editor: str, reason: str, ver, today: str) -> dict:
    """Сохраняет правку. Ответ: новая итоговая оценка, индекс до/после, предупреждения. Ошибки — AssessmentError (422 / 409 / 404)."""
    who = _check_who(editor, reason)
    if who:
        raise AssessmentError(422, "Оценка не сохранена: " + "; ".join(who.values()), who)
    _check_version(con, item_id, ver)
    plan = _plan(con, item_id, payload)
    prev = plan["current"]
    changed = [f for f in FIELDS if _norm(f, plan["state"][f]) != _norm(f, prev[f])]
    if not changed:
        raise AssessmentError(422, "Ничего не изменено", {"_": "значения совпадают с текущей оценкой"})
    from . import index
    before = index.compute(con, today[:10])["value"]
    editor, reason, at = editor.strip(), reason.strip(), now_iso()
    old = _manual_row(con, item_id)
    n = con.execute("SELECT url, published_at FROM news WHERE id=?", (item_id,)).fetchone()
    old_pub = prev["published_at"]
    cols = _columns(plan["diff"], plan["state"])
    con.execute("DELETE FROM manual_assessments WHERE item_id=?", (item_id,))
    if plan["diff"]:
        names = list(cols)
        con.execute(f"INSERT INTO manual_assessments(item_id, url, {', '.join(names)}, edited_fields, editor, reason, created_at, updated_at, version) "
                    f"VALUES(?,?,{','.join('?' * len(names))},?,?,?,?,?,?)",
                    [item_id, n["url"], *[cols[k] for k in names], json.dumps(list(plan["diff"]), ensure_ascii=False), editor, reason,
                     old["created_at"] if old else at, at, 0])
    for f in changed:
        con.execute("INSERT INTO assessment_history(item_id,url,field,old_value,new_value,editor,reason,at,action) VALUES(?,?,?,?,?,?,?,?,'edit')",
                    (item_id, n["url"], f, _ser(prev[f]), _ser(plan["state"][f]), editor, reason, at))
    new_ver = version(con, item_id)
    con.execute("UPDATE manual_assessments SET version=? WHERE item_id=?", (new_ver, item_id))
    after = recompute_index(con, [old_pub, plan["state"]["published_at"], n["published_at"]], today)
    return {"effective": get_effective(con, item_id), "version": new_ver, "changed": changed, "warnings": plan["warnings"],
            "normalized": plan["normalized"], "index": {"before": before, "after": after, "date": today[:10]}}


def revert(con, item_id: int, editor: str, reason: str, ver, today: str) -> dict:
    """Возвращает оценку модели: ручной слой удаляется, в истории по каждому полю запись revert."""
    who = _check_who(editor, reason)
    if who:
        raise AssessmentError(422, "Правка не отменена: " + "; ".join(who.values()), who)
    m = _manual_row(con, item_id)
    if not m:
        raise AssessmentError(422, "Ручной правки нет: оценка и так от модели", {"_": "нет ручной правки"})
    if ver is not None:
        _check_version(con, item_id, ver)
    model, manual = model_layer(con, item_id), manual_layer(con, item_id)
    from . import index
    before = index.compute(con, today[:10])["value"]
    at, editor, reason = now_iso(), editor.strip(), reason.strip()
    cur_pub = _overlay(model, manual)["published_at"]
    for f, v in (manual or {}).items():
        con.execute("INSERT INTO assessment_history(item_id,url,field,old_value,new_value,editor,reason,at,action) VALUES(?,?,?,?,?,?,?,?,'revert')",
                    (item_id, m["url"], f, _ser(v), _ser(model[f]), editor, reason, at))
    con.execute("DELETE FROM manual_assessments WHERE item_id=?", (item_id,))
    after = recompute_index(con, [cur_pub, model["published_at"]], today)
    return {"effective": get_effective(con, item_id), "version": version(con, item_id), "index": {"before": before, "after": after, "date": today[:10]}}


def preview(con, item_id: int, payload: dict, today: str) -> dict:
    """Пробный расчёт той же функцией index.compute: правка применяется внутри транзакции и откатывается, в базу ничего не попадает."""
    from . import index
    plan = _plan(con, item_id, payload)
    before = index.compute(con, today[:10])["value"]
    cols = _columns(plan["diff"], plan["state"])
    n = con.execute("SELECT url FROM news WHERE id=?", (item_id,)).fetchone()
    try:
        con.execute("DELETE FROM manual_assessments WHERE item_id=?", (item_id,))
        if plan["diff"]:
            names = list(cols)
            con.execute(f"INSERT INTO manual_assessments(item_id, url, {', '.join(names)}) VALUES(?,?,{','.join('?' * len(names))})",
                        [item_id, n["url"], *[cols[k] for k in names]])
        after = index.compute(con, today[:10])["value"]
    finally:
        con.rollback()
    return {"index": {"before": before, "after": after, "date": today[:10]}, "warnings": plan["warnings"], "normalized": plan["normalized"],
            "changed_fields": list(plan["diff"]), "effective": plan["state"]}


# --------------------------------------------------------------------------- повторная оценка моделью
_MODEL_KEYS = ("relevant", "impact", "tone", "cat_econ", "cat_polit", "cat_social", "cat_tech", "cat_nature")


def snapshot(row) -> dict:
    """Ответ модели для сравнения: числа, тон и службы с обоснованиями."""
    return {**{k: row[k] for k in _MODEL_KEYS},
            "deps": [(d["id"], d.get("reason", "")) for d in deps.parse_detail(row["departments_detail"], row["departments"] or "")]}


def on_model_rescore(con, news_id: int, old: dict | None, new_row) -> None:
    """Модель переоценила новость: ручная правка остаётся; если ответ изменился — у новости пометка «Модель изменила оценку после ручной правки»."""
    if old is None or not _manual_row(con, news_id):
        return
    if old != snapshot(new_row):
        con.execute("UPDATE manual_assessments SET model_changed=1, model_changed_at=? WHERE item_id=?", (now_iso(), news_id))


def relink(con) -> int:
    """После перезагрузки демо номера новостей новые: правки и история привязываются к новостям по ссылке (url)."""
    n = 0
    for table in ("manual_assessments", "assessment_history"):
        col = "item_id"
        for r in con.execute(f"SELECT DISTINCT {col}, url FROM {table} WHERE {col} NOT IN (SELECT id FROM news) AND url IS NOT NULL").fetchall():
            nid = con.execute("SELECT id FROM news WHERE url=?", (r["url"],)).fetchone()
            if nid and table == "manual_assessments" and con.execute("SELECT 1 FROM manual_assessments WHERE item_id=?", (nid["id"],)).fetchone():
                continue
            if nid:
                con.execute(f"UPDATE {table} SET {col}=? WHERE {col}=?", (nid["id"], r[col]))
                n += 1
    return n


# --------------------------------------------------------------------------- выгрузка и статистика
CORRECTION_COLUMNS = ["news_id", "url", "title", "published_at", "edited_fields", "editor", "reason", "edited_at", "model_changed",
                      "model_relevant", "model_tone", "model_impact", "model_cats", "model_departments", "model_explanation", "model_critical", "model_group",
                      "manual_relevant", "manual_tone", "manual_impact", "manual_cats", "manual_departments", "manual_explanation", "manual_critical", "manual_group"]


def corrections_csv(con) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(CORRECTION_COLUMNS)
    for r in con.execute("SELECT item_id, edited_fields, editor, reason, updated_at, model_changed FROM manual_assessments ORDER BY updated_at DESC"):
        a = get_assessment(con, r["item_id"])
        mo, ef = a["model"], a["effective"]
        cats = lambda d: " ".join(f"{c}={d[f'cat_{c}']}" for c in CATS)
        dn = lambda d: " | ".join(f"{deps.name(x['id'])}: {x['reason']}" for x in d["departments"])
        w.writerow([r["item_id"], a["material"]["url"], ef["title"], ef["published_at"], ";".join(json.loads(r["edited_fields"] or "[]")), r["editor"], r["reason"],
                    r["updated_at"], r["model_changed"], mo["relevant"], mo["tone"], mo["impact"], cats(mo), dn(mo), mo["explanation"], int(mo["critical"]), mo["group"],
                    ef["relevant"], ef["tone"], ef["impact"], cats(ef), dn(ef), ef["explanation"], int(ef["critical"]), ef["group"]])
    return "﻿" + buf.getvalue()


def stats(con) -> dict:
    """Блок «Ручные правки» для страницы качества: сколько исправлено, какие поля, средняя разница влияния, какие службы добавляют и убирают."""
    total = con.execute("SELECT COUNT(*) FROM v_news n JOIN v_assessment s ON s.news_id=n.id WHERE n.dup_of IS NULL").fetchone()[0]
    ids = [r[0] for r in con.execute("SELECT item_id FROM manual_assessments")]
    fields, added, removed, diffs, moved = {}, {}, {}, [], 0
    for i in ids:
        mo, ef = model_layer(con, i), get_effective(con, i)
        if mo is None:
            continue
        for f in ef["edited_fields"]:
            fields[f] = fields.get(f, 0) + 1
        diffs.append(ef["impact"] - mo["impact"])
        moved += 1 if abs(ef["impact"] - mo["impact"]) > 0 else 0
        a, b = {d["id"] for d in mo["departments"]}, {d["id"] for d in ef["departments"]}
        for d in b - a:
            added[d] = added.get(d, 0) + 1
        for d in a - b:
            removed[d] = removed.get(d, 0) + 1
    top = lambda d: [{"id": k, "name": deps.name(k), "count": v} for k, v in sorted(d.items(), key=lambda t: -t[1])]
    return {"total": total, "edited": len(ids), "share": (len(ids) / total) if total else 0.0,
            "fields": [{"field": k, "label": LABELS.get(k, k), "count": v} for k, v in sorted(fields.items(), key=lambda t: -t[1])],
            "impact_changed": moved, "mean_impact_diff": (sum(diffs) / len(diffs)) if diffs else 0.0,
            "mean_abs_impact_diff": (sum(abs(x) for x in diffs) / len(diffs)) if diffs else 0.0, "departments_added": top(added),
            "departments_removed": top(removed), "to_reference": con.execute("SELECT COUNT(*) FROM assessment_history WHERE action='to_reference'").fetchone()[0]}


# --------------------------------------------------------------------------- добавление в эталон
def _similar(a: str, b: str) -> float:
    from . import dedup
    return dedup.title_ratio(a, b)


def _rows(path) -> list[dict]:
    csv.field_size_limit(10**9)
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def to_reference(con, item_id: int, editor: str, scorer=None) -> dict:
    """Копирует новость с ручной оценкой в data/reference.csv (labeled_by = manual:<имя>), пересобирает BM25. test.csv не трогается никогда;
    новость, совпадающая с тестовой (ссылка или похожий заголовок) или уже лежащая в эталоне, не добавляется."""
    if not (editor or "").strip():
        raise AssessmentError(422, "Укажите, кто добавляет в эталон", {"editor": "укажите, кто правит"})
    m = _manual_row(con, item_id)
    if not m:
        raise AssessmentError(422, "В эталон добавляют только новости с ручной оценкой: сначала исправьте оценку", {"_": "нет ручной оценки"})
    a = get_assessment(con, item_id)
    ef, mat = a["effective"], a["material"]
    from .preprocess import norm_url
    url, ratio = norm_url(mat["url"] or ""), config.load()["dedup"]["title_ratio"]
    for key, name in (("test", "тестовым набором (test.csv)"), ("reference", "эталоном (reference.csv)")):
        for r in _rows(config.path(key)):
            same_url = url and norm_url(r["url"]) == url
            sim = _similar(ef["title"], r["title"])
            if same_url or sim >= ratio:
                why = "та же ссылка" if same_url else f"заголовок похож на «{r['title'][:80]}» ({sim:.0f} %)"
                raise AssessmentError(409 if key == "test" else 422,
                                      f"Новость совпадает с {name}: {why}. Не добавлена: " +
                                      ("иначе метрики качества станут нечестными." if key == "test" else "она уже есть в эталоне."),
                                      {"_": "совпадает с " + ("тестовым набором" if key == "test" else "эталоном")})
    path = config.path("reference")
    with open(path, encoding="utf-8", newline="") as f:
        header = next(csv.reader(f))
    existing = {r["id"] for r in _rows(path)}
    rid = f"manual_{item_id}"
    while rid in existing:
        rid += "_"
    detail = deps.finalize([{"id": d["id"], "reason": d["reason"], "source": "manual"} for d in ef["departments"]]) if ef["relevant"] else []
    row = {"id": rid, "date": ef["published_at"][:10], "source": mat["source"], "url": mat["url"], "title": ef["title"], "text": mat["text"], "lang": ef["lang"],
           "group": ef["group"], "split": "reference", "relevant": ef["relevant"], "impact": ef["impact"], "tone": ef["tone"],
           **{f"cat_{c}": ef[f"cat_{c}"] for c in CATS}, "departments": deps.legacy(detail),
           "departments_detail": json.dumps([{"id": d["id"], "reason": d["reason"]} for d in detail], ensure_ascii=False),
           "explanation": ef["explanation"], "labeled_by": f"manual:{editor.strip()}", "confidence": "manual", "notes": m["reason"] or "", "duplicates": ""}
    text = open(path, "rb").read()
    with open(path, "a", encoding="utf-8", newline="") as f:
        if text and not text.endswith(b"\n"):
            f.write("\n")
        csv.DictWriter(f, fieldnames=header, extrasaction="ignore", lineterminator="\n").writerow(row)
    if scorer is not None:
        from .llm_core import load_reference
        from . import llm_prompt
        scorer.ref = load_reference()
        scorer.core = llm_prompt.load_core_examples(scorer.ref.rows)
    at = now_iso()
    con.execute("INSERT INTO assessment_history(item_id,url,field,old_value,new_value,editor,reason,at,action) VALUES(?,?,?,?,?,?,?,?,'to_reference')",
                (item_id, m["url"], "reference", "", rid, editor.strip(), "добавлено в эталон", at))
    return {"reference_id": rid, "version": version(con, item_id)}
