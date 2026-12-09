// Главная по ролям. Роль меняет только подачу: тот же индекс, те же показатели, те же оценки новостей.
// Все данные берутся из существующих /api/*; роль выбирает, что показать и в каком порядке.
const $ = id => document.getElementById(id);
const fmtNum = (v, d = 2) => v == null ? "—" : Number(v).toLocaleString("ru-RU", { maximumFractionDigits: d });

// ---------------------------------------------------------------- общая лента роли
let feedOpts = { all: false, quick: "all" };
async function loadRoleFeed() {
  const box = $("role-feed");
  if (!box) return;
  const q = new URLSearchParams({ limit: box.dataset.limit || 20, role: APP.role });
  if (feedOpts.all) q.set("all", 1);
  const r = await api("/api/events?" + q.toString());
  let items = r.items;
  if (feedOpts.quick === "econ") items = items.filter(e => e.cat_econ >= 2);
  if (feedOpts.quick === "polit") items = items.filter(e => e.cat_polit >= 2);
  const note = $("role-feed-note");
  if (note) note.textContent = `Показано ${items.length} из ${r.total}` + (r.hidden_by_role && !feedOpts.all ? `; фильтр роли скрыл ещё ${r.hidden_by_role} (кнопка «Показать все» снимает его, порядок остаётся ролевым)` : "");
  box.innerHTML = pendingHtml(r.pending) + (items.length ? items.map(cardHtml).join("") : '<p class="muted">Для этой роли событий нет.</p>');
  wireCards(box);
}

// ---------------------------------------------------------------- Руководство
async function loadAttention() {
  const box = $("attention");
  if (!box) return;
  const r = await api("/api/attention?role=" + APP.role);
  box.innerHTML = r.items.length ? r.items.map(e => `<div class="attention-item">
      <span class="impact ${signClass(e.impact)}">${signed(e.impact)}</span>
      <div><a class="title" href="/event/${e.id}"><b>${esc(e.title)}</b></a>${e.critical ? ' <span class="chip critical">критическое</span>' : ""}
        <div class="small">${esc(e.explanation)}</div>
        <div class="tags">${mainDept(e)}<span class="muted small">${esc(fmtWhen(e.published_at))} · ${esc(e.source)}</span></div></div></div>`).join("")
    : `<div class="calm-plate">${esc(r.empty_text)}</div>`;
}

async function loadFactors() {
  const down = $("factors-down"), up = $("factors-up");
  if (!down) return;
  const c = await api("/api/contributions");
  const row = i => `<div class="factor"><span>${i.kind === "indicator" ? "▣ " : ""}${i.kind === "news" ? `<a href="/event/${esc(i.ref_id)}">${esc(i.label)}</a>` : esc(i.label)}</span><b class="${signClass(i.value)}">${signed(i.value, 2)}</b></div>`;
  const neg = c.items.filter(i => i.value < -0.004).sort((a, b) => a.value - b.value).slice(0, 3);
  const pos = c.items.filter(i => i.value > 0.004).sort((a, b) => b.value - a.value).slice(0, 3);
  down.innerHTML = neg.length ? neg.map(row).join("") : '<p class="muted">Ничего заметного.</p>';
  up.innerHTML = pos.length ? pos.map(row).join("") : '<p class="muted">Ничего заметного.</p>';
}

// ---------------------------------------------------------------- Аналитик
function spark(hist, w = 160, h = 38) {
  const v = hist.map(x => x.value);
  if (v.length < 2) return "";
  const lo = Math.min(...v), hi = Math.max(...v), span = hi - lo || 1;
  const pts = v.map((y, i) => `${(i / (v.length - 1) * (w - 4) + 2).toFixed(1)},${(h - 3 - (y - lo) / span * (h - 6)).toFixed(1)}`).join(" ");
  return `<svg class="spark" viewBox="0 0 ${w} ${h}" width="100%" height="${h}" role="img" aria-label="график за 30 дней"><polyline fill="none" stroke="${cssVar("--chart-line")}" stroke-width="2" points="${pts}"/></svg>`;
}

async function loadBreakdown() {
  const box = $("index-breakdown");
  if (!box) return;
  const r = await api("/api/index/categories");
  $("breakdown-ts").textContent = "на " + String(r.ts).slice(0, 10);
  box.innerHTML = `<table>
    <tr><th>Часть</th><th>Значение</th><th>Вес</th><th>Вклад в индекс</th></tr>
    <tr><td>Новости N(t)</td><td>${signed(r.news_part, 2)}</td><td>${r.news_weight}</td><td><b>${signed(r.news_weight * r.news_part, 2)}</b></td></tr>
    <tr><td>Показатели P(t)</td><td>${signed(r.ind_part, 2)}</td><td>${r.indicators_weight}</td><td><b>${signed(r.indicators_weight * r.ind_part, 2)}</b></td></tr>
    <tr><td><b>Индекс I(t) = ${r.news_weight}·N + ${r.indicators_weight}·P</b></td><td colspan="2"></td><td><b>${signed(r.index, 2)}</b></td></tr></table>
    <p class="small muted">Окно новостей — ${r.window_days} дней, события затухают по своей главной категории.</p>`;
  const max = Math.max(0.001, ...r.categories.map(c => Math.abs(c.value)));
  const cs = $("contrib-sum");
  if (cs) cs.textContent = `сумма вкладов событий = ${signed(r.news_total, 2)}`;
  $("category-breakdown").innerHTML = '<table><tr><th>Категория</th><th>Событий</th><th>Вклад в индекс</th><th></th></tr>' + r.categories.map(c =>
    `<tr><td>${esc(c.label)}</td><td>${c.events}</td><td class="${signClass(c.value)}"><b>${signed(c.value, 2)}</b></td>
      <td style="width:35%"><div class="bar"><i style="width:${Math.abs(c.value) / max * 100}%; background:${cssVar("--cat-" + c.id)}"></i></div></td></tr>`).join("") + "</table>";
}

async function loadIndicatorCards() {
  const box = $("indicator-cards");
  if (!box) return;
  const r = await api("/api/indicators/detail?days=30");
  if (!r.items.length) { $("indicators-box").hidden = true; return; }      // нет данных — блок не рисуем, ничего не подставляем
  box.innerHTML = r.items.map(i => `<div class="card tile"><div class="label">${esc(i.label)}${i.is_demo ? ' <span class="chip demo">демо</span>' : ""}</div>
      <div class="value">${fmtNum(i.value)} <span class="small muted">${esc(i.unit)}</span></div>
      <div class="small">изменение: <b class="${signClass(i.delta)}">${i.delta == null ? "—" : signed(i.delta, 2)}</b> · z-оценка: <b>${i.z == null ? "—" : fmtNum(i.z)}</b></div>
      <div class="small">оценка ${signed(i.score, 1)} · вклад в P: <b class="${signClass(i.share)}">${signed(i.share, 2)}</b> (вес ${i.weight})</div>
      ${spark(i.history)}
      ${i.stale ? `<div class="stale">данные от ${esc(i.ts || "—")}</div>` : `<div class="muted small">обновлено ${esc(i.ts)}</div>`}</div>`).join("");
}

function wireAnalyst() {
  const f = $("analyst-filters");
  if (!f) return;
  f.querySelectorAll("[data-quick]").forEach(b => b.addEventListener("click", () => {
    feedOpts.quick = b.dataset.quick;
    f.querySelectorAll("[data-quick]").forEach(x => x.classList.toggle("dark", x === b));
    loadRoleFeed().catch(console.error);
  }));
  const allBtn = $("show-all-news");
  allBtn.addEventListener("click", () => {
    feedOpts.all = !feedOpts.all;
    allBtn.textContent = feedOpts.all ? "Вернуть фильтр аналитика" : "Показать все новости";
    loadRoleFeed().catch(console.error);
  });
  f.querySelector('[data-quick="all"]').classList.add("dark");
}

// ---------------------------------------------------------------- Вахта
async function loadWorker() {
  if (!$("worker-topics")) return;
  const t = await api("/api/worker/topics");
  const w = $("worker-warning");
  if (t.warning) {
    w.hidden = false;
    w.innerHTML = `<div class="worker-warning-title">Внимание: <a href="/event/${t.warning.id}">${esc(t.warning.title)}</a></div><div class="small">${esc(fmtWhen(t.warning.published_at))}${t.warning.critical ? " · критическое событие" : ""}</div>`;
  } else { w.hidden = true; }
  $("worker-topics").innerHTML = t.tiles.map(x => `<a class="wtile ${x.status}" href="/feed?topic=${encodeURIComponent(x.id)}&all=1">
      <div class="wtile-name">${esc(x.name)}</div><div class="wtile-status"><span class="wstatus ${x.status}">${esc(x.status_label)}</span></div>
      <div class="wtile-last">${x.last ? `${esc(x.last.title)} <span class="muted">· ${esc(fmtWhen(x.last.published_at))}</span>` : '<span class="muted">Новостей за это время нет</span>'}</div></a>`).join("");
  // погода у рудника — только если показатель уже есть в данных
  const ind = await api("/api/indicators");
  const wx = ind.items.find(i => i.name === "weather" && i.value != null);
  if (wx) {
    $("weather-box").hidden = false;
    $("weather").innerHTML = `<div class="value">${fmtNum(wx.value)} <span class="small muted">${esc(wx.unit)}</span></div>
      <div class="small muted">${esc(wx.label)}: чем выше значение, тем хуже погода на перевалах (снег, мороз, ветер)${wx.stale ? ` · данные от ${esc(wx.ts || "—")}` : ` · обновлено ${esc(wx.ts)}`}${wx.is_demo ? " · демо-данные" : ""}</div>`;
  }
  // индекс — одной строкой внизу (не на первом плане)
  const d = await api("/api/index?days=7");
  $("index-line").innerHTML = `Индекс компании сегодня: <span class="chip ${d.zone}">${esc(zoneName(d.zone))}</span> <span class="muted">(${signed(d.current, 1)})</span>`;
}

// ---------------------------------------------------------------- запуск по роли
(function () {
  const run = fn => fn().catch(console.error);
  if (APP.role === "management") { run(loadAttention); run(loadFactors); }
  if (APP.role === "analyst") { run(loadBreakdown); run(loadIndicatorCards); wireAnalyst(); }
  if (APP.role === "worker") { run(loadWorker); }
  run(loadRoleFeed);
})();
