// «Проверить новость»: одна новость и пакет из CSV. Модель считает десятки секунд, поэтому задача асинхронная: запускаем и опрашиваем.
let lastBatch = [];

function resultHtml(r) {
  const deps = (r.departments ? r.departments.split(";").filter(Boolean) : []).map(d => `<span class="tag">${esc(d)}</span>`).join("") || '<span class="muted small">—</span>';
  const reasons = (r.details && r.details.review_reasons) || [];
  const lat = r.llm && r.llm.latency_ms ? ` · ${(r.llm.latency_ms / 1000).toFixed(0)} с${r.llm.cached ? " (из кэша)" : ""}` : "";
  return `<h2>Результат ${r.needs_review ? '<span class="chip review">проверить</span>' : ""}</h2>
    <p class="small muted">${esc(r.model_label || "")}${lat}</p>
    <p>${r.relevant ? "Касается компании" : "Не касается компании"} · тон: <b>${esc({ positive: "положительный", negative: "отрицательный", neutral: "нейтральный" }[r.tone])}</b> · уверенность: ${esc(r.confidence)}</p>
    <p><span class="score ${signClass(r.impact)}" style="font-size:3rem">${signed(r.impact)}</span></p>
    ${catBars(r)}<div class="tags">${deps}</div><p>${esc(r.explanation)}</p>
    ${reasons.length ? `<p class="small"><span class="chip review">проверить</span> ${esc(reasons.join("; "))}</p>` : ""}
    <h3>Примеры из эталона, которые видела модель</h3>${examplesTable(r.examples)}`;
}

// Опрос задачи до результата; onProgress получает {done,total}
async function waitJob(id, onProgress) {
  for (;;) {
    const j = await api("/api/score/" + id);
    if (j.state === "done") return j;
    if (j.state === "error") throw new Error(j.error || "Ошибка оценки");
    if (onProgress) onProgress(j.progress || {}, j.state);
    await new Promise(r => setTimeout(r, 1500));
  }
}

document.getElementById("check-form").addEventListener("submit", async e => {
  e.preventDefault();
  const btn = document.getElementById("btn-check"), box = document.getElementById("result");
  const fd = new FormData(e.target);
  const t0 = Date.now();
  btn.disabled = true;
  const tick = () => { box.innerHTML = `<h2>Результат</h2><p class="muted">Модель оценивает новость… ${Math.round((Date.now() - t0) / 1000)} с</p>`; };
  tick(); const timer = setInterval(tick, 1000);
  try {
    const { job } = await api("/api/score", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title: fd.get("title"), text: fd.get("text"), source: fd.get("source"), date: fd.get("date") }) });
    const j = await waitJob(job);
    clearInterval(timer);
    box.innerHTML = resultHtml(j.result);
  } catch (err) { clearInterval(timer); box.innerHTML = `<h2>Результат</h2><p class="error">${esc(err.message)}</p>`; }
  btn.disabled = false;
});

document.getElementById("btn-batch").addEventListener("click", async () => {
  const file = document.getElementById("csv-file").files[0], box = document.getElementById("batch-result");
  if (!file) { alert("Выберите CSV-файл"); return; }
  const fd = new FormData(); fd.append("file", file);
  box.hidden = false; box.innerHTML = '<p class="muted">Загружаю файл…</p>';
  try {
    const st = await api("/api/score/batch", { method: "POST", body: fd });
    const note = st.truncated ? ` Файл длиннее ${st.limit} строк: оценены первые ${st.limit}.` : "";
    const j = await waitJob(st.job, p => { box.innerHTML = `<p class="muted">Модель оценивает новости: ${p.done || 0} из ${p.total || st.total}…${esc(note)}</p>`; });
    lastBatch = j.items;
    document.getElementById("btn-download").hidden = false;
    box.innerHTML = `<h2>Результаты (${j.items.length})</h2><p class="small muted">${esc(note)}</p><table><tr><th>Заголовок</th><th>Касается</th><th>Влияние</th><th>Главная категория</th><th>Объяснение</th></tr>` +
      j.items.map(i => `<tr><td>${esc(i.title)}</td><td>${i.relevant ? "да" : "нет"}</td><td class="${signClass(i.impact)}">${signed(i.impact)}</td><td>${esc(APP.catLabels[i.main_category] || "—")}</td><td>${esc(i.explanation)}${i.needs_review ? ' <span class="chip review">проверить</span>' : ""}</td></tr>`).join("") + "</table>";
  } catch (err) { box.innerHTML = `<p class="error">${esc(err.message)}</p>`; }
});

document.getElementById("btn-download").addEventListener("click", () => {
  const cols = ["title", "relevant", "impact", "tone", "cat_econ", "cat_polit", "cat_social", "cat_tech", "cat_nature", "departments", "explanation", "confidence", "needs_review"];
  const q = v => '"' + String(v == null ? "" : v).replace(/"/g, '""') + '"';
  const csv = "\ufeff" + cols.join(",") + "\n" + lastBatch.map(r => cols.map(c => q(r[c])).join(",")).join("\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
  a.download = "scored.csv"; a.click();
});
