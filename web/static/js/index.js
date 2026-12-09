// Главная: индекс, «почему», график 30 дней, вклады, показатели, топ событий.
let chartIndex, chartContrib;

function eventLine(e) {
  return `<div class="event ${severity(e.impact)}"><div class="head" onclick="location.href='/event/${e.id}'"><span class="impact ${signClass(e.impact)}">${signed(e.impact)}</span><span class="title">${esc(e.title)}</span></div><div class="muted small">${esc(e.published_at.slice(0, 10))} · ${esc(e.source)} · ${sourceLink(e)}</div></div>`;
}

async function loadIndex() {
  if (!document.getElementById("score")) return;   // в этой роли панели индекса на странице нет
  const d = await api("/api/index?days=30");
  document.getElementById("asof").textContent = "на " + d.as_of;
  const sc = document.getElementById("score");
  sc.textContent = signed(d.current, 1);
  sc.className = "score zone-" + d.zone;
  const z = document.getElementById("zone");
  z.textContent = zoneName(d.zone);
  z.className = "chip " + d.zone;
  const dl = document.getElementById("delta");
  dl.textContent = (d.delta_day >= 0 ? "▲ " : "▼ ") + signed(d.delta_day, 2) + " за сутки";
  dl.className = "delta small " + (d.delta_day >= 0 ? "up" : "down");
  const d7 = document.getElementById("delta7");   // изменение за 7 дней — из той же истории индекса, без новых расчётов
  if (d7 && d.history.length > 7) {
    const diff = d.current - d.history[d.history.length - 8].value;
    d7.textContent = (diff >= 0 ? "▲ " : "▼ ") + signed(diff, 2) + " за 7 дней";
    d7.className = "delta small " + (diff >= 0 ? "up" : "down");
  }
  document.getElementById("why").innerHTML = d.why.length ? d.why.map(w =>
    `<li><span>${esc(w.label)}</span><b class="${signClass(w.value)}">${signed(w.value, 2)}</b></li>`).join("") : '<li class="muted">Нет значимых вкладов</li>';

  const labels = d.history.map(h => h.ts.slice(0, 10));
  const values = d.history.map(h => +h.value.toFixed(3));
  const markerDays = {};
  d.markers.forEach(m => { (markerDays[m.day] = markerDays[m.day] || []).push(m); });
  const markers = labels.map((l, i) => markerDays[l] ? values[i] : null);
  if (chartIndex) chartIndex.destroy();
  chartIndex = new Chart(document.getElementById("chart-index"), {
    type: "line",
    data: { labels, datasets: [
      { label: "Индекс", data: values, borderColor: cssVar("--chart-line"), backgroundColor: cssVar("--chart-line"), tension: .25, pointRadius: 2, pointHoverRadius: 6, borderWidth: 2 },
      { label: `События |влияние| ≥ ${APP.marker}`, data: markers, showLine: false, pointStyle: "triangle", pointRadius: 8, pointHoverRadius: 10, borderColor: cssVar("--chart-marker"), backgroundColor: cssVar("--chart-marker") },
    ] },
    options: {
      responsive: true, maintainAspectRatio: false, interaction: { mode: "nearest", intersect: false },
      scales: {
        y: { suggestedMin: -5, suggestedMax: 5, grid: { color: cssVar("--chart-grid") }, ticks: { color: cssVar("--chart-text") } },
        x: { grid: { display: false }, ticks: { color: cssVar("--chart-text"), maxTicksLimit: 8 } },
      },
      plugins: { legend: { labels: { color: cssVar("--chart-text") } } },
      onClick: (evt, els, chart) => {
        const p = chart.getElementsAtEventForMode(evt, "nearest", { intersect: false }, true);
        if (p.length) showDay(labels[p[0].index]);
      },
    },
  });
  loadContrib(d.history.length ? d.history[d.history.length - 1].ts : null);
}

async function showDay(day) {
  const box = document.getElementById("day-events");
  box.innerHTML = '<span class="muted">Загрузка…</span>';
  const r = await api(`/api/events?from=${day}&to=${day}&limit=20&role=${encodeURIComponent(APP.role)}`);
  box.innerHTML = `<h3>События ${esc(day)}</h3>` + (r.items.length ? r.items.map(eventLine).join("") : '<p class="muted">В этот день значимых событий нет.</p>');
  loadContrib(day);
}

async function loadContrib(ts) {
  const c = await api("/api/contributions" + (ts ? "?date=" + encodeURIComponent(ts) : ""));
  const sumEl = document.getElementById("contrib-sum");
  if (sumEl) sumEl.textContent = `на ${String(c.ts).slice(0, 10)}: сумма вкладов = ${signed(c.sum, 2)}`;
  if (!document.getElementById("chart-contrib")) return;   // у руководства вклады показаны списком (roles.js), у аналитика — таблицей
  const items = c.items.filter(i => Math.abs(i.value) > 0.005).sort((a, b) => Math.abs(b.value) - Math.abs(a.value)).slice(0, 10);
  items.sort((a, b) => b.value - a.value);
  if (chartContrib) chartContrib.destroy();
  chartContrib = new Chart(document.getElementById("chart-contrib"), {
    type: "bar",
    data: { labels: items.map(i => (i.kind === "indicator" ? "▣ " : "") + (i.label.length > 48 ? i.label.slice(0, 47) + "…" : i.label)),
            datasets: [{ data: items.map(i => +i.value.toFixed(3)), backgroundColor: items.map(i => i.value >= 0 ? cssVar("--color-opportunity") : cssVar("--color-risk")) }] },
    options: { indexAxis: "y", responsive: true, maintainAspectRatio: false,
      plugins: { legend: { display: false }, tooltip: { callbacks: { label: ctx => signed(ctx.parsed.x, 2) } } },
      scales: { x: { grid: { color: cssVar("--chart-grid") }, ticks: { color: cssVar("--chart-text") } }, y: { ticks: { color: cssVar("--chart-text") }, grid: { display: false } } } },
  });
}

function tileSource(i) {
  const s = i.source;
  if (!s) return i.is_demo ? '<div class="muted small">источник: демо-данные</div>' : "";
  const link = s.url && /^https?:/.test(s.url) ? `<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.source)}</a>` : esc(s.source);
  const flag = s.manual ? ' <span class="chip review">ручной ввод</span>' : s.status === "error" ? ' <span class="chip review">нет данных</span>' : "";
  if (i.value == null) return `<div class="muted small">источник: ${link}${flag}<br>${esc((s.error || "значения нет").slice(0, 110))}</div>`;
  return `<div class="muted small">источник: ${link}${flag}<br>значение на ${esc(s.value_date || "—")}, запрос ${esc(fmtTime(s.ts))}${s.status === "error" ? "; последний запрос не удался, показано прошлое значение" : ""}</div>`;
}

async function loadTiles() {
  if (!document.getElementById("tiles")) return;
  const d = await api("/api/indicators");
  document.getElementById("tiles").innerHTML = d.items.map(i => `
    <div class="card tile"><div class="label">${esc(i.label)}${i.is_demo ? ' <span class="chip demo">демо</span>' : ""}</div>
      <div class="value">${i.value == null ? "—" : Number(i.value).toLocaleString("ru-RU", { maximumFractionDigits: 2 })} <span class="small muted">${esc(i.unit)}</span></div>
      <div class="small ${signClass(i.score)}">оценка ${signed(i.score, 1)}</div>
      ${i.stale ? `<div class="stale">данные от ${esc(i.ts || "—")}</div>` : `<div class="muted small">обновлено ${esc(i.ts)}</div>`}
      ${tileSource(i)}</div>`).join("");
}

async function loadTop() {
  if (!document.getElementById("top-events")) return;
  const r = await api("/api/events?limit=5");
  document.getElementById("top-events").innerHTML = r.items.length ? r.items.map(eventLine).join("") : '<p class="muted">Событий пока нет.</p>';
}

// «Кого касается сейчас»: службы по сумме |влияния| событий за 7 дней; топ-8, остальные по кнопке
async function loadDepts() {
  const box = document.getElementById("dept-now");
  if (!box) return;
  const r = await api("/api/departments/summary?days=7");
  const active = r.items.filter(d => d.events > 0);
  const row = d => `<a class="dept-row" href="/feed?dept=${encodeURIComponent(d.id)}"><span class="tag">${esc(d.name)}</span> <span class="muted small">событий: <b>${d.events}</b> · сумма |влияния|: <b>${d.impact_sum}</b></span></a>`;
  if (!active.length) { box.innerHTML = '<p class="muted">За последние 7 дней событий, затрагивающих подразделения, нет.</p>'; return; }
  const top = active.slice(0, 8), rest = active.slice(8);
  box.innerHTML = `<div class="dept-list">${top.map(row).join("")}</div>` + (rest.length
    ? `<div class="dept-list" id="dept-rest" hidden>${rest.map(row).join("")}</div><p><button type="button" class="btn ghost" id="dept-more">Показать остальные (${rest.length})</button></p>` : "");
  const b = document.getElementById("dept-more");
  if (b) b.addEventListener("click", () => { const x = document.getElementById("dept-rest"); x.hidden = !x.hidden; b.textContent = x.hidden ? `Показать остальные (${rest.length})` : "Скрыть"; });
}

loadIndex().catch(e => { const s = document.getElementById("score"); if (s) s.textContent = "ошибка"; console.error(e); });
loadTiles().catch(console.error);
loadTop().catch(console.error);
loadDepts().catch(console.error);
