// Общие помощники: запросы к /api, форматирование, цвета из CSS-переменных (в JS нет собственных цветов).
async function api(path, opts) {
  const r = await fetch(path, opts);
  if (!r.ok) {
    let msg = r.statusText;
    try { const j = await r.json(); msg = j.detail || msg; } catch (e) {}
    throw new Error(msg);
  }
  return r.json();
}
function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }
function cssVar(name) { return getComputedStyle(document.documentElement).getPropertyValue(name).trim(); }
function signed(v, d = 0) { const n = Number(v); return (n > 0 ? "+" : n < 0 ? "−" : "") + Math.abs(n).toFixed(d); }
function signClass(v) { return v > 0 ? "pos" : v < 0 ? "neg" : "zero"; }
function zoneName(z) { return { good: "Благоприятно", neutral: "Нейтрально", warn: "Внимание", bad: "Риск" }[z] || z; }
function severity(impact) {
  const a = Math.abs(impact);
  if (a >= APP.marker) return impact < 0 ? "sev-high" : "opp-high";
  if (a >= APP.markerMid) return impact < 0 ? "sev-mid" : "";
  return "";
}
const CATS = ["econ", "polit", "social", "tech", "nature"];
function catBars(ev) {
  return '<div class="cats">' + CATS.map(c => {
    const v = ev["cat_" + c] || 0;
    return `<span>${esc(APP.catLabels[c])}</span><div class="bar"><i style="width:${v * 20}%; background:${cssVar("--cat-" + c)}"></i></div><b>${v}</b>`;
  }).join("") + "</div>";
}
// Примеры из эталона, которые видела модель (подбор BM25): заголовок, оценка команды, BM25-балл.
function examplesTable(ns) {
  if (!ns || !ns.length) return '<p class="muted small">Примеров из эталона не было.</p>';
  return '<table><tr><th>BM25</th><th>Пример из эталона</th><th>Оценка команды</th></tr>' + ns.map(n =>
    `<tr><td>${n.source === "core" ? '<span class="muted small" title="постоянный набор: подходящих по словам примеров не хватило">набор</span>' : Number(n.bm25).toFixed(1)}</td><td>${n.url ? `<a href="${esc(n.url)}" target="_blank" rel="noopener">${esc(n.title)}</a>` : esc(n.title)}<div class="muted small">${esc(n.date || "")}</div></td><td class="${signClass(n.impact)}">${n.impact == null ? "" : (n.relevant === 0 ? "0 · не касается" : signed(n.impact))}</td></tr>`).join("") + "</table>";
}
function plural(n, f) { const a = Math.abs(n) % 100, b = a % 10; return a > 10 && a < 20 ? f[2] : b > 1 && b < 5 ? f[1] : b === 1 ? f[0] : f[2]; }
// Подразделения: метки (главное первым) и блок «Затронутые подразделения» с обоснованием под каждой; служба из правила помечена «правило»
function deptTags(list, max) {
  list = list || [];
  const shown = max ? list.slice(0, max) : list;
  const more = max && list.length > max ? ` <span class="muted small">ещё ${list.length - max}</span>` : "";
  return shown.map((d, i) => `<span class="tag" title="${esc(d.reason || "")}">${i === 0 ? "<b>" : ""}${esc(d.name)}${i === 0 ? "</b>" : ""}</span>`).join("") + more || '<span class="muted small">не определены</span>';
}
function deptBlock(list) {
  list = list || [];
  if (!list.length) return '<h3>Затронутые подразделения</h3><p class="muted small">Не определены.</p>';
  return '<h3>Затронутые подразделения</h3><ul class="small">' + list.map((d, i) =>
    `<li><span class="tag">${i === 0 ? "<b>" : ""}${esc(d.name)}${i === 0 ? "</b>" : ""}</span>${d.source === "rule" ? ' <span class="chip demo" title="службу добавило правило, модель её не назвала">правило</span>' : ""}${d.news_count > 1 ? ` <span class="muted">· в ${d.news_count} новостях</span>` : ""}<div class="muted">${esc(d.reason || "обоснование не сохранено (оценка прежней версии)")}</div></li>`).join("") + "</ul>";
}
function reviewChip(ev) { return ev.needs_review ? '<span class="chip review" title="Низкая уверенность: стоит проверить вручную">проверить</span>' : ""; }

// Баннеры «нет связи» и состояния очереди оценки.
function fmtTime(t) { return t ? String(t).replace("T", " ").slice(0, 16) : "—"; }
let fastPoll = null;
async function loadStatus() {
  try {
    const s = await api("/api/status");
    const b = document.getElementById("offline-banner");
    if (b) {
      b.hidden = !s.offline;
      if (s.offline) b.textContent = `Нет связи с источниками, показаны последние сохранённые данные от ${fmtTime(s.last_success)}.`;
    }
    // очередь оценки: модель недоступна / ошибки модели
    const q = document.getElementById("queue-banner");
    if (q) {
      const parts = [];
      const dl = s.model_download;
      if (dl && dl.state !== "error" && !dl.stale) {
        const gb = v => (v / 1e9).toFixed(1);
        parts.push(dl.state === "verifying" ? `Проверяю загруженную модель (${dl.label || ""})…`
          : `${dl.stage === "server" ? "Загружается сервер модели" : "Модель загружается"}: ${Math.round(dl.percent || 0)}%${dl.total ? ` (${gb(dl.done)} из ${gb(dl.total)} ГБ)` : ""}. Пока сайт работает в демо-режиме.`);
      } else if (dl && (dl.state === "error" || dl.stale)) {
        parts.push(`Загрузка модели прервана${dl.error ? ": " + dl.error : ""}. Запустите python run.py ещё раз — загрузка продолжится.`);
      } else if (s.model_available === false) parts.push(`Модель оценки недоступна, новые новости ждут в очереди.`);
      if (s.model_errors > 0) parts.push(`Ошибок модели: ${s.model_errors} (см. журнал).`);
      q.hidden = !parts.length;
      q.textContent = parts.join(" ");
      clearTimeout(fastPoll);   // пока модель качается — обновляем проценты каждые 3 секунды
      if (dl && !dl.stale && dl.state !== "error") fastPoll = setTimeout(loadStatus, 3000);
    }
  } catch (e) { /* строка состояния необязательна */ }
}
document.addEventListener("DOMContentLoaded", () => { loadStatus(); setInterval(loadStatus, 60000); });

// Ссылка на первоисточник новости (открывается в новой вкладке)
function sourceLink(e) {
  return e && e.url && /^https?:/.test(e.url) ? `<a href="${esc(e.url)}" target="_blank" rel="noopener">первоисточник ↗</a>` : "";
}

// ---- ручная правка оценки: кто может править, метка «Исправлено вручную», ссылка на экран правки
function currentRole() {
  if (APP.role) return APP.role;                               // страницы по ролям: роль известна серверу; журнал от роли не зависит — берём cookie
  const m = document.cookie.match(/(?:^|; )role=([^;]*)/);
  return m ? decodeURIComponent(m[1]) : APP.defaultRole;
}
function canEdit() { return (APP.editRoles || []).indexOf(currentRole()) >= 0; }
function editedChip(e) {
  if (!e || !e.assessment_source || e.assessment_source === "model") return "";
  const when = e.edited_at ? fmtDay(e.edited_at) : "";
  const tip = `Исправлено вручную: ${e.edited_by || "—"}${when ? ", " + when : ""}${(e.edited_fields || []).length ? ". Поля: " + e.edited_fields.join(", ") : ""}${e.model_changed ? ". Модель изменила оценку после ручной правки" : ""}`;
  return ` <span class="chip review edited" title="${esc(tip)}">✎ исправлено${e.model_changed ? " · модель обновилась" : ""}</span>`;
}
function fmtDay(t) { const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(t || ""); return m ? `${m[3]}.${m[2]}.${m[1]}` : (t || ""); }
function editLink(e, label) {
  if (!canEdit() || !e) return "";
  const url = e.edit_url || (e.id && e.edit_url !== "" ? `/item/${e.id}/edit` : "");
  return url ? `<a class="btn ghost small" href="${esc(url)}">${label || "Исправить оценку"}</a>` : "";
}
