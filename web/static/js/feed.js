// Лента событий, карточка и страница события. Роль (APP.role) меняет только подачу: что видно сразу, а что — в «Подробнее».
// Полные данные (категории, влияние, подразделения с обоснованиями, способ оценки, источник) доступны во всех ролях.
const TONE_RU = { positive: "положительный", negative: "отрицательный", neutral: "нейтральный" };
const LLM_STATUS_RU = { occurred: "уже произошло", planned: "запланировано", discussed: "только обсуждается", cancelled: "отменено или опровергнуто", unknown: "не ясно" };

function workerStatusOf(e) {
  if (e.worker_status) return e.worker_status;
  return e.critical || e.impact <= -3 ? "danger" : e.impact <= -1 ? "warning" : e.impact >= 1 ? "good" : "calm";
}
function statusChip(e) {
  const s = workerStatusOf(e), label = (APP.workerLabels || {})[s] || s;
  return `<span class="wstatus ${s}">${esc(label)}</span>`;
}
function attentionChip(e) {
  return e.critical || e.impact <= -3 ? '<span class="chip critical" title="Влияние −3 и ниже или критическое событие">требует внимания</span>' : "";
}
function fmtWhen(p) {   // 'ГГГГ-ММ-ДД[ТЧЧ:ММ]' → 'ДД.ММ[ ЧЧ:ММ]'
  const m = /^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}:\d{2}))?/.exec(p || "");
  return m ? `${m[3]}.${m[2]}.${m[1]}${m[4] ? " " + m[4] : ""}` : (p || "");
}
function mainDept(ev) {
  const d = (ev.departments_detail || [])[0];
  return d ? `<span class="tag" title="${esc(d.reason || "")}"><b>${esc(d.name)}</b></span>` : "";
}
function catBarsRole(ev) {   // для аналитика: экономика и политика выделены
  return '<div class="cats">' + CATS.map(c => {
    const v = ev["cat_" + c] || 0, key = c === "econ" || c === "polit";
    return `<span${key ? ' class="is-main"' : ""}>${esc(APP.catLabels[c])}</span><div class="bar"><i style="width:${v * 20}%; background:${cssVar("--cat-" + c)}"></i></div><b>${v}</b>`;
  }).join("") + "</div>";
}

// Блок «Исправление оценки»: метка, кто/когда/зачем, предупреждение «модель обновилась», кнопка для Руководства и Аналитика
function editBlock(ev) {
  const parts = [];
  if (ev.assessment_source && ev.assessment_source !== "model")
    parts.push(`<p class="small">${editedChip(ev)} ${esc(ev.edited_by || "")}, ${esc(fmtDay(ev.edited_at))}${ev.edit_reason ? " — " + esc(ev.edit_reason) : ""}</p>`);
  if (ev.model_changed) parts.push(`<p class="small"><span class="chip review">модель обновилась</span> Модель изменила оценку после ручной правки: <a href="/item/${ev.id}/edit">сравнить</a>.</p>`);
  if (canEdit()) parts.push(`<p><a class="btn ghost" href="/item/${ev.id}/edit">Исправить оценку</a></p>`);
  return parts.join("");
}

// Блоки карточки события: каждый — отдельная функция, роль только выбирает порядок и что вынести в «Подробнее»
function blocks(ev) {
  const reasons = (ev.details && ev.details.review_reasons) || [];
  const llmSt = LLM_STATUS_RU[ev.llm_status];
  return {
    impact: `<p><span class="impact ${signClass(ev.impact)}" style="font-size:1.6rem;font-weight:700">${signed(ev.impact)}</span> <span class="small muted">влияние на компанию · тон: <b class="${signClass(ev.impact)}">${esc(TONE_RU[ev.tone] || ev.tone)}</b></span></p>`,
    explanation: `<p>${esc(ev.explanation)}</p>`,
    mainDept: ev.departments_detail && ev.departments_detail.length ? `<p class="small">Главная служба: ${mainDept(ev)}</p>` : "",
    attention: attentionChip(ev) ? `<p>${attentionChip(ev)}</p>` : "",
    status: `<p>${statusChip(ev)}</p>`,
    when: `<p class="small muted">${esc(fmtWhen(ev.published_at))} · ${ev.url ? sourceLink(ev) : esc(ev.source || "")}</p>`,
    cats: catBars(ev),
    catsRole: catBarsRole(ev),
    depts: deptBlock(ev.departments_detail),
    method: `<div class="small muted">${esc(ev.model_label || "")}${ev.llm_build ? ` · llama.cpp ${esc(ev.llm_build)}` : ""}${ev.llm_latency_ms ? ` · ${(ev.llm_latency_ms / 1000).toFixed(0)} с на оценку` : ""} · уверенность: ${esc(ev.confidence || "")}${llmSt ? ` · статус события: ${esc(llmSt)}` : ""} · источников: ${ev.src_count}</div>
      ${reasons.length ? `<p class="small"><span class="chip review">проверить</span> ${esc(reasons.join("; "))}</p>` : ""}`,
    examples: `<h3>Примеры из эталона, которые видела модель</h3>${examplesTable(ev.examples)}`,
    edit: editBlock(ev),
    source: ev.url ? `<p><b>Первоисточник:</b> <a href="${esc(ev.url)}" target="_blank" rel="noopener">${esc(ev.source)} ↗</a></p>` : "",
    dups: (ev.duplicates || []).length ? `<p class="small"><b>Об этом же написали (${ev.duplicates.length}):</b></p><ul class="small">${ev.duplicates.map(d => `<li><a href="${esc(d.url)}" target="_blank" rel="noopener">${esc(d.source)}</a> — ${esc(d.title)} <span class="muted">${esc((d.published_at || "").slice(0, 10))}</span></li>`).join("")}</ul>` : "",
  };
}

// Что видно сразу и что в раскрытии «Подробнее» (по таблице задания, раздел 5); на странице события показывается всё, порядок тот же
const ROLE_LAYOUT = {
  management: { first: ["impact", "explanation", "mainDept", "attention"], more: ["cats", "depts", "method", "source", "edit", "dups", "examples"] },
  analyst:    { first: ["impact", "catsRole", "explanation"], more: ["depts", "method", "source", "edit", "dups", "examples"] },
  worker:     { first: ["status", "explanation", "when"], more: ["impact", "cats", "depts", "method", "edit", "dups", "examples"] },
};
function layout() { return ROLE_LAYOUT[APP.role] || ROLE_LAYOUT.management; }

// Раскрытие карточки в ленте: то, что роль не вынесла наверх
function detailHtml(ev) {
  const b = blocks(ev), L = layout();
  return L.more.map(k => b[k] || "").join("");
}
// Страница события: всё полностью, сначала то, что важно роли
function fullEventHtml(ev) {
  const b = blocks(ev), L = layout();
  return [...L.first, ...L.more].map(k => b[k] || "").join("");
}

function cardHead(e) {
  const meta = `<div class="muted small">${esc(fmtWhen(e.published_at))} · ${esc(e.source)}${e.is_demo ? ' · <span class="chip demo">демо</span>' : ""} · <a href="/event/${e.id}">карточка</a> · ${sourceLink(e)}</div>`;
  if (APP.role === "worker") {
    return `<div class="head">${statusChip(e)}<span class="title">${esc(e.title)}</span>${editedChip(e)}</div>
      <p class="worker-expl">${esc(e.explanation)}</p>${meta}`;
  }
  if (APP.role === "analyst") {
    return `<div class="head"><span class="impact ${signClass(e.impact)}">${signed(e.impact)}</span><span class="title">${esc(e.title)}</span>${reviewChip(e)}${editedChip(e)}</div>${meta}${catBarsRole(e)}<p class="small">${esc(e.explanation)}</p>`;
  }
  return `<div class="head"><span class="impact ${signClass(e.impact)}">${signed(e.impact)}</span><span class="title">${esc(e.title)}</span>${attentionChip(e)}${reviewChip(e)}${editedChip(e)}</div>
    <p class="small">${esc(e.explanation)}</p><div class="tags">${mainDept(e)}</div>${meta}`;
}

function cardHtml(e) {
  const sev = APP.role === "worker" ? "" : severity(e.impact);
  return `<article class="event ${sev} ${APP.role === "worker" ? "wst-" + workerStatusOf(e) : ""}" data-id="${e.id}">${cardHead(e)}
    <button type="button" class="more-btn btn ghost" aria-expanded="false">Подробнее</button><div class="detail">Загрузка…</div></article>`;
}

function wireCards(list) {
  list.querySelectorAll(".event .more-btn, .event .head").forEach(h => h.addEventListener("click", async () => {
    const card = h.closest(".event");
    card.classList.toggle("open");
    const btn = card.querySelector(".more-btn");
    if (btn) btn.setAttribute("aria-expanded", card.classList.contains("open"));
    if (card.classList.contains("open") && !card.dataset.loaded) {
      const ev = await api("/api/events/" + card.dataset.id);
      card.querySelector(".detail").innerHTML = detailHtml(ev);
      card.dataset.loaded = 1;
    }
  }));
}

function pendingHtml(pending) {
  const pend = (pending || []).map(p => `<article class="event sev-high"><div class="head"><span class="chip critical">критично, ожидает оценки модели</span><span class="title">${esc(p.title)}</span></div>
    <div class="muted small">${esc(p.published_at.slice(0, 10))} · ${esc(p.source)}${p.is_demo ? ' · <span class="chip demo">демо</span>' : ""} · найдены маркеры: ${esc(((p.emergency && p.emergency.groups) || []).join(", ") || "—")} · ${sourceLink(p)}</div></article>`).join("");
  return pend ? `<section class="card pending-box"><h2>Критично, ожидает оценки модели</h2><p class="small muted">В новости найдены маркеры критического события. Число влияния до оценки не ставится; в индекс такие новости пока не входят.</p>${pend}</section>` : "";
}

async function loadFeed() {
  const f = document.getElementById("filters");
  const q = new URLSearchParams();
  const fd = new FormData(f);
  for (const k of ["dept", "cat", "from", "to", "topic"]) if (fd.get(k)) q.set(k, fd.get(k));
  if (fd.get("review")) q.set("review", 1);
  if (fd.get("all")) q.set("all", 1);
  history.replaceState(null, "", q.toString() ? "?" + q.toString() : location.pathname);
  q.set("role", APP.role);
  const r = await api("/api/events?" + q.toString());
  const hidden = r.hidden_by_role ? ` · фильтр роли «${esc(APP.role === "worker" ? "Вахта" : APP.role === "analyst" ? "Аналитик" : "Руководство")}» скрыл ${r.hidden_by_role} (галочка «показать все» снимает)` : "";
  document.getElementById("count").innerHTML = APP.mode === "demo" ? "" : `Показано ${r.items.length} из ${r.total}${hidden}`;   // в демо-режиме строку не показываем
  const list = document.getElementById("list");
  list.innerHTML = pendingHtml(r.pending) + (r.items.length ? r.items.map(cardHtml).join("") : '<p class="muted">По фильтрам событий нет.</p>');
  wireCards(list);
}

async function renderEventPage() {
  const box = document.getElementById("event");
  try {
    const ev = await api("/api/events/" + box.dataset.id + "?role=" + encodeURIComponent(APP.role));
    box.innerHTML = `<div class="card"><h1>${esc(ev.title)}</h1>
      <p class="muted small">${esc(fmtWhen(ev.published_at))} · ${esc(ev.source)} ${reviewChip(ev)}${editedChip(ev)}</p>
      ${fullEventHtml(ev)}
      <details><summary>Текст новости</summary><p style="white-space:pre-wrap">${esc(ev.text)}</p></details></div>`;
  } catch (e) { box.innerHTML = `<p class="error">${esc(e.message)}</p>`; }
}

if (document.getElementById("filters")) {
  // ссылки «Кого касается сейчас» и плитки «Обстановка» открывают ленту уже отфильтрованной (?dept=<id>, ?topic=<id>)
  const qs = new URLSearchParams(location.search);
  for (const k of ["dept", "cat", "from", "to", "topic"]) if (qs.get(k) && document.querySelector(`#filters [name=${k}]`)) document.querySelector(`#filters [name=${k}]`).value = qs.get(k);
  if (qs.get("all") && document.querySelector("#filters [name=all]")) document.querySelector("#filters [name=all]").checked = true;
  document.getElementById("filters").addEventListener("submit", e => { e.preventDefault(); loadFeed().catch(console.error); });
  loadFeed().catch(console.error);
}
