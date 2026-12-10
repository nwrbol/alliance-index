// Журнал сбора: источники (состояние сейчас), материалы (что спарсили), показатели (история запросов).
const ST = {
  ok: "ок", partial: "частично", error: "ошибка", robots_denied: "запрещено robots.txt", no_access: "нет доступа", disabled: "выключен",
  pending: "ещё не запускался", running: "выполняется", queued: "ждёт оценки", model_error: "ошибка модели", scored: "оценено", duplicate: "дубль", already_seen: "уже было",
  older_than_reference: "старше эталона", not_relevant: "не касается", extract_failed: "ошибка извлечения", manual: "ручной ввод", stale: "устарело",
};
const st = s => `<span class="st ${esc(s)}">${esc(ST[s] || s)}</span>`;
const link = (u, t) => u && /^https?:/.test(u) ? `<a href="${esc(u)}" target="_blank" rel="noopener">${esc(t || u)}</a>` : esc(t || u || "");
let currentPage = 1;

function showTab(name) {
  document.querySelectorAll("#tabs button").forEach(b => b.classList.toggle("active", b.dataset.tab === name));
  for (const t of ["sources", "items", "indicators"]) document.getElementById("tab-" + t).hidden = t !== name;
  if (name === "sources") loadSources(); else if (name === "items") loadItems(1); else loadIndicators();
  history.replaceState(null, "", "#" + name);
}

async function loadSources() {
  const r = await api("/api/journal/sources");
  const rows = r.items.map(s => `<tr>
    <td>${esc(s.group)}</td>
    <td><b>${esc(s.name)}</b>${s.note ? `<div class="note">${esc(s.note)}</div>` : ""}</td>
    <td>${link(s.url, s.url.replace(/^https?:\/\/(www\.)?/, "").slice(0, 40))}<div class="note">${esc(s.type)}</div></td>
    <td>${s.enabled ? s.interval_minutes + " мин" : "—"}</td>
    <td>${esc(fmtTime(s.last_success))}</td><td>${esc(fmtTime(s.next_run))}</td>
    <td>${st(s.status)}${s.last_error && !["ok", "disabled", "running"].includes(s.status) ? `<div class="note">${esc(s.last_error.slice(0, 120))}</div>` : ""}</td>
    <td>${s.runs_24h}</td><td>${s.errors_24h}</td><td>${s.found_24h}</td><td>${s.new_24h}</td><td>${s.relevant_24h}</td></tr>`).join("");
  document.getElementById("sources-box").innerHTML = `<table>
    <tr><th>Группа</th><th>Источник</th><th>Адрес</th><th>Интервал</th><th>Последний успешный сбор</th><th>Следующий запуск</th><th>Статус последнего запуска</th>
    <th title="за 24 часа">Запусков</th><th>Ошибок</th><th>Найдено</th><th>Новых</th><th>Касаются компании</th></tr>${rows}</table>
    <p class="small muted">Последние 5 столбцов — за 24 часа. «Новых» — оценённые материалы без дублей.</p>`;
}

// ---------- «Материалы»: таблица всех спарсенных новостей с оценкой, строка раскрывается подробной оценкой
let sortKey = "date", sortOrder = "desc", openId = null;

function filterQuery() {
  const fd = new FormData(document.getElementById("jf"));
  const q = new URLSearchParams();
  for (const k of ["source", "group", "status", "from", "to", "category", "tone", "q"]) if (fd.get(k) && String(fd.get(k)).trim()) q.set(k, String(fd.get(k)).trim());
  for (const k of ["relevant", "review", "edited"]) if (fd.get(k)) q.set(k, 1);
  q.set("sort", sortKey); q.set("order", sortOrder);
  return q;
}

// 'ГГГГ-ММ-ДД[ ЧЧ:ММ]' → 'ДД.ММ.ГГГГ[ ЧЧ:ММ]'
function fmtPub(s) {
  const m = /^(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{2}:\d{2}))?/.exec(s || "");
  return m ? `${m[3]}.${m[2]}.${m[1]}${m[4] ? " " + m[4] : ""}` : (s || "—");
}
const impactBadge = i => i.impact == null ? '<span class="muted">—</span>' : `<span class="impact ${severity(i.impact)}">${signed(i.impact)}</span>`;
const catCell = i => i.main_category_label ? `${esc(i.main_category_label)} · <b>${i.main_category_score}</b>` : '<span class="muted">—</span>';
const toneCell = i => i.tone_label ? `<span class="${i.tone === "positive" ? "pos" : i.tone === "negative" ? "neg" : "zero"}">${esc(i.tone_label)}</span>` : '<span class="muted">—</span>';

// Столбец «Подразделения»: главное + «ещё N»
function deptCell(i) {
  const d = i.departments || [];
  return d.length ? `<span class="tag" title="${esc(d[0].reason || "")}">${esc(d[0].name)}</span>${d.length > 1 ? ` <span class="muted small" title="${esc(d.slice(1).map(x => x.name).join("; "))}">ещё ${d.length - 1}</span>` : ""}` : '<span class="muted">—</span>';
}

function itemRow(i) {
  return `<tr class="jrow" data-id="${i.id}" tabindex="0">
    <td>${esc(fmtPub(i.published_at))}${i.date_is_collected ? '<div class="note">дата сбора</div>' : ""}</td>
    <td>${esc(i.group)}</td>
    <td>${link(i.url, i.source_name)} <span class="muted">↗</span></td>
    <td>${esc(i.title || "(без заголовка)")}${i.needs_review ? ' <span class="chip review">проверить</span>' : ""}${editedChip(i)}${i.critical_pending ? ' <span class="chip critical">критично, ожидает оценки модели</span>' : ""}</td>
    <td>${catCell(i)}</td><td>${deptCell(i)}</td><td>${impactBadge(i)}</td><td>${toneCell(i)}</td><td>${st(i.status)}</td></tr>`;
}

function sortHead(key, label) {
  const on = sortKey === key;
  return `<th class="sortable${on ? " on" : ""}" data-sort="${key}" title="Сортировать">${label}${on ? (sortOrder === "asc" ? " ▲" : " ▼") : ""}</th>`;
}

async function loadItems(page) {
  currentPage = page;
  openId = null;
  const q = filterQuery();
  document.getElementById("csv-link").href = "/api/journal/items.csv?" + q.toString();
  q.set("page", page);
  const r = await api("/api/journal/items?" + q.toString());
  document.getElementById("items-count").textContent = `Найдено материалов: ${r.total}`;
  const demoEmpty = APP.mode === "demo" ? "Демо-режим: живой сбор выключен, спарсенных материалов нет. Запустите сайт с флагом --mode live." : "Материалов по этим фильтрам нет.";
  document.getElementById("items-box").innerHTML = r.items.length
    ? `<table class="jt"><tr>${sortHead("date", "Дата публикации")}<th>Группа</th><th>Источник</th><th>Заголовок</th><th>Категория</th><th>Подразделения</th>${sortHead("impact", "Влияние")}<th>Тон</th><th>Статус</th></tr>${r.items.map(itemRow).join("")}</table>`
    : `<p class="muted">${demoEmpty}</p>`;
  document.querySelectorAll("#items-box th.sortable").forEach(th => th.addEventListener("click", () => {
    const k = th.dataset.sort;
    if (sortKey === k) sortOrder = sortOrder === "desc" ? "asc" : "desc"; else { sortKey = k; sortOrder = "desc"; }
    loadItems(1).catch(console.error);
  }));
  document.querySelectorAll("#items-box tr.jrow").forEach(tr => {
    const toggle = e => { if (e.target.closest("a")) return; toggleRow(tr).catch(console.error); };
    tr.addEventListener("click", toggle);
    tr.addEventListener("keydown", e => { if (e.key === "Enter") toggle(e); });
  });
  document.getElementById("pager").innerHTML = r.pages > 1
    ? `<button ${r.page <= 1 ? "disabled" : ""} onclick="loadItems(${r.page - 1})">← Назад</button><span>Страница ${r.page} из ${r.pages}</span><button ${r.page >= r.pages ? "disabled" : ""} onclick="loadItems(${r.page + 1})">Вперёд →</button>` : "";
}

async function toggleRow(tr) {
  const id = tr.dataset.id;
  document.querySelectorAll("#items-box tr.jdetail").forEach(x => x.remove());   // одновременно открыта одна строка
  document.querySelectorAll("#items-box tr.jrow.open").forEach(x => x.classList.remove("open"));
  if (openId === id) { openId = null; return; }
  openId = id;
  tr.classList.add("open");
  const d = document.createElement("tr");
  d.className = "jdetail";
  d.innerHTML = '<td colspan="9"><div class="jpanel"><p class="muted">Загрузка…</p></div></td>';
  tr.after(d);
  try {
    const it = await api("/api/journal/items/" + id);
    if (openId === id) d.querySelector(".jpanel").innerHTML = panelHtml(it);
    wirePanel(d);
  } catch (e) { d.querySelector(".jpanel").innerHTML = `<p class="error">${esc(e.message)}</p>`; }
}

function jcats(sc) {
  return '<div class="cats">' + CATS.map(c => {
    const v = sc.cats[c] || 0, main = sc.relevant && sc.main_category === c;
    return `<span${main ? ' class="is-main"' : ""}>${esc(APP.catLabels[c])}</span><div class="bar"><i style="width:${v * 20}%; background:${cssVar("--cat-" + c)}"></i></div><b>${v}</b>`;
  }).join("") + "</div>";
}

function scoreBlocks(it, sc, fromOriginal) {
  const noRel = !sc.relevant;
  return `<div class="jblock"><h3>Оценка${fromOriginal ? " (исходной новости)" : ""}</h3>
      <p>Касается компании: <b>${sc.relevant ? "да" : "нет"}</b> · тон: <b class="${sc.tone === "positive" ? "pos" : sc.tone === "negative" ? "neg" : "zero"}">${esc(sc.tone_label)}</b></p>
      <div class="jbig ${signClass(sc.impact)}">${signed(sc.impact)}</div><div class="muted small">влияние на компанию, −5…+5</div>
      ${noRel ? '<p class="small muted">Оценка 0 по всем пунктам: новость не касается компании.</p>' : ""}
      ${jcats(sc)}
      ${noRel ? "" : deptBlock(sc.departments_detail)}
      <p>${esc(sc.explanation)}</p></div>
    <div class="jblock"><h3>Как получена оценка</h3>
      <p class="small"><b>${esc(sc.model_label)}</b> · метод: ${esc(sc.method)} · уверенность: <b>${esc(sc.confidence)}</b>${sc.needs_review ? ' <span class="chip review">требует проверки</span>' : ""}</p>
      ${sc.prefilter ? `<p class="small muted">Модель не запускалась: ${esc(sc.prefilter)}.</p>` : `<p class="small muted">${sc.llm_status ? `Статус события по версии модели: ${esc(sc.llm_status)}. ` : ""}${sc.llm_latency_s ? `Время ответа: ${sc.llm_latency_s} с. ` : ""}${sc.llm_build ? `llama.cpp ${esc(sc.llm_build)}, подсказка ${esc(sc.prompt_version)}.` : ""}</p>`}
      ${sc.review_reasons.length ? `<p class="small muted">Причина проверки: ${esc(sc.review_reasons.join("; "))}</p>` : ""}
      ${sc.rule_applied ? `<p class="small"><b>Правило поправило ответ модели:</b> ${esc({ critical: "критическое событие", reversal: "разворот", gate: "ограничение по месту" }[sc.rule_applied] || sc.rule_applied)}. Ответ модели до правил: влияние ${signed((sc.model_answer || {}).impact || 0)}.</p>` : ""}
      ${sc.prefilter ? "" : `<h3>Примеры из эталона, которые видела модель</h3>${examplesTable(sc.examples)}`}</div>`;
}

function collectBlock(it) {
  const dups = (it.duplicates || []).map(d => `<li>${link(d.url, d.source)} — ${esc(d.title)} <span class="muted">${esc(fmtPub(d.published_at))}</span></li>`).join("");
  return `<div class="jblock"><h3>Сбор</h3>
    <p class="small"><b>Статья:</b> ${link(it.url, it.url)}</p>
    <p class="small">Источник: <b>${esc(it.source_name)}</b> · группа: ${esc(it.group)}</p>
    <p class="small">Опубликовано: ${esc(fmtPub(it.published_at))}${it.date_is_collected ? ' <span class="muted">(это дата сбора: источник не указал дату публикации)</span>' : ""} · собрано: ${esc(fmtPub(it.collected_at))}</p>
    ${dups ? `<p class="small"><b>Другие СМИ о том же событии (${it.duplicates.length}):</b></p><ul class="small">${dups}</ul>` : ""}
    ${it.event_url ? `<p><a class="btn ghost" href="${esc(it.event_url)}">Открыть карточку события</a></p>` : ""}
    ${it.text ? `<p><button type="button" class="btn ghost" data-act="text">Показать текст</button></p><p class="jtext" hidden>${esc(it.text)}</p>` : ""}</div>`;
}

function panelHtml(it) {
  let head = "", body = "";
  if (it.status === "duplicate" && it.original) {
    head = `<div class="jblock jwide"><p><span class="st duplicate">дубль</span> ${esc(it.reason)}</p>
      <p>Исходная новость: ${link(it.original.url, it.original.title)} <span class="muted">(${esc(it.original.source)})</span> · <a href="${esc(it.original.event_url)}">карточка события</a></p></div>`;
  } else if (it.status !== "scored" && !it.score) {
    head = `<div class="jblock jwide"><p><b>${esc(it.status_label)}.</b> ${esc(it.reason)}</p></div>`;
  }
  if (it.score) body = scoreBlocks(it, it.score, it.status === "duplicate");
  return head + body + collectBlock(it) + editPanel(it);
}

// Исправление оценки: кто и когда исправил, пометка «модель обновилась», кнопка (роли Руководство и Аналитик; у дублей — к исходной новости)
function editPanel(it) {
  const sc = it.score || {};
  const note = sc.assessment_source && sc.assessment_source !== "model"
    ? `<p class="small">${editedChip({ ...sc, edited_by: sc.edited_by, edited_at: sc.edited_at })} ${esc(sc.edited_by || "")}, ${esc(fmtDay(sc.edited_at))}${sc.edit_reason ? " — " + esc(sc.edit_reason) : ""}</p>
       <p class="small muted">Оценка модели: влияние ${signed((sc.model_values || {}).impact || 0)}, ${(sc.model_values || {}).relevant ? "касается" : "не касается"}. Выше — итоговая оценка.</p>` : "";
  const target = it.edit_target;
  const btn = canEdit() && it.score && target ? `<p><a class="btn ghost" href="/item/${target}/edit">Исправить оценку${it.dup_of ? " исходной новости" : ""}</a></p>` : "";
  return note || btn ? `<div class="jblock"><h3>Исправление оценки</h3>${note}${btn}</div>` : "";
}

function wirePanel(row) {
  const b = row.querySelector('[data-act="text"]');
  if (b) b.addEventListener("click", () => {
    const t = row.querySelector(".jtext");
    t.hidden = !t.hidden;
    b.textContent = t.hidden ? "Показать текст" : "Скрыть текст";
  });
}

async function loadIndicators() {
  const r = await api("/api/journal/indicators");
  const rows = r.items.map(i => `<tr><td>${esc(fmtTime(i.ts))}</td><td>${esc(i.indicator)}</td><td>${link(i.request_url, i.source_name)}${i.manual ? ' <span class="chip review">ручной ввод</span>' : ""}</td>
    <td>${i.value == null ? "—" : Number(i.value).toLocaleString("ru-RU", { maximumFractionDigits: 3 })} <span class="muted small">${esc(i.unit || "")}</span></td>
    <td>${esc(i.value_date || "—")}</td><td>${st(i.status)}${i.error_message ? `<div class="note">${esc(i.error_message.slice(0, 140))}</div>` : ""}</td></tr>`).join("");
  document.getElementById("ind-box").innerHTML = r.items.length
    ? `<table><tr><th>Запрос</th><th>Показатель</th><th>Источник</th><th>Значение</th><th>Дата значения</th><th>Статус</th></tr>${rows}</table>`
    : '<p class="muted">Запросов показателей пока не было.</p>';
}

document.querySelectorAll("#tabs button").forEach(b => b.addEventListener("click", () => showTab(b.dataset.tab)));
document.getElementById("jf").addEventListener("submit", e => { e.preventDefault(); loadItems(1).catch(console.error); });
document.getElementById("jf-reset").addEventListener("click", () => { document.getElementById("jf").reset(); sortKey = "date"; sortOrder = "desc"; loadItems(1).catch(console.error); });
showTab(["sources", "items", "indicators"].includes(location.hash.slice(1)) ? location.hash.slice(1) : "sources");
