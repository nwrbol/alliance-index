// Дашборды (BI): срезы сверху → плитки → графики, фильтрующие друг друга по клику → таблица. Все цифры считает сервер (/api/dashboard),
// здесь только состояние срезов (в адресе), отрисовка и обработка кликов. Цвета берутся из токенов фирменного стиля (CSS-переменные).
const ROLE = APP.role, ANALYST = ROLE === "analyst";
const DOM = id => document.getElementById(id);
const LIST_KEYS = ["cat", "dept", "tone", "source", "lang", "impact", "asrc"];
const ASRC = [{ id: "model", label: "Модель" }, { id: "manual", label: "Вручную" }];   // источник оценки (срез Аналитика)
let S = null, DATA = null, TABLE = { sort: "", order: "desc", page: 1 };
const charts = {};
let reqSeq = 0;

// ---------------------------------------------------------------- состояние и адрес
function stateFromUrl() {
  const q = new URLSearchParams(location.search);
  const s = { dataset: q.get("dataset") === "archive" ? "archive" : "live", from: q.get("from") || "", to: q.get("to") || "", critical: q.get("critical") === "1",
              irrelevant: q.get("irrelevant") === "1", heat: q.get("heat") === "count" ? "count" : "neg" };
  LIST_KEYS.forEach(k => { s[k] = (q.get(k) || "").split(",").map(x => x.trim()).filter(Boolean); });
  TABLE = { sort: q.get("sort") || "", order: q.get("order") || "desc", page: Math.max(parseInt(q.get("page") || "1", 10) || 1, 1) };
  return s;
}
function queryString(withTable) {
  const q = new URLSearchParams();
  if (S.dataset !== "live") q.set("dataset", S.dataset);
  if (S.from) q.set("from", S.from);
  if (S.to) q.set("to", S.to);
  LIST_KEYS.forEach(k => { if (S[k].length) q.set(k, S[k].join(",")); });
  if (S.critical) q.set("critical", 1);
  if (S.irrelevant) q.set("irrelevant", 1);
  if (S.heat !== "neg") q.set("heat", S.heat);
  if (withTable) { if (TABLE.sort) { q.set("sort", TABLE.sort); q.set("order", TABLE.order); } if (TABLE.page > 1) q.set("page", TABLE.page); }
  return q;
}
function commit(push = true) {          // срез изменился: адрес + один запрос + перерисовка
  if (push) {
    const q = queryString(true);
    q.set("role", ROLE);
    history.pushState(null, "", "?" + q.toString());
  }
  refresh().catch(showError);
}
function setList(key, values) { S[key] = values; TABLE.page = 1; commit(); }
function toggle(key, value) {
  const i = S[key].indexOf(value);
  S[key] = i >= 0 ? S[key].filter(x => x !== value) : [...S[key], value];
  TABLE.page = 1; commit();
}
function setPeriod(from, to) { S.from = from; S.to = to; TABLE.page = 1; commit(); }
function showError(e) { console.error(e); DOM("dash-hint").hidden = false; DOM("dash-hint").textContent = "Не удалось загрузить данные дашборда: " + e.message; document.body.classList.remove("dash-loading"); }

// ---------------------------------------------------------------- загрузка
async function refresh() {
  const my = ++reqSeq;
  DOM("dash-blocks").classList.add("loading");
  const q = queryString(false);
  const [data] = await Promise.all([api("/api/dashboard?" + q.toString())]);
  if (my !== reqSeq) return;                     // пришёл устаревший ответ
  DATA = data;
  render();
  DOM("dash-blocks").classList.remove("loading");
  loadTable(my).catch(showError);
}

function render() {
  const d = DATA;
  renderTop(d); renderFilters(d); renderChips(d); renderKpi(d);
  renderIndex(d); renderHeat(d); renderRisk(d);
  if (ANALYST) { renderTone(d); renderImpact(d); renderSources(d); renderLang(d); }
  const empty = d.total === 0;
  ["blk-heat", "blk-risk", "blk-tone", "blk-impact", "blk-sources", "blk-lang"].forEach(id => { const b = DOM(id); if (b) b.classList.toggle("empty", empty); });
  DOM("blk-index").classList.toggle("empty", !d.index.points.length);
}

function renderTop(d) {
  DOM("dataset-switch").innerHTML = d.datasets.map(x => `<button type="button" data-ds="${x.id}" class="${x.id === d.dataset ? "active" : ""}">${esc(x.title)}</button>`).join("");
  DOM("dataset-switch").querySelectorAll("button").forEach(b => b.addEventListener("click", () => { S.dataset = b.dataset.ds; S.from = S.to = ""; TABLE.page = 1; commit(); }));
  DOM("dataset-label").innerHTML = `Набор: <b>${esc(d.dataset_label)}</b>` + (d.dataset === "archive" ? ` · ${esc(d.range.min)} … ${esc(d.range.max)}` : "");
  const h = DOM("dash-hint");
  h.hidden = !d.hint; h.textContent = d.hint || "";
  document.title = `Дашборды · ${d.dataset_title} — Альянс Алтын`;
}

// ---------------------------------------------------------------- срезы (строка фильтров и чипы)
function chipRow(id, options, key, labelOf) {
  const el = DOM(id);
  if (!el) return;
  el.innerHTML = options.map(o => `<button type="button" class="chipbtn ${S[key].includes(o.id) ? "on" : ""}" data-v="${esc(o.id)}">${esc(labelOf(o))}</button>`).join("");
  el.querySelectorAll("button").forEach(b => b.addEventListener("click", () => toggle(key, b.dataset.v)));
}
function checkList(listId, summaryId, options, key, allText, labelOf) {
  const list = DOM(listId);
  if (!list) return;
  list.innerHTML = options.map(o => `<label class="check"><input type="checkbox" data-v="${esc(o.id)}" ${S[key].includes(o.id) ? "checked" : ""}> ${esc(labelOf(o))}</label>`).join("");
  list.querySelectorAll("input").forEach(i => i.addEventListener("change", () => toggle(key, i.dataset.v)));
  DOM(summaryId).textContent = S[key].length ? `Выбрано: ${S[key].length}` : allText;
}
function renderFilters(d) {
  const o = d.options, f = d.filters;
  DOM("f-from").value = f.from; DOM("f-to").value = f.to;
  DOM("f-from").min = DOM("f-to").min = d.range.min || ""; DOM("f-from").max = DOM("f-to").max = d.range.max || "";
  chipRow("f-cat", o.cat, "cat", x => x.label);
  checkList("f-dept-list", "f-dept-summary", o.dept, "dept", "Все службы", x => x.name);
  if (ANALYST) {
    chipRow("f-tone", o.tone, "tone", x => x.label);
    checkList("f-source-list", "f-source-summary", o.source, "source", "Все источники", x => `${x.id} (${x.count})`);
    chipRow("f-lang", o.lang, "lang", x => x.label);
    chipRow("f-asrc", ASRC, "asrc", x => x.label);
    DOM("f-irrelevant").checked = S.irrelevant;
  }
  DOM("f-critical").checked = S.critical;
  const days = Math.round((new Date(f.to) - new Date(f.from)) / 864e5) + 1;
  const full = d.range.min && f.from === d.range.min && f.to === d.range.max;
  DOM("period-presets").querySelectorAll("button").forEach(b => {
    const p = b.dataset.p;
    b.classList.toggle("on", p === "all" ? !!full : (!full && String(days) === p && f.to === d.range.max));
  });
}
function addChip(list, label, remove) { chipHandlers.push(remove); list.push(`<button type="button" class="dchip">${esc(label)} <span aria-hidden="true">×</span></button>`); }
let chipHandlers = [];
function renderChips(d) {
  const f = d.filters, parts = [];
  chipHandlers = [];
  const o = d.options;
  const nameOf = (list, id, key = "label") => (list.find(x => x.id === id) || {})[key] || id;
  S.cat.forEach(c => addChip(parts, nameOf(o.cat, c), () => toggle("cat", c)));
  S.dept.forEach(c => addChip(parts, nameOf(o.dept, c, "name"), () => toggle("dept", c)));
  S.tone.forEach(c => addChip(parts, nameOf(o.tone, c), () => toggle("tone", c)));
  S.source.forEach(c => addChip(parts, c, () => toggle("source", c)));
  S.lang.forEach(c => addChip(parts, nameOf(o.lang, c), () => toggle("lang", c)));
  S.impact.forEach(c => addChip(parts, "Влияние " + signed(+c), () => toggle("impact", c)));
  S.asrc.forEach(c => addChip(parts, "Оценка: " + nameOf(ASRC, c), () => toggle("asrc", c)));
  if (S.critical) addChip(parts, "Только критические", () => { S.critical = false; commit(); });
  if (S.irrelevant) addChip(parts, "С нерелевантными", () => { S.irrelevant = false; commit(); });
  if (S.from || S.to) addChip(parts, `Период ${fmtDate(f.from)} — ${fmtDate(f.to)}`, () => { S.from = S.to = ""; commit(); });
  const box = DOM("dash-chips");
  box.innerHTML = parts.join("") + (parts.length ? '<button type="button" class="btn ghost dreset" id="reset-all">Сбросить всё</button>' : "");
  box.querySelectorAll(".dchip").forEach((b, i) => b.addEventListener("click", chipHandlers[i]));
  const r = DOM("reset-all");
  if (r) r.addEventListener("click", () => { S = { ...S, from: "", to: "", cat: [], dept: [], tone: [], source: [], lang: [], impact: [], asrc: [], critical: false, irrelevant: false }; TABLE.page = 1; commit(); });
}

// ---------------------------------------------------------------- плитки
function fmtDate(s) { const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(s || ""); return m ? `${m[3]}.${m[2]}.${m[1]}` : (s || ""); }
const f1 = v => v == null ? "—" : Number(v).toLocaleString("ru-RU", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
function deltaHtml(v, digits = 0, unit = "", good = null) {
  if (v == null) return '<span class="kdelta muted">нет предыдущего периода</span>';
  const up = v > 0, flat = Math.abs(v) < 1e-9;
  const cls = flat ? "" : good === null ? "" : ((up === good) ? "up" : "down");
  return `<span class="kdelta ${cls}">${flat ? "■" : up ? "▲" : "▼"} ${signed(v, digits)}${unit} к прошлому периоду</span>`;
}
function renderKpi(d) {
  const k = d.kpi, ix = k.index;
  const tiles = [
    { id: "index", label: "Индекс", val: ix.value == null ? "—" : signed(ix.value, 2), cls: ix.zone ? "zone-" + ix.zone : "",
      sub: ix.value == null ? "" : `<span class="kdelta ${ix.delta > 0 ? "up" : ix.delta < 0 ? "down" : ""}">${ix.delta > 0 ? "▲" : ix.delta < 0 ? "▼" : "■"} ${signed(ix.delta || 0, 2)} к началу периода</span> · ${esc(zoneName(ix.zone))}` },
    { id: "news", label: "Новостей о компании", val: k.news.value, sub: deltaHtml(k.news.delta) },
    { id: "neg", label: "Доля негатива", val: k.neg_share.value == null ? "—" : f1(k.neg_share.value) + "%", sub: deltaHtml(k.neg_share.delta, 1, " п.п.", false) },
    { id: "crit", label: "Критических событий", val: k.critical.value, sub: deltaHtml(k.critical.delta, 0, "", false), click: true },
    { id: "mean", label: "Среднее влияние", val: k.mean_impact.value == null ? "—" : signed(k.mean_impact.value, 1), sub: deltaHtml(k.mean_impact.delta, 1, "", true) },
    { id: "busy", label: "Самая нагруженная служба", val: k.busiest.value ? esc(k.busiest.value.name) : "—", small: true, click: !!k.busiest.value,
      sub: k.busiest.value ? `сумма |влияния| по негативным: <b>${k.busiest.value.sum}</b>` : "негативных новостей нет" },
  ];
  DOM("kpi-panel").innerHTML = tiles.map(t => `<div class="kpi ${t.click ? "clickable" : ""}" data-k="${t.id}" ${t.click ? 'role="button" tabindex="0"' : ""}>
      <div class="klabel">${t.label}</div><div class="kval ${t.small ? "small" : ""} ${t.cls || ""}">${t.val}</div><div class="ksub">${t.sub}</div></div>`).join("");
  const crit = DOM("kpi-panel").querySelector('[data-k="crit"]'), busy = DOM("kpi-panel").querySelector('[data-k="busy"]');
  const act = (el, fn) => { el.addEventListener("click", fn); el.addEventListener("keydown", e => { if (e.key === "Enter") fn(); }); };
  act(crit, () => { S.critical = true; TABLE.page = 1; commit(); });
  if (k.busiest.value) act(busy, () => { S.dept = [k.busiest.value.id]; TABLE.page = 1; commit(); });
}

// ---------------------------------------------------------------- график 1: индекс
function pointIndexFor(dateStr, labels) { let i = labels.findIndex(l => l >= dateStr); return i < 0 ? labels.length - 1 : i; }
const zonePlugin = {
  id: "zones",
  beforeDraw(chart) {
    const z = chart.options.plugins.zones;
    if (!z) return;
    const { ctx, chartArea: a, scales: { y } } = chart;
    const band = (lo, hi, color, alpha) => { const y1 = y.getPixelForValue(Math.min(hi, y.max)), y2 = y.getPixelForValue(Math.max(lo, y.min)); if (y2 > y1) { ctx.save(); ctx.globalAlpha = alpha; ctx.fillStyle = color; ctx.fillRect(a.left, y1, a.right - a.left, y2 - y1); ctx.restore(); } };
    band(z.zones.good, 99, cssVar("--zone-good"), .10); band(z.zones.warn, z.zones.good, cssVar("--zone-neutral"), .06);
    band(z.zones.bad, z.zones.warn, cssVar("--zone-warn"), .16); band(-99, z.zones.bad, cssVar("--zone-bad"), .12);
  },
  afterDraw(chart) {
    const o = chart.options.plugins.zones;
    if (!o) return;
    const { ctx, chartArea: a, scales: { x } } = chart;
    (o.incomplete || []).forEach(r => {     // серая полоса: показатели неполные
      const i1 = pointIndexFor(r.from, o.labels), i2 = Math.max(o.labels.findLastIndex(l => l <= r.to), i1);
      const x1 = x.getPixelForValue(i1), x2 = x.getPixelForValue(i2);
      ctx.save(); ctx.globalAlpha = .45; ctx.fillStyle = cssVar("--color-text-faint"); ctx.fillRect(x1, a.bottom - 6, Math.max(x2 - x1, 2), 6); ctx.restore();
    });
    const s = chart._sel;
    if (s && s.x1 != null) {
      ctx.save(); ctx.globalAlpha = .18; ctx.fillStyle = cssVar("--color-primary"); ctx.fillRect(Math.min(s.x0, s.x1), a.top, Math.abs(s.x1 - s.x0), a.bottom - a.top); ctx.restore();
    }
  },
};
function mixHex(a, b, t) {
  const p = h => { h = h.trim().replace("#", ""); return [0, 2, 4].map(i => parseInt(h.slice(i, i + 2), 16)); };
  const A = p(a), B = p(b), m = A.map((v, i) => Math.round(v + (B[i] - v) * t));
  return "#" + m.map(v => v.toString(16).padStart(2, "0")).join("");
}
function enableDragSelect(chart) {
  const cv = chart.canvas;
  const idxAt = px => Math.max(0, Math.min(chart._pts.length - 1, Math.round(chart.scales.x.getValueForPixel(px))));
  cv.addEventListener("mousedown", e => { const r = cv.getBoundingClientRect(), x = e.clientX - r.left; if (x >= chart.chartArea.left && x <= chart.chartArea.right) chart._sel = { x0: x, x1: null }; });
  cv.addEventListener("mousemove", e => { if (chart._sel) { chart._sel.x1 = e.clientX - cv.getBoundingClientRect().left; chart.draw(); } });
  window.addEventListener("mouseup", () => {
    const s = chart._sel; chart._sel = null;
    if (!s || s.x1 == null || Math.abs(s.x1 - s.x0) < 6) { chart.draw(); return; }
    const i = idxAt(Math.min(s.x0, s.x1)), j = idxAt(Math.max(s.x0, s.x1)), pts = chart._pts;
    const from = i > 0 ? addDays(pts[i - 1].date, 1) : DATA.filters.from;
    chart.draw();
    setPeriod(from < DATA.filters.from ? DATA.filters.from : from, pts[j].date);
  });
}
function addDays(s, n) { const d = new Date(s + "T00:00:00Z"); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); }

function renderIndex(d) {
  const ix = d.index, pts = ix.points, labels = pts.map(p => p.date);
  DOM("index-sub").textContent = `шаг: ${{ day: "дни", week: "недели", month: "месяцы" }[d.step]} · выделите участок мышью, чтобы задать период`;
  DOM("index-note").textContent = d.index_note;
  const markers = labels.map(() => null), titles = labels.map(() => []);
  ix.markers.forEach(m => { const i = pointIndexFor(m.date, labels); if (i >= 0 && labels.length) { markers[i] = pts[i].value; titles[i].push(`${m.title} (${signed(m.impact)})`); } });
  const datasets = [
    { label: "Индекс", data: pts.map(p => +p.value.toFixed(3)), borderColor: cssVar("--chart-line"), backgroundColor: cssVar("--chart-line"), tension: .2, pointRadius: pts.length > 90 ? 0 : 2, borderWidth: 2, yAxisID: "y", order: 2 },
    { label: "Критические события", data: markers, showLine: false, pointStyle: "triangle", pointRadius: 7, pointHoverRadius: 9, borderColor: cssVar("--color-risk"), backgroundColor: cssVar("--color-risk"), yAxisID: "y", order: 1 },
  ];
  const ov = ANALYST ? (document.querySelector('input[name="overlay"]:checked') || {}).value : "";
  const ovData = ov && d.overlay[ov];
  if (ovData) {
    const m = {}; ovData.points.forEach(p => { m[p.date] = p.value; });
    let last = null; const vals = labels.map(l => { if (m[l] != null) last = m[l]; return last; });
    datasets.push({ label: `${ovData.label}, ${ovData.unit}`, data: vals, borderColor: cssVar("--color-text-muted"), borderDash: [5, 4], pointRadius: 0, borderWidth: 1.5, yAxisID: "y2", order: 3 });
  }
  if (ANALYST) {                                   // переключатель наложения активен, только если показатель есть в данных
    document.querySelectorAll('input[name="overlay"]').forEach(i => { if (i.value) { const has = !!d.overlay[i.value]; i.disabled = !has; i.closest("label").title = has ? "" : "Нет данных этого показателя за период"; } });
  }
  const opts = {
    responsive: true, maintainAspectRatio: false, animation: false, interaction: { mode: "index", intersect: false },
    scales: { y: { suggestedMin: -5, suggestedMax: 5, grid: { color: cssVar("--chart-grid") }, ticks: { color: cssVar("--chart-text") } },
              x: { grid: { display: false }, ticks: { color: cssVar("--chart-text"), maxTicksLimit: 10, callback(v) { return fmtDate(this.getLabelForValue(v)).slice(0, d.step === "month" ? 10 : 5); } } },
              y2: { display: !!ovData, position: "right", grid: { display: false }, ticks: { color: cssVar("--chart-text") } } },
    plugins: { legend: { labels: { color: cssVar("--chart-text") } }, zones: { zones: ix.zones, incomplete: ix.incomplete, labels },
               tooltip: { callbacks: { title: items => fmtDate(labels[items[0].dataIndex]), label: c => c.datasetIndex === 1 ? titles[c.dataIndex].join(" | ") : `${c.dataset.label}: ${c.dataset.yAxisID === "y2" ? f1(c.parsed.y) : signed(c.parsed.y, 2)}`,
                                       afterBody: items => { const p = pts[items[0].dataIndex]; return p ? [`N = ${signed(p.n_part, 2)}, P = ${signed(p.p_part, 2)}`] : []; } },
                          filter: c => c.datasetIndex !== 1 || c.raw != null } },
  };
  let c = charts.index;
  if (!c) { c = charts.index = new Chart(DOM("chart-index"), { type: "line", data: { labels, datasets }, options: opts, plugins: [zonePlugin] }); enableDragSelect(c); }
  else { c.data.labels = labels; c.data.datasets = datasets; c.options = opts; c.update("none"); }
  c._pts = pts;
}

// ---------------------------------------------------------------- график 2: тепловая карта (HTML/CSS, без плагинов Chart.js)
function renderHeat(d) {
  const h = d.heatmap, el = DOM("heatmap");
  DOM("heat-switch").querySelectorAll("button").forEach(b => b.classList.toggle("active", b.dataset.h === h.mode));
  const n = h.periods.length;
  const unit = h.mode === "count" ? "новостей" : "негативного влияния";
  el.style.setProperty("--cols", n);
  const head = `<div class="hm-corner"></div>` + h.periods.map((p, i) => `<div class="hm-col" title="${esc(fmtDate(p.start))} — ${esc(fmtDate(p.end))}">${i % Math.ceil(n / 12) === 0 ? esc(p.label) : ""}</div>`).join("");
  const rows = h.rows.map(r => `<button type="button" class="hm-name ${S.dept.includes(r.id) ? "on" : ""}" data-d="${esc(r.id)}" title="${esc(r.name)}">${esc(r.name)}</button>` +
    r.cells.map((c, i) => {
      const t = h.max ? c.value / h.max : 0, p = h.periods[i];
      return `<button type="button" class="hm-cell" data-d="${esc(r.id)}" data-i="${i}" style="background: color-mix(in srgb, var(--color-risk) ${(t * 100).toFixed(0)}%, var(--color-surface-alt))"
        title="${esc(r.name)} · ${esc(p.label)} (${esc(fmtDate(p.start))} — ${esc(fmtDate(p.end))}): ${c.value} ${unit}; новостей: ${c.count}" aria-label="${esc(r.name)}, ${esc(p.label)}: ${c.value}"></button>`;
    }).join("")).join("");
  el.innerHTML = head + rows;
  el.querySelectorAll(".hm-name").forEach(b => b.addEventListener("click", () => toggle("dept", b.dataset.d)));
  el.querySelectorAll(".hm-cell").forEach(b => b.addEventListener("click", () => { const p = h.periods[+b.dataset.i]; S.dept = [b.dataset.d]; S.from = p.start; S.to = p.end; TABLE.page = 1; commit(); }));
}

// ---------------------------------------------------------------- графики 3–7
function barChart(key, canvasId, config, onClick) {
  let c = charts[key];
  if (!c) { config.options.onClick = onClick; c = charts[key] = new Chart(DOM(canvasId), config); }
  else { c.data = config.data; c.options = { ...config.options, onClick }; c.update("none"); }
  return c;
}
const valueLabels = { id: "valueLabels", afterDatasetsDraw(chart) {
  const o = chart.options.plugins.valueLabels; if (!o) return;
  const { ctx } = chart; ctx.save(); ctx.fillStyle = cssVar("--color-text"); ctx.font = "12px Onest, sans-serif"; ctx.textBaseline = "middle";
  chart.getDatasetMeta(0).data.forEach((bar, i) => { const v = chart.data.datasets[0].data[i]; if (v) ctx.fillText(o.kind === "f1" ? f1(v) : String(v), bar.x + 6, bar.y); });
  ctx.restore(); } };
function renderRisk(d) {
  const rp = d.risk_profile;
  barChart("risk", "chart-risk", { type: "bar", plugins: [valueLabels],
    data: { labels: rp.map(r => r.label), datasets: [{ data: rp.map(r => +r.value.toFixed(2)), backgroundColor: rp.map(r => S.cat.length && !S.cat.includes(r.id) ? cssVar("--color-text-faint") : cssVar("--color-warning")) }] },
    options: { indexAxis: "y", responsive: true, maintainAspectRatio: false, animation: false, layout: { padding: { right: 36 } },
      plugins: { legend: { display: false }, valueLabels: { kind: "f1" }, tooltip: { callbacks: { label: c => `средний балл ${f1(c.parsed.x)}` } } },
      scales: { x: { min: 0, max: 5, grid: { color: cssVar("--chart-grid") }, ticks: { color: cssVar("--chart-text") } }, y: { grid: { display: false }, ticks: { color: cssVar("--chart-text") } } } } },
    (e, els) => { if (els.length) toggle("cat", rp[els[0].index].id); });
}
function renderTone(d) {
  const t = d.tone_time, labels = t.periods.map(p => p.label);
  const ds = [["negative", "негатив", "--color-risk"], ["neutral", "нейтрально", "--color-neutral"], ["positive", "позитив", "--color-opportunity"]];
  barChart("tone", "chart-tone", { type: "bar",
    data: { labels, datasets: ds.map(([k, name, tok]) => ({ label: name, data: t[k], backgroundColor: cssVar(tok), stack: "s" })) },
    options: { responsive: true, maintainAspectRatio: false, animation: false, plugins: { legend: { labels: { color: cssVar("--chart-text") } } },
      scales: { x: { stacked: true, grid: { display: false }, ticks: { color: cssVar("--chart-text"), maxTicksLimit: 10 } }, y: { stacked: true, beginAtZero: true, grid: { color: cssVar("--chart-grid") }, ticks: { color: cssVar("--chart-text"), precision: 0 } } } } },
    (e, els) => { if (els.length) { const p = t.periods[els[0].index]; S.tone = [ds[els[0].datasetIndex][0]]; S.from = p.start; S.to = p.end; TABLE.page = 1; commit(); } });
}
function renderImpact(d) {
  const r = d.impact_dist;
  barChart("impact", "chart-impact", { type: "bar",
    data: { labels: r.map(x => signed(x.value)), datasets: [{ data: r.map(x => x.count), backgroundColor: r.map(x => S.impact.length && !S.impact.includes(String(x.value)) ? cssVar("--color-text-faint") : x.value < 0 ? cssVar("--color-risk") : x.value > 0 ? cssVar("--color-opportunity") : cssVar("--color-neutral")) }] },
    options: { responsive: true, maintainAspectRatio: false, animation: false, plugins: { legend: { display: false } },
      scales: { x: { grid: { display: false }, ticks: { color: cssVar("--chart-text") } }, y: { beginAtZero: true, grid: { color: cssVar("--chart-grid") }, ticks: { color: cssVar("--chart-text"), precision: 0 } } } } },
    (e, els) => { if (els.length) toggle("impact", String(r[els[0].index].value)); });
}
function renderSources(d) {
  const r = d.sources, risk = cssVar("--color-risk"), ok = cssVar("--color-opportunity"), mid = cssVar("--color-neutral");
  const color = m => m < 0 ? mixHex(mid, risk, Math.min(Math.abs(m) / 2, 1)) : mixHex(mid, ok, Math.min(m / 2, 1));
  barChart("sources", "chart-sources", { type: "bar", plugins: [valueLabels],
    data: { labels: r.map(x => x.source), datasets: [{ data: r.map(x => x.count), backgroundColor: r.map(x => S.source.length && !S.source.includes(x.source) ? cssVar("--color-text-faint") : color(x.mean_impact)) }] },
    options: { indexAxis: "y", responsive: true, maintainAspectRatio: false, animation: false, layout: { padding: { right: 30 } },
      plugins: { legend: { display: false }, valueLabels: { kind: "int" }, tooltip: { callbacks: { label: c => `${c.parsed.x} новостей, среднее влияние ${signed(r[c.dataIndex].mean_impact, 1)}` } } },
      scales: { x: { beginAtZero: true, grid: { color: cssVar("--chart-grid") }, ticks: { color: cssVar("--chart-text"), precision: 0 } }, y: { grid: { display: false }, ticks: { color: cssVar("--chart-text") } } } } },
    (e, els) => { if (els.length) toggle("source", r[els[0].index].source); });
}
function renderLang(d) {
  const r = d.languages;
  barChart("lang", "chart-lang", { type: "bar", plugins: [valueLabels],
    data: { labels: r.map(x => x.id), datasets: [{ data: r.map(x => x.count), backgroundColor: r.map(x => S.lang.length && !S.lang.includes(x.id) ? cssVar("--color-text-faint") : cssVar("--color-primary")) }] },
    options: { indexAxis: "y", responsive: true, maintainAspectRatio: false, animation: false, layout: { padding: { right: 30 } },
      plugins: { legend: { display: false }, valueLabels: { kind: "int" }, tooltip: { callbacks: { title: c => r[c[0].dataIndex].label, label: c => `${c.parsed.x} новостей` } } },
      scales: { x: { beginAtZero: true, grid: { color: cssVar("--chart-grid") }, ticks: { color: cssVar("--chart-text"), precision: 0 } }, y: { grid: { display: false }, ticks: { color: cssVar("--chart-text") } } } } },
    (e, els) => { if (els.length) toggle("lang", r[els[0].index].id); });
}

// ---------------------------------------------------------------- таблица новостей
const link = (u, t) => u && /^https?:/.test(u) ? `<a href="${esc(u)}" target="_blank" rel="noopener">${esc(t || u)}</a>` : esc(t || "");
const toneCell = r => `<span class="${r.tone === "positive" ? "pos" : r.tone === "negative" ? "neg" : "zero"}">${{ positive: "позитив", negative: "негатив", neutral: "нейтрально" }[r.tone] || ""}</span>`;
const impactBadge = r => `<span class="impact ${severity(r.impact)}">${signed(r.impact)}</span>`;
function rowHtml(r) {
  const title = r.event_url ? `<a href="${esc(r.event_url)}">${esc(r.title)}</a>` : link(r.url, r.title);
  return `<tr><td>${esc(fmtDate(r.date))}</td><td>${title}${r.critical ? ' <span class="chip critical">критическое</span>' : ""}${editedChip(r)}${r.relevant ? "" : ' <span class="muted small">(не касается)</span>'}</td>
    <td>${r.url ? link(r.url, r.source) + ' <span class="muted">↗</span>' : esc(r.source)}</td><td>${toneCell(r)}</td><td>${impactBadge(r)}</td>
    <td>${r.main_category_label ? `${esc(r.main_category_label)} · <b>${r.main_category_score}</b>` : '<span class="muted">—</span>'}</td>
    <td>${r.dept_main ? `<span class="tag">${esc(r.dept_main)}</span>${r.dept_more ? ` <span class="muted small">ещё ${r.dept_more}</span>` : ""}` : '<span class="muted">—</span>'}</td>
    <td>${DATA && DATA.dataset === "archive" ? '<span class="muted small" title="Архивная разметка команды, правится в data/reference.csv">разметка команды</span>' : editLink(r)}</td></tr>`;
}
function sortHead(key, label) {
  const on = TABLE.sort === key;
  return `<th class="sortable${on ? " on" : ""}" data-sort="${key}">${label}${on ? (TABLE.order === "asc" ? " ▲" : " ▼") : ""}</th>`;
}
async function loadTable(my) {
  const q = queryString(false);
  if (ANALYST) { if (TABLE.sort) { q.set("sort", TABLE.sort); q.set("order", TABLE.order); } q.set("page", TABLE.page); DOM("csv-link").href = "/api/dashboard/items.csv?" + queryString(false).toString(); }
  else q.set("limit", 10);
  const r = await api("/api/dashboard/items?" + q.toString());
  if (my !== undefined && my !== reqSeq) return;
  const box = DOM("items-box"), blk = DOM("blk-table");
  blk.classList.toggle("empty", r.total === 0);
  DOM("table-count").textContent = ANALYST ? `Найдено новостей: ${r.total}${r.total > r.page_size ? ` · страница ${r.page} из ${r.pages}` : ""}` : (r.total ? `Топ-${Math.min(10, r.total)} из ${r.total} по силе влияния` : "");
  if (!r.items.length) { box.innerHTML = ""; if (DOM("pager")) DOM("pager").innerHTML = ""; return; }
  const head = ANALYST
    ? `<tr>${sortHead("date", "Дата")}${sortHead("title", "Заголовок")}${sortHead("source", "Источник")}${sortHead("tone", "Тон")}${sortHead("impact", "Влияние")}${sortHead("category", "Категория")}${sortHead("dept", "Служба")}<th></th></tr>`
    : "<tr><th>Дата</th><th>Заголовок</th><th>Источник</th><th>Тон</th><th>Влияние</th><th>Категория</th><th>Служба</th><th></th></tr>";
  box.innerHTML = `<table class="jt">${head}${r.items.map(rowHtml).join("")}</table>`;
  box.querySelectorAll("th.sortable").forEach(th => th.addEventListener("click", () => {
    const k = th.dataset.sort;
    if (TABLE.sort === k) TABLE.order = TABLE.order === "desc" ? "asc" : "desc"; else { TABLE.sort = k; TABLE.order = "desc"; }
    TABLE.page = 1; commit();
  }));
  const pg = DOM("pager");
  if (pg) {
    pg.innerHTML = r.pages > 1 ? `<button ${r.page <= 1 ? "disabled" : ""} data-pg="${r.page - 1}">← Назад</button><span>Страница ${r.page} из ${r.pages}</span><button ${r.page >= r.pages ? "disabled" : ""} data-pg="${r.page + 1}">Вперёд →</button>` : "";
    pg.querySelectorAll("button").forEach(b => b.addEventListener("click", () => { TABLE.page = +b.dataset.pg; commit(); }));
  }
}

// ---------------------------------------------------------------- события строки срезов
function wire() {
  DOM("period-presets").querySelectorAll("button").forEach(b => b.addEventListener("click", () => {
    const max = DATA.range.max, min = DATA.range.min;
    if (b.dataset.p === "all") return setPeriod(min && DATA.dataset === "archive" ? min : (DATA.live_since || min), max);
    const n = +b.dataset.p, to = max, from = addDays(max, -(n - 1));
    setPeriod(from < min && min ? min : from, to);
  }));
  const dateChange = () => { if (DOM("f-from").value && DOM("f-to").value) setPeriod(DOM("f-from").value, DOM("f-to").value); };
  DOM("f-from").addEventListener("change", dateChange); DOM("f-to").addEventListener("change", dateChange);
  DOM("f-critical").addEventListener("change", e => { S.critical = e.target.checked; TABLE.page = 1; commit(); });
  if (ANALYST) {
    DOM("f-irrelevant").addEventListener("change", e => { S.irrelevant = e.target.checked; TABLE.page = 1; commit(); });
    document.querySelectorAll('input[name="overlay"]').forEach(i => i.addEventListener("change", () => renderIndex(DATA)));
  }
  DOM("heat-switch").querySelectorAll("button").forEach(b => b.addEventListener("click", () => { S.heat = b.dataset.h; commit(); }));
  DOM("filters-toggle").addEventListener("click", () => { const o = DOM("dash-filters").classList.toggle("open"); DOM("filters-toggle").setAttribute("aria-expanded", o); });
  window.addEventListener("popstate", () => { S = stateFromUrl(); refresh().catch(showError); });   // «Назад» возвращает предыдущий срез
}

S = stateFromUrl();
wire();
refresh().catch(showError);
