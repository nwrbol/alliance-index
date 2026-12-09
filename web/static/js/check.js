// «Проверить новость»: одна новость и пакет из CSV.
let lastBatch = [];

function resultHtml(r) {
  const deps = (r.departments ? r.departments.split(";").filter(Boolean) : []).map(d => `<span class="tag">${esc(d)}</span>`).join("") || '<span class="muted small">—</span>';
  return `<h2>Результат ${r.needs_review ? '<span class="chip review">проверить</span>' : ""}</h2>
    <p>${r.relevant ? "Касается компании" : "Не касается компании"} · тон: <b>${esc({ positive: "положительный", negative: "отрицательный", neutral: "нейтральный" }[r.tone])}</b> · уверенность: ${esc(r.confidence)}</p>
    <p><span class="score ${signClass(r.impact)}" style="font-size:3rem">${signed(r.impact)}</span></p>
    ${catBars(r)}<div class="tags">${deps}</div><p>${esc(r.explanation)}</p>
    <h3>Похожие новости из эталона</h3>${neighborsTable(r.neighbors)}`;
}

document.getElementById("check-form").addEventListener("submit", async e => {
  e.preventDefault();
  const btn = document.getElementById("btn-check"), box = document.getElementById("result");
  const fd = new FormData(e.target);
  btn.disabled = true; box.innerHTML = '<h2>Результат</h2><p class="muted">Оцениваю…</p>';
  try {
    const r = await api("/api/score", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title: fd.get("title"), text: fd.get("text"), source: fd.get("source"), date: fd.get("date") }) });
    box.innerHTML = resultHtml(r);
  } catch (err) { box.innerHTML = `<h2>Результат</h2><p class="error">${esc(err.message)}</p>`; }
  btn.disabled = false;
});

document.getElementById("btn-batch").addEventListener("click", async () => {
  const file = document.getElementById("csv-file").files[0], box = document.getElementById("batch-result");
  if (!file) { alert("Выберите CSV-файл"); return; }
  const fd = new FormData(); fd.append("file", file);
  box.hidden = false; box.innerHTML = '<p class="muted">Оцениваю файл…</p>';
  try {
    const r = await api("/api/score/batch", { method: "POST", body: fd });
    lastBatch = r.items;
    document.getElementById("btn-download").hidden = false;
    box.innerHTML = `<h2>Результаты (${r.items.length})</h2><table><tr><th>Заголовок</th><th>Касается</th><th>Влияние</th><th>Главная категория</th><th>Объяснение</th></tr>` +
      r.items.map(i => `<tr><td>${esc(i.title)}</td><td>${i.relevant ? "да" : "нет"}</td><td class="${signClass(i.impact)}">${signed(i.impact)}</td><td>${esc(APP.catLabels[i.main_category] || "—")}</td><td>${esc(i.explanation)}${i.needs_review ? ' <span class="chip review">проверить</span>' : ""}</td></tr>`).join("") + "</table>";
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
