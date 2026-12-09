// Журнал сбора: источники (состояние сейчас), материалы (что спарсили), показатели (история запросов).
const ST = {
  ok: "ок", partial: "частично", error: "ошибка", robots_denied: "запрещено robots.txt", no_access: "нет доступа", disabled: "выключен",
  pending: "ещё не запускался", running: "выполняется", scored: "оценено", duplicate: "дубль", already_seen: "уже было",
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

function filterQuery() {
  const fd = new FormData(document.getElementById("jf"));
  const q = new URLSearchParams();
  for (const k of ["source", "group", "status", "from", "to"]) if (fd.get(k)) q.set(k, fd.get(k));
  if (fd.get("relevant")) q.set("relevant", 1);
  return q;
}

async function loadItems(page) {
  currentPage = page;
  const q = filterQuery();
  document.getElementById("csv-link").href = "/api/journal/items.csv?" + q.toString();
  q.set("page", page);
  const r = await api("/api/journal/items?" + q.toString());
  document.getElementById("items-count").textContent = `Найдено материалов: ${r.total}`;
  const rows = r.items.map(i => {
    let extra = "";
    if (i.status === "scored" || i.status === "not_relevant") {
      extra = i.news_id && i.status === "scored" ? `<b class="${signClass(i.impact)}">${signed(i.impact)}</b> · <a href="/event/${i.news_id}">карточка события</a>` : (i.impact != null ? signed(i.impact) : "");
    } else if (i.status === "duplicate") {
      extra = `<a href="/event/${i.dup_of}">исходное событие</a>`;
    }
    return `<tr><td>${esc(fmtTime(i.collected_at))}</td><td>${esc((i.published_at || "").slice(0, 10))}</td><td>${esc(i.source_name)}</td>
      <td>${link(i.url, i.title || i.url)}${i.note ? `<div class="note">${esc(i.note)}</div>` : ""}</td><td>${st(i.status)}</td><td>${extra}</td></tr>`;
  }).join("");
  document.getElementById("items-box").innerHTML = r.items.length
    ? `<table><tr><th>Собрано</th><th>Опубликовано</th><th>Источник</th><th>Заголовок (ссылка на первоисточник)</th><th>Статус</th><th>Результат</th></tr>${rows}</table>`
    : '<p class="muted">Материалов по этим фильтрам нет.</p>';
  document.getElementById("pager").innerHTML = r.pages > 1
    ? `<button ${r.page <= 1 ? "disabled" : ""} onclick="loadItems(${r.page - 1})">← Назад</button><span>Страница ${r.page} из ${r.pages}</span><button ${r.page >= r.pages ? "disabled" : ""} onclick="loadItems(${r.page + 1})">Вперёд →</button>` : "";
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
showTab(["sources", "items", "indicators"].includes(location.hash.slice(1)) ? location.hash.slice(1) : "sources");
