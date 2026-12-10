// Экран правки оценки: форма поверх ответа модели. Ответ модели не меняется; здесь собирается только то, что человек исправил.
// Рядом с каждым полем — значение модели серым; поля, которые отличаются от модели, подсвечены жёлтой полосой слева.
const box = document.getElementById("edit");
const ITEM = box.dataset.id;
const TONE_LABEL = { positive: "позитив", neutral: "нейтрально", negative: "негатив" };
let A = null;        // ответ GET /api/items/{id}/assessment
let F = null;        // текущие значения формы
let timer = null;

function cookie(name) { const m = document.cookie.match(new RegExp("(?:^|; )" + name + "=([^;]*)")); return m ? decodeURIComponent(m[1]) : ""; }
function setCookie(name, v) { document.cookie = `${name}=${encodeURIComponent(v)}; path=/; max-age=31536000; samesite=lax`; }
function fmtWhen(p) {   // 'ГГГГ-ММ-ДД[ТЧЧ:ММ]' → 'ДД.ММ.ГГГГ[ ЧЧ:ММ]'
  const m = /^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}:\d{2}))?/.exec(p || "");
  return m ? `${m[3]}.${m[2]}.${m[1]}${m[4] ? " " + m[4] : ""}` : (p || "");
}
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const depsKey = l => (l || []).map(d => [d.id, d.reason]);
const depName = id => ((A.departments_catalog.find(d => d.id === id) || {}).name) || id;

function formFrom(state) {
  return { relevant: state.relevant, tone: state.tone, impact: state.impact, ...Object.fromEntries(CATS.map(c => ["cat_" + c, state["cat_" + c]])),
           departments: (state.departments || []).map(d => ({ id: d.id, reason: d.reason })), explanation: state.explanation || "", critical: !!state.critical,
           group: state.group, title: state.title, published_at: state.published_at, lang: state.lang };
}
function differs(field, a, b) { return field === "departments" ? !same(depsKey(a), depsKey(b)) : !same(a, b); }
function modelText(field) {
  const m = A.model;
  if (field === "relevant") return m.relevant ? "да" : "нет";
  if (field === "tone") return TONE_LABEL[m.tone];
  if (field === "impact") return signed(m.impact);
  if (field === "critical") return m.critical ? "да" : "нет";
  if (field === "departments") return m.departments.length ? m.departments.map(d => depName(d.id)).join(", ") : "нет";
  if (field === "explanation") return m.explanation ? (m.explanation.length > 90 ? m.explanation.slice(0, 90) + "…" : m.explanation) : "—";
  if (field === "cats") return CATS.map(c => `${{ econ: "Эк", polit: "Пол", social: "Соц", tech: "Тех", nature: "При" }[c]} ${m["cat_" + c]}`).join(" · ");
  return String(m[field] == null ? "" : m[field]);
}
function changedVsModel(field) {
  if (field === "cats") return CATS.some(c => F["cat_" + c] !== A.model["cat_" + c]);
  return differs(field, F[field], A.model[field]);
}
function row(field, label, control, extra = "") {
  return `<div class="field-row ${changedVsModel(field) ? "changed" : ""}" data-field="${field}"><div class="fname">${label}</div><div>${control}<div class="field-err" data-err="${field}"></div>${extra}</div>
    <div class="model-val">модель: ${esc(modelText(field))}</div></div>`;
}
const seg = (name, opts, cur) => `<div class="seg" data-seg="${name}">${opts.map(([v, l]) => `<button type="button" data-v="${v}" class="${String(cur) === String(v) ? "active" : ""}">${l}</button>`).join("")}</div>`;

function depItem(d, i) {
  return `<li class="dep-item" draggable="true" data-i="${i}"><span class="handle" title="Перетащите, чтобы изменить порядок">⋮⋮</span>
    <span>${i === 0 ? "<b>" : ""}${esc(depName(d.id))}${i === 0 ? "</b> · главное" : ""}</span>
    <input type="text" data-reason="${i}" value="${esc(d.reason)}" maxlength="${A.limits.reason_max}" placeholder="обоснование (от ${A.limits.reason_min} символов)" aria-label="Обоснование">
    <span><button type="button" data-up="${i}" title="Выше">↑</button><button type="button" data-down="${i}" title="Ниже">↓</button><button type="button" data-del="${i}" title="Убрать">✕</button></span></li>`;
}
function depControl() {
  const free = A.departments_catalog.filter(d => !F.departments.some(x => x.id === d.id));
  const off = !F.relevant;
  return `<ul class="dep-list" id="dep-list">${F.departments.map(depItem).join("")}</ul>
    ${off ? '<p class="small muted">Новость не касается компании — подразделений нет.</p>' :
      `<div class="edit-actions"><select id="dep-add" aria-label="Добавить службу" ${F.departments.length >= A.limits.max_departments ? "disabled" : ""}><option value="">Добавить службу…</option>${free.map(d => `<option value="${d.id}">${esc(d.name)}</option>`).join("")}</select>
      <span class="small muted">не больше ${A.limits.max_departments}, главное — первым</span></div>`}`;
}
function catControl() {
  return `<div class="cat-grid">${CATS.map(c => `<span>${esc(APP.catLabels[c])}</span><input type="range" min="0" max="5" step="1" data-cat="${c}" value="${F["cat_" + c]}" ${F.relevant ? "" : "disabled"}><b>${F["cat_" + c]}</b>`).join("")}</div>`;
}

function render() {
  const e = A.effective, mat = A.material, ed = A.edit;
  const status = ed ? `Исправлено вручную: ${esc(ed.editor)}, ${esc(fmtDay(ed.updated_at))}${ed.reason ? " — " + esc(ed.reason) : ""}` : "Оценка модели";
  const banners = [];
  if (!A.can_edit) banners.push('<div class="edit-msg warn">Исправлять оценку могут роли «Руководство» и «Аналитик». Переключите роль вверху страницы.</div>');
  if (mat.dup_of) banners.push(`<div class="edit-msg warn">Это дубль: оценка берётся у исходной новости. <a href="/item/${mat.dup_of}/edit">Исправить исходную новость</a>.</div>`);
  if (ed && ed.model_changed) banners.push(`<div class="edit-msg warn"><b>Модель изменила оценку после ручной правки</b> (${esc(fmtDay(ed.model_changed_at))}). Ваша правка действует; сравните значения модели справа и сохраните правку заново, если она всё ещё нужна.</div>`);
  const editable = A.can_edit && !mat.dup_of;
  const off = !F.relevant;
  box.innerHTML = `
    <div class="card"><h1>${esc(mat.title)}</h1>
      <p class="muted small">${esc(fmtWhen(mat.published_at))} · ${esc(mat.source)} · ${mat.url ? `<a href="${esc(mat.url)}" target="_blank" rel="noopener">первоисточник ↗</a>` : "ссылки нет"}</p>
      <p><span class="chip ${ed ? "review" : "demo"}">${ed ? "✎ " : ""}${status}</span></p>
      <details><summary>Текст статьи (править нельзя: это доказательство)</summary><p style="white-space:pre-wrap">${esc(mat.text)}</p></details></div>
    <div id="msgs">${banners.join("")}</div>
    <fieldset class="edit-form" ${editable ? "" : "disabled"} style="border:0;padding:0;margin:var(--space-4) 0 0">
      ${row("relevant", "Касается компании", seg("relevant", [[1, "да"], [0, "нет"]], F.relevant), off ? '<div class="small">При «нет» обнулятся: влияние, категории, службы, тон, критичность.</div>' : "")}
      ${row("tone", "Тон", seg("tone", [["positive", "позитив"], ["neutral", "нейтрально"], ["negative", "негатив"]], F.tone))}
      ${row("impact", "Влияние", `<input type="range" min="-5" max="5" step="1" id="impact" value="${F.impact}" ${off ? "disabled" : ""}> <span class="impact ${signClass(F.impact)}" id="impact-badge">${signed(F.impact)}</span>`)}
      ${row("cats", "Категории (0–5)", catControl())}
      ${row("departments", "Подразделения", depControl())}
      ${row("explanation", "Объяснение", `<textarea id="explanation" rows="3" maxlength="${A.limits.explanation}">${esc(F.explanation)}</textarea><div class="small muted"><span id="expl-count">${F.explanation.length}</span> из ${A.limits.explanation}</div>`)}
      ${row("critical", "Критическое событие", `<label class="check"><input type="checkbox" id="critical" ${F.critical ? "checked" : ""} ${off ? "disabled" : ""}> критическое событие (поджог, захват, пострадавшие, остановка работ)</label>`)}
      <details id="material-block" ${["group", "title", "published_at", "lang"].some(changedVsModel) ? "open" : ""}><summary>Данные материала: группа, заголовок, дата, язык</summary>
        ${row("group", "Группа", `<select id="group">${A.groups.map(g => `<option ${g === F.group ? "selected" : ""}>${g}</option>`).join("")}</select>`)}
        ${row("title", "Заголовок", `<input type="text" id="title" value="${esc(F.title)}" maxlength="${A.limits.title}">`)}
        ${row("published_at", "Дата публикации", `<input type="text" id="published_at" value="${esc(F.published_at)}" placeholder="ГГГГ-ММ-ДД">`)}
        ${row("lang", "Язык", `<select id="lang">${A.langs.map(l => `<option ${l === F.lang ? "selected" : ""}>${l}</option>`).join("")}</select>`)}
      </details>
      <div class="field-row" data-field="who"><div class="fname">Кто правит</div><div><input type="text" id="editor" value="${esc(cookie("editor"))}" placeholder="Например: Айбек, аналитик"><div class="field-err" data-err="editor"></div></div>
        <div class="model-val">имя запоминается; это учёт, не вход в систему</div></div>
      <div class="field-row" data-field="why"><div class="fname">Причина правки</div><div><textarea id="reason" rows="2" placeholder="Почему исправили (обязательно)"></textarea><div class="field-err" data-err="reason"></div></div><div class="model-val"></div></div>
    </fieldset>
    <div class="index-preview" id="preview">Индекс сейчас: ${signed(A.index_now, 2)}</div>
    <div id="warns"></div>
    <div class="edit-actions" style="margin:var(--space-4) 0">
      <button type="button" class="btn" id="btn-save" ${editable ? "" : "disabled"}>Сохранить</button>
      <a class="btn ghost" href="/event/${A.item_id}">Отмена</a>
      <button type="button" class="btn ghost" id="btn-revert" ${editable && ed ? "" : "disabled"}>Вернуть оценку модели</button>
      <button type="button" class="btn ghost" id="btn-ref" ${editable && ed ? "" : "disabled"} title="Копирует новость с ручной оценкой в эталон (в тестовый набор ничего не попадает)">Добавить в эталон</button>
    </div>
    <section class="card light"><h2>История правок</h2>${historyHtml()}</section>`;
  wire();
}

function histVal(field, v) {
  if (v === "" || v == null) return "—";
  if (field === "departments") { try { return JSON.parse(v).map(d => depName(d.id)).join(", ") || "нет"; } catch (e) { return v; } }
  return esc(v.length > 80 ? v.slice(0, 80) + "…" : v);
}
function historyHtml() {
  if (!A.history.length) return '<p class="muted">Правок не было.</p>';
  const act = { edit: "правка", revert: "откат к модели", to_reference: "в эталон" };
  return `<div class="table-wrap"><table><tr><th>Когда</th><th>Кто</th><th>Поле</th><th>Было → стало</th><th>Причина</th></tr>${A.history.map(h =>
    `<tr><td>${esc(fmtDay(h.at))} ${esc(h.at.slice(11, 16))}</td><td>${esc(h.editor)}</td><td>${esc(A.labels[h.field] || h.field)} <span class="muted small">${esc(act[h.action] || h.action)}</span></td>
     <td>${histVal(h.field, h.old_value)} → <b>${histVal(h.field, h.new_value)}</b></td><td>${esc(h.reason)}</td></tr>`).join("")}</table></div>`;
}

// ---- форма → изменения
function changes() {
  const cur = formFrom(A.effective), out = {};
  for (const k of Object.keys(cur)) if (differs(k, F[k], cur[k])) out[k] = F[k];
  return out;
}
function zeroIfNotRelevant() {
  if (F.relevant) return;
  F.impact = 0; F.tone = "neutral"; F.departments = []; F.critical = false;
  CATS.forEach(c => F["cat_" + c] = 0);
  if (F.group === "company" || F.group === "relevant_context") F.group = "hard_negative";
}
function schedulePreview() { clearTimeout(timer); timer = setTimeout(preview, 350); }
async function preview() {
  const ch = changes(), pv = document.getElementById("preview"), wr = document.getElementById("warns");
  if (!pv) return;
  if (!Object.keys(ch).length) { pv.textContent = `Индекс сейчас: ${signed(A.index_now, 2)}`; wr.innerHTML = ""; return; }
  try {
    const r = await api(`/api/items/${A.item_id}/assessment/preview`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(ch) });
    pv.innerHTML = `Индекс сейчас: <b>${signed(r.index.before, 2)}</b> → после правки: <b class="${signClass(r.index.after)}">${signed(r.index.after, 2)}</b>`;
    wr.innerHTML = r.warnings.map(w => `<div class="edit-msg warn">${esc(w)}</div>`).join("");
  } catch (e) { pv.textContent = "Предпросмотр недоступен: " + e.message; wr.innerHTML = ""; }
}
function markChanged() {
  document.querySelectorAll(".field-row[data-field]").forEach(r => { const f = r.dataset.field; if (f !== "who" && f !== "why") r.classList.toggle("changed", changedVsModel(f)); });
}
function touch(rerender) { zeroIfNotRelevant(); if (rerender) { const keep = { r: document.getElementById("reason").value, e: document.getElementById("editor").value, m: document.getElementById("material-block").open }; render(); document.getElementById("reason").value = keep.r; document.getElementById("editor").value = keep.e; document.getElementById("material-block").open = keep.m; } else markChanged(); schedulePreview(); }

function wire() {
  box.querySelectorAll("[data-seg] button").forEach(b => b.addEventListener("click", () => {
    const n = b.parentElement.dataset.seg;
    F[n] = n === "relevant" ? +b.dataset.v : b.dataset.v;
    if (n === "relevant" && F.relevant && !A.effective.relevant) F.tone = A.model.tone;
    touch(true);
  }));
  const imp = document.getElementById("impact");
  imp.addEventListener("input", () => { F.impact = +imp.value; document.getElementById("impact-badge").textContent = signed(F.impact); document.getElementById("impact-badge").className = "impact " + signClass(F.impact); touch(false); });
  box.querySelectorAll("[data-cat]").forEach(i => i.addEventListener("input", () => { F["cat_" + i.dataset.cat] = +i.value; i.nextElementSibling.textContent = i.value; touch(false); }));
  document.getElementById("explanation").addEventListener("input", e => { F.explanation = e.target.value; document.getElementById("expl-count").textContent = F.explanation.length; touch(false); });
  document.getElementById("critical").addEventListener("change", e => { F.critical = e.target.checked; touch(false); });
  for (const f of ["group", "title", "published_at", "lang"]) document.getElementById(f).addEventListener("input", e => { F[f] = e.target.value; touch(false); });
  const add = document.getElementById("dep-add");
  if (add) add.addEventListener("change", () => { if (add.value) { F.departments.push({ id: add.value, reason: "" }); touch(true); const inputs = box.querySelectorAll("[data-reason]"); if (inputs.length) inputs[inputs.length - 1].focus(); } });
  box.querySelectorAll("[data-reason]").forEach(i => i.addEventListener("input", () => { F.departments[+i.dataset.reason].reason = i.value; touch(false); }));
  box.querySelectorAll("[data-del]").forEach(b => b.addEventListener("click", () => { F.departments.splice(+b.dataset.del, 1); touch(true); }));
  const move = (i, j) => { if (j < 0 || j >= F.departments.length) return; const [x] = F.departments.splice(i, 1); F.departments.splice(j, 0, x); touch(true); };
  box.querySelectorAll("[data-up]").forEach(b => b.addEventListener("click", () => move(+b.dataset.up, +b.dataset.up - 1)));
  box.querySelectorAll("[data-down]").forEach(b => b.addEventListener("click", () => move(+b.dataset.down, +b.dataset.down + 1)));
  let from = null;   // перетаскивание: первое в списке — главное
  box.querySelectorAll(".dep-item").forEach(li => {
    li.addEventListener("dragstart", e => { from = +li.dataset.i; e.dataTransfer.effectAllowed = "move"; });
    li.addEventListener("dragover", e => { e.preventDefault(); li.classList.add("drag-over"); });
    li.addEventListener("dragleave", () => li.classList.remove("drag-over"));
    li.addEventListener("drop", e => { e.preventDefault(); li.classList.remove("drag-over"); if (from != null) move(from, +li.dataset.i); from = null; });
  });
  document.getElementById("btn-save").addEventListener("click", save);
  document.getElementById("btn-revert").addEventListener("click", revert);
  document.getElementById("btn-ref").addEventListener("click", toReference);
  schedulePreview();
}

// ---- сообщения об ошибках
function clearErrors() { box.querySelectorAll("[data-err]").forEach(e => e.textContent = ""); document.getElementById("msgs").querySelectorAll(".edit-msg.err,.edit-msg.ok").forEach(e => e.remove()); }
function showError(e) {
  const msgs = document.getElementById("msgs");
  msgs.insertAdjacentHTML("afterbegin", `<div class="edit-msg err" role="alert">${esc(e.message)}${e.status === 409 ? ' <button type="button" class="btn ghost" id="btn-reload">Обновить страницу</button>' : ""}</div>`);
  const r = document.getElementById("btn-reload"); if (r) r.addEventListener("click", () => load());
  for (const [k, v] of Object.entries(e.errors || {})) { const key = k.startsWith("cat_") ? "cats" : k;
    const t = box.querySelector(`[data-err="${key}"]`); if (t) t.textContent = v; }
  window.scrollTo({ top: 0, behavior: "smooth" });
}
async function call(method, url, body) {
  const r = await fetch(url, { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) { const e = new Error(j.detail || r.statusText); e.status = r.status; e.errors = j.errors; throw e; }
  return j;
}
const who = () => ({ editor: document.getElementById("editor").value.trim(), reason: document.getElementById("reason").value.trim() });

async function save() {
  clearErrors();
  const w = who(), ch = changes();
  if (!Object.keys(ch).length) return showError({ message: "Ничего не изменено: измените хотя бы одно поле." });
  try {
    const r = await call("PUT", `/api/items/${A.item_id}/assessment`, { ...ch, ...w, version: A.version });
    setCookie("editor", w.editor);
    await load();
    const i = r.index;
    document.getElementById("msgs").insertAdjacentHTML("afterbegin", `<div class="edit-msg ok" role="status">Правка сохранена. Индекс на ${esc(fmtDay(i.date))}: ${signed(i.before, 2)} → <b>${signed(i.after, 2)}</b>. Изменено полей: ${r.changed.length}.</div>`);
  } catch (e) { showError(e); }
}
async function revert() {
  clearErrors();
  const w = who();
  if (!w.editor || !w.reason) return showError({ message: "Для отката укажите, кто правит и причину.", errors: { editor: w.editor ? "" : "укажите, кто правит", reason: w.reason ? "" : "укажите причину" } });
  if (!confirm("Вернуть оценку модели? Ручные значения будут убраны (в истории они останутся).")) return;
  try {
    const r = await call("DELETE", `/api/items/${A.item_id}/assessment`, { ...w, version: A.version });
    setCookie("editor", w.editor);
    await load();
    document.getElementById("msgs").insertAdjacentHTML("afterbegin", `<div class="edit-msg ok" role="status">Возвращена оценка модели. Индекс: ${signed(r.index.before, 2)} → <b>${signed(r.index.after, 2)}</b>.</div>`);
  } catch (e) { showError(e); }
}
async function toReference() {
  clearErrors();
  const editor = document.getElementById("editor").value.trim();
  if (!confirm("Добавить новость с вашей оценкой в эталон (data/reference.csv)? Она станет примером для модели. В тестовый набор ничего не попадает.")) return;
  try {
    const r = await call("POST", `/api/items/${A.item_id}/to-reference`, { editor });
    setCookie("editor", editor);
    await load();
    document.getElementById("msgs").insertAdjacentHTML("afterbegin", `<div class="edit-msg ok" role="status">Добавлено в эталон: ${esc(r.reference_id)}.</div>`);
  } catch (e) { showError(e); }
}

async function load() {
  A = await api(`/api/items/${ITEM}/assessment`);
  F = formFrom(A.effective);
  render();
}
load().catch(e => { box.innerHTML = `<p class="error">${esc(e.message)}</p>`; });
