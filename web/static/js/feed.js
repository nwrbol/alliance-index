// Лента событий с фильтрами и карточка события.
function detailHtml(ev) {
  const deps = (ev.departments || []).map(d => `<span class="tag">${esc(d)}</span>`).join("") || '<span class="muted small">не определены</span>';
  const mods = (ev.details && ev.details.modifiers) ? [ev.details.modifiers.status.phrase, ev.details.modifiers.scale.phrase, ev.details.modifiers.source.phrase] : [];
  const reasons = (ev.details && ev.details.review_reasons) || [];
  return `
    <div class="small muted">Тон: <b class="${signClass(ev.impact)}">${esc({ positive: "положительный", negative: "отрицательный", neutral: "нейтральный" }[ev.tone] || ev.tone)}</b> · главная категория: ${esc(APP.catLabels[ev.main_category] || "—")} · уверенность: ${esc(ev.confidence)} · источников: ${ev.src_count}</div>
    ${catBars(ev)}
    <div class="tags">${deps}</div>
    <p>${esc(ev.explanation)}</p>
    ${mods.length ? `<ul class="small muted">${mods.map(m => `<li>${esc(m)}</li>`).join("")}</ul>` : ""}
    ${reasons.length ? `<p class="small"><span class="chip review">проверить</span> ${esc(reasons.join("; "))}</p>` : ""}
    ${ev.llm ? `<p class="small"><b>Второе мнение LLM (отдельно, оценку не меняет):</b> ${esc(JSON.stringify(ev.llm))}</p>` : ""}
    <h3>Похожие новости из эталона</h3>${neighborsTable(ev.neighbors)}
    ${ev.url ? `<p><b>Первоисточник:</b> <a href="${esc(ev.url)}" target="_blank" rel="noopener">${esc(ev.source)} ↗</a></p>` : ""}
    ${(ev.duplicates || []).length ? `<p class="small"><b>Об этом же написали (${ev.duplicates.length}):</b></p><ul class="small">${ev.duplicates.map(d => `<li><a href="${esc(d.url)}" target="_blank" rel="noopener">${esc(d.source)}</a> — ${esc(d.title)} <span class="muted">${esc((d.published_at || "").slice(0, 10))}</span></li>`).join("")}</ul>` : ""}`;
}

function cardHtml(e) {
  return `<article class="event ${severity(e.impact)}" data-id="${e.id}">
    <div class="head"><span class="impact ${signClass(e.impact)}">${signed(e.impact)}</span><span class="title">${esc(e.title)}</span>${reviewChip(e)}</div>
    <div class="muted small">${esc(e.published_at.slice(0, 10))} · ${esc(e.source)}${e.is_demo ? ' · <span class="chip demo">демо</span>' : ""} · <a href="/event/${e.id}">карточка</a> · ${sourceLink(e)}</div>
    <div class="detail">Загрузка…</div></article>`;
}

async function loadFeed() {
  const f = document.getElementById("filters");
  const q = new URLSearchParams();
  const fd = new FormData(f);
  for (const k of ["dept", "cat", "from", "to"]) if (fd.get(k)) q.set(k, fd.get(k));
  if (fd.get("review")) q.set("review", 1);
  const r = await api("/api/events?" + q.toString());
  document.getElementById("count").textContent = `Показано ${r.items.length} из ${r.total}`;
  const list = document.getElementById("list");
  list.innerHTML = r.items.length ? r.items.map(cardHtml).join("") : '<p class="muted">По фильтрам событий нет.</p>';
  list.querySelectorAll(".event .head").forEach(h => h.addEventListener("click", async () => {
    const card = h.closest(".event");
    card.classList.toggle("open");
    if (card.classList.contains("open") && !card.dataset.loaded) {
      const ev = await api("/api/events/" + card.dataset.id);
      card.querySelector(".detail").innerHTML = detailHtml(ev);
      card.dataset.loaded = 1;
    }
  }));
}

async function renderEventPage() {
  const box = document.getElementById("event");
  try {
    const ev = await api("/api/events/" + box.dataset.id);
    box.innerHTML = `<div class="card"><h1>${esc(ev.title)}</h1>
      <p class="muted small">${esc(ev.published_at.slice(0, 10))} · ${esc(ev.source)} ${reviewChip(ev)}</p>
      <p><span class="impact ${signClass(ev.impact)}" style="font-size:2rem;font-weight:700">${signed(ev.impact)}</span></p>${detailHtml(ev)}
      <details><summary>Текст новости</summary><p style="white-space:pre-wrap">${esc(ev.text)}</p></details></div>`;
  } catch (e) { box.innerHTML = `<p class="error">${esc(e.message)}</p>`; }
}

if (document.getElementById("filters")) {
  document.getElementById("filters").addEventListener("submit", e => { e.preventDefault(); loadFeed().catch(console.error); });
  loadFeed().catch(console.error);
}
