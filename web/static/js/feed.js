// Лента событий с фильтрами и карточка события.
function detailHtml(ev) {
  const reasons = (ev.details && ev.details.review_reasons) || [];
  const llmSt = { occurred: "уже произошло", planned: "запланировано", discussed: "только обсуждается", cancelled: "отменено или опровергнуто", unknown: "не ясно" }[ev.llm_status];
  return `
    <div class="small muted">Тон: <b class="${signClass(ev.impact)}">${esc({ positive: "положительный", negative: "отрицательный", neutral: "нейтральный" }[ev.tone] || ev.tone)}</b> · главная категория: ${esc(APP.catLabels[ev.main_category] || "—")} · уверенность: ${esc(ev.confidence)} · источников: ${ev.src_count}${llmSt ? ` · статус события: ${esc(llmSt)}` : ""}</div>
    <div class="small muted">${esc(ev.model_label || "")}${ev.llm_build ? ` · llama.cpp ${esc(ev.llm_build)}` : ""}${ev.llm_latency_ms ? ` · ${(ev.llm_latency_ms / 1000).toFixed(0)} с на оценку` : ""}</div>
    ${catBars(ev)}
    ${deptBlock(ev.departments_detail)}
    <p>${esc(ev.explanation)}</p>
    ${reasons.length ? `<p class="small"><span class="chip review">проверить</span> ${esc(reasons.join("; "))}</p>` : ""}
    <h3>Примеры из эталона, которые видела модель</h3>${examplesTable(ev.examples)}
    ${ev.url ? `<p><b>Первоисточник:</b> <a href="${esc(ev.url)}" target="_blank" rel="noopener">${esc(ev.source)} ↗</a></p>` : ""}
    ${(ev.duplicates || []).length ? `<p class="small"><b>Об этом же написали (${ev.duplicates.length}):</b></p><ul class="small">${ev.duplicates.map(d => `<li><a href="${esc(d.url)}" target="_blank" rel="noopener">${esc(d.source)}</a> — ${esc(d.title)} <span class="muted">${esc((d.published_at || "").slice(0, 10))}</span></li>`).join("")}</ul>` : ""}`;
}

function cardHtml(e) {
  return `<article class="event ${severity(e.impact)}" data-id="${e.id}">
    <div class="head"><span class="impact ${signClass(e.impact)}">${signed(e.impact)}</span><span class="title">${esc(e.title)}</span>${reviewChip(e)}</div>
    <div class="muted small">${esc(e.published_at.slice(0, 10))} · ${esc(e.source)}${e.is_demo ? ' · <span class="chip demo">демо</span>' : ""} · <a href="/event/${e.id}">карточка</a> · ${sourceLink(e)}</div>
    <div class="tags">${deptTags(e.departments_detail, 4)}</div>
    <div class="detail">Загрузка…</div></article>`;
}

async function loadFeed() {
  const f = document.getElementById("filters");
  const q = new URLSearchParams();
  const fd = new FormData(f);
  for (const k of ["dept", "cat", "from", "to"]) if (fd.get(k)) q.set(k, fd.get(k));
  history.replaceState(null, "", q.toString() ? "?" + q.toString() : location.pathname);
  if (fd.get("review")) q.set("review", 1);
  const r = await api("/api/events?" + q.toString());
  document.getElementById("count").textContent = `Показано ${r.items.length} из ${r.total}`;
  const list = document.getElementById("list");
  const pend = (r.pending || []).map(p => `<article class="event sev-high"><div class="head"><span class="chip critical">критично, ожидает оценки модели</span><span class="title">${esc(p.title)}</span></div>
    <div class="muted small">${esc(p.published_at.slice(0, 10))} · ${esc(p.source)}${p.is_demo ? ' · <span class="chip demo">демо</span>' : ""} · найдены маркеры: ${esc(((p.emergency && p.emergency.groups) || []).join(", ") || "—")} · ${sourceLink(p)}</div></article>`).join("");
  const pendBox = pend ? `<section class="card pending-box"><h2>Критично, ожидает оценки модели</h2><p class="small muted">В новости найдены маркеры критического события. Число влияния до оценки не ставится; в индекс такие новости пока не входят.</p>${pend}</section>` : "";
  list.innerHTML = pendBox + (r.items.length ? r.items.map(cardHtml).join("") : '<p class="muted">По фильтрам событий нет.</p>');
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
  // ссылка «Кого касается сейчас» открывает ленту уже отфильтрованной по службе (?dept=<id>)
  const qs = new URLSearchParams(location.search);
  for (const k of ["dept", "cat", "from", "to"]) if (qs.get(k) && document.querySelector(`#filters [name=${k}]`)) document.querySelector(`#filters [name=${k}]`).value = qs.get(k);
  document.getElementById("filters").addEventListener("submit", e => { e.preventDefault(); loadFeed().catch(console.error); });
  loadFeed().catch(console.error);
}
