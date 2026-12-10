"""Роли сотрудников: Руководство, Аналитик, Вахта. Роль меняет только ПОДАЧУ — порядок новостей, фильтр по умолчанию, блоки главной.
Оценки (уровень 1), индекс (уровень 2), показатели, база и журнал от роли не зависят: приоритет считается на лету и нигде не сохраняется.
Всё, что зависит от роли, — в этом модуле и в config/roles.yaml; остальной код вызывает функции отсюда и не сравнивает роль с именами."""
from datetime import datetime
from functools import lru_cache

import yaml

from . import config, departments

CATS = ["econ", "polit", "social", "tech", "nature"]
STATUS_ORDER = ["danger", "warning", "calm", "good"]        # от худшего к лучшему: плитка «Обстановка» показывает худший статус темы


@lru_cache(maxsize=1)
def load_roles() -> dict:
    """Читает config/roles.yaml и проверяет id служб по справочнику (data/departments.yaml). Неизвестная служба — ValueError."""
    cfg = yaml.safe_load(open(config.ROOT / "config" / "roles.yaml", encoding="utf-8"))
    known = set(departments.ids())

    def check(ids, where):
        bad = [i for i in ids if i not in known]
        if bad:
            raise ValueError(f"roles.yaml: {where}: неизвестные подразделения {bad}")

    for rid, r in cfg["roles"].items():
        check(r["departments"], f"роль {rid}")
        for cond in r["default_filter"].get("any_of", []):
            check(cond.get("departments_any", []), f"фильтр роли {rid}")
    for t in cfg["worker_topics"]:
        check(t["departments"], f"тема {t['id']}")
    if not set(cfg.get("edit_roles") or []) <= set(cfg["roles"]):
        raise ValueError("roles.yaml: edit_roles содержит неизвестную роль")
    if cfg["default_role"] not in cfg["roles"]:
        raise ValueError("roles.yaml: default_role не из списка ролей")
    return cfg


def role_ids() -> list[str]:
    return list(load_roles()["roles"])


def public_roles() -> list[dict]:
    return [{"id": rid, "name": r["name"]} for rid, r in load_roles()["roles"].items()]


def default_role() -> str:
    return load_roles()["default_role"]


def normalize_role(value) -> str:
    """Известная роль → она же; всё остальное → роль по умолчанию."""
    return value if value in load_roles()["roles"] else default_role()


def get_role(request) -> str:
    """?role= → cookie → роль по умолчанию. Неизвестное значение (в адресе или в cookie) → роль по умолчанию. Адрес важнее cookie."""
    cfg = load_roles()
    q = request.query_params.get("role")
    if q in cfg["roles"]:
        return q
    c = request.cookies.get("role")
    return c if c in cfg["roles"] else cfg["default_role"]


def role_from_query(request) -> str | None:
    """Роль, явно заданная в адресе (нужна, чтобы обновить cookie); None, если параметра нет или он неизвестен."""
    q = request.query_params.get("role")
    return q if q in load_roles()["roles"] else None


# ----------------------------------------------------------------------------- время
def parse_ts(published_at: str, end_of_day: bool = False) -> datetime:
    """Дата без времени: по умолчанию полдень (как в индексе), end_of_day — конец дня (чтобы не скрыть свежее предупреждение)."""
    s = str(published_at)
    if len(s) <= 10:
        return datetime.fromisoformat(s + ("T23:59:59" if end_of_day else "T12:00:00"))
    return datetime.fromisoformat(s)


def age_days(item: dict, now: datetime) -> float:
    return max((now - parse_ts(item["published_at"])).total_seconds() / 86400, 0.0)


# ----------------------------------------------------------------------------- признаки новости
def main_department(item: dict) -> str | None:
    """Главная служба новости — первая в списке подразделений (rank 1)."""
    detail = item.get("departments_detail") or []
    if detail:
        return detail[0]["id"]
    names = item.get("departments") or []
    if isinstance(names, str):
        names = [n for n in names.split(";") if n]
    return departments.normalize(names[0]) if names else None


def department_ids(item: dict) -> list[str]:
    detail = item.get("departments_detail") or []
    if detail:
        return [d["id"] for d in detail]
    names = item.get("departments") or []
    if isinstance(names, str):
        names = [n for n in names.split(";") if n]
    return [d for d in (departments.normalize(n) for n in names) if d]


def is_critical(item: dict) -> bool:
    """Критическое событие: правило-маркер (поджог, захват, ограбление, пострадавшие, остановка работ) сработало для новости о компании
    или оно поправило ответ модели. Флаг ставит уровень 1 (rules.analyze); здесь он только читается. Ручная правка флага (critical_override) главнее."""
    if item.get("critical_override") is not None:
        return bool(item["critical_override"])
    r = (item.get("details") or {}).get("rules") or {}
    if r.get("applied") == "critical":
        return True
    return bool(r.get("critical")) and not r.get("gate") and item.get("impact", 0) < 0


# ----------------------------------------------------------------------------- приоритет, фильтр, порядок
def priority(item: dict, role: str, now: datetime) -> float:
    """|impact| × K_cat × K_dept × K_crit × K_sign × 0.5^(возраст / half_life). Нулевое влияние — приоритет 0 (конец ленты, но не скрыта)."""
    cfg = load_roles()
    R = cfg["roles"][normalize_role(role)]
    impact = item.get("impact", 0)
    if not impact:
        return 0.0
    w = R["category_weights"]
    k_cat = 1 + sum(w[c] * item.get("cat_" + c, 0) for c in CATS) / (5 * sum(w.values()))
    main, mine = main_department(item), set(R["departments"])
    k_dept = cfg["dept_main_bonus"] if main in mine else cfg["dept_bonus"] if mine & set(department_ids(item)) else 1.0
    k_crit = cfg["critical_factor"] if is_critical(item) else 1.0
    k_sign = R["positive_factor"] if impact > 0 else 1.0
    return abs(impact) * k_cat * k_dept * k_crit * k_sign * 0.5 ** (age_days(item, now) / R["half_life_days"])


def _cond_ok(item: dict, cond: dict) -> bool:
    for key, val in cond.items():
        if key == "departments_any":
            if not set(department_ids(item)) & set(val):
                return False
        elif key.startswith("cat_") and key.endswith("_min"):
            if item.get(key[:-4], 0) < val:
                return False
        else:
            raise ValueError(f"roles.yaml: неизвестное условие фильтра «{key}»")
    return True


def apply_default_filter(items: list[dict], role: str, now: datetime | None = None) -> list[dict]:
    """Фильтр роли по умолчанию: только касающиеся компании, минимум |impact|, «любое из» условий и окно feed_window_days (если задан now)."""
    R = load_roles()["roles"][normalize_role(role)]
    f = R["default_filter"]
    out = []
    for it in items:
        if f.get("relevant_only") and not it.get("relevant", 1):
            continue
        if abs(it.get("impact", 0)) < f.get("min_abs_impact", 0):
            continue
        if f.get("any_of") and not any(_cond_ok(it, c) for c in f["any_of"]):
            continue
        if now is not None and age_days(it, now) > R["feed_window_days"]:
            continue
        out.append(it)
    return out


def rank(items: list[dict], role: str, now: datetime, all_news: bool = False) -> list[dict]:
    """Фильтр роли (если не all_news) + сортировка по priority, при равенстве свежее выше. Возвращает копии с полями priority, critical
    (и worker_status для роли «Вахта»): исходные оценки не меняются."""
    role = normalize_role(role)
    pool = items if all_news else apply_default_filter(items, role, now)
    out = []
    for it in pool:
        x = dict(it)
        x["priority"] = round(priority(it, role, now), 3)
        x["critical"] = is_critical(it)
        if role == "worker":
            x["worker_status"] = worker_status(it)
        out.append(x)
    out.sort(key=lambda x: (-x["priority"], -parse_ts(x["published_at"]).timestamp()))
    return out


# ----------------------------------------------------------------------------- Руководство
def attention(items: list[dict], role: str, now: datetime) -> list[dict]:
    """«Требует внимания»: за attention.days дней impact ≤ max_impact или критическое событие; порядок по приоритету роли, не больше limit."""
    A = load_roles()["attention"]
    pool = [it for it in items if it.get("relevant", 1) and age_days(it, now) <= A["days"] and (it.get("impact", 0) <= A["max_impact"] or is_critical(it))]
    return rank(pool, role, now, all_news=True)[: A["limit"]]


# ----------------------------------------------------------------------------- Вахта
def worker_status(item: dict) -> str:
    """danger | warning | calm | good. Пороги — config/roles.yaml (worker_status)."""
    T = load_roles()["worker_status"]
    imp = item.get("impact", 0)
    if is_critical(item) or imp <= T["danger_impact"]:
        return "danger"
    if imp <= T["warning_impact"]:
        return "warning"
    if imp >= T["good_impact"]:
        return "good"
    return "calm"


def status_label(status: str) -> str:
    return load_roles()["worker_status"]["labels"][status]


def topic_matches(item: dict, topic: dict | str) -> bool:
    """Новость относится к теме, если затронута любая служба темы ИЛИ выполнено cat_*_min (темы заданы через службы и категории)."""
    if isinstance(topic, str):
        topic = next((t for t in load_roles()["worker_topics"] if t["id"] == topic), None)
        if topic is None:
            return False
    if set(department_ids(item)) & set(topic["departments"]):
        return True
    return any(k.startswith("cat_") and k.endswith("_min") and item.get(k[:-4], 0) >= v for k, v in topic.items())


def recent(items: list[dict], now: datetime, hours: float | None = None) -> list[dict]:
    """Касающиеся компании новости за последние worker_window_hours (дата без времени считается концом дня)."""
    h = hours if hours is not None else load_roles()["worker_window_hours"]
    return [it for it in items if it.get("relevant", 1) and 0 <= (now - parse_ts(it["published_at"], end_of_day=True)).total_seconds() / 3600 <= h]


def worker_topics(items: list[dict], now: datetime) -> list[dict]:
    """Плитки «Обстановка»: по теме — худший статус среди новостей за 48 часов и последняя новость; нет новостей — «Спокойно»."""
    cfg = load_roles()
    pool = recent(items, now)
    tiles = []
    for t in cfg["worker_topics"]:
        hits = [it for it in pool if topic_matches(it, t)]
        if not hits:
            tiles.append({"id": t["id"], "name": t["name"], "status": "calm", "status_label": cfg["texts"]["worker_calm_topic"], "count": 0, "last": None})
            continue
        statuses = [worker_status(it) for it in hits]
        worst = min(statuses, key=STATUS_ORDER.index)
        last = max(hits, key=lambda it: parse_ts(it["published_at"]))
        tiles.append({"id": t["id"], "name": t["name"], "status": worst, "status_label": status_label(worst), "count": len(hits),
                      "last": {"id": last["id"], "title": last["title"], "published_at": last["published_at"], "status": worker_status(last)}})
    return tiles


def worker_warning(items: list[dict], now: datetime) -> dict | None:
    """Плашка-предупреждение: самая серьёзная и свежая новость со статусом «Опасно» за 48 часов; нет таких — None."""
    danger = [it for it in recent(items, now) if worker_status(it) == "danger"]
    if not danger:
        return None
    it = max(danger, key=lambda x: (priority(x, "worker", now), parse_ts(x["published_at"]).timestamp()))
    return {"id": it["id"], "title": it["title"], "published_at": it["published_at"], "impact": it.get("impact", 0), "critical": is_critical(it)}
