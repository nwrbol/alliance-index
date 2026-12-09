// Страница «Качество»: метрики из data/metrics.json.
(async function () {
  const box = document.getElementById("quality");
  const m = await api("/api/metrics");
  if (!m.available) { box.innerHTML = '<p class="muted">Метрики ещё не посчитаны: запустите <code>python scripts/evaluate.py</code>.</p>'; return; }
  const pct = v => (v == null ? "—" : (v * 100).toFixed(0) + "%");
  const f2 = v => (v == null ? "—" : Number(v).toFixed(2));
  const t = m.test;
  const warn = m.test_labels_note ? `<div class="banner" style="border-radius:var(--radius-card);margin-bottom:var(--space-4)">${esc(m.test_labels_note)}</div>` : "";
  const cm = t.confusion_relevant;
  const errs = (t.errors || []).map(e => `<tr><td>${esc(e.title)}</td><td>${e.true_impact == null ? "" : signed(e.true_impact)}</td><td>${signed(e.pred_impact)}</td><td>${esc(e.kind)}</td></tr>`).join("");
  box.innerHTML = warn + `
    <div class="grid tiles">
      <div class="card tile"><div class="label">Recall крупных событий (|влияние| ≥ ${m.big_event_abs_impact})</div><div class="value">${pct(t.recall_big)}</div><div class="small muted">главная метрика</div></div>
      <div class="card tile"><div class="label">F1 «касается компании»</div><div class="value">${f2(t.f1_relevant)}</div></div>
      <div class="card tile"><div class="label">Совпадение знака</div><div class="value">${pct(t.sign_accuracy)}</div></div>
      <div class="card tile"><div class="label">Точность тона</div><div class="value">${pct(t.tone_accuracy)}</div></div>
      <div class="card tile"><div class="label">MAE влияния</div><div class="value">${f2(t.mae_impact)}</div></div>
      <div class="card tile"><div class="label">Доля «требует проверки»</div><div class="value">${pct(t.needs_review_share)}</div></div>
    </div>
    <div class="grid even" style="margin-top:var(--space-4)">
      <section class="card"><h2>Матрица ошибок: «касается»</h2>
        <table><tr><th></th><th>предсказано: да</th><th>предсказано: нет</th></tr>
        <tr><th>на самом деле: да</th><td>${cm.tp}</td><td>${cm.fn}</td></tr>
        <tr><th>на самом деле: нет</th><td>${cm.fp}</td><td>${cm.tn}</td></tr></table>
        <p class="small">Точность «касается» по группам: ${Object.entries(t.accuracy_by_group || {}).map(([k, v]) => `${esc(k)} ${pct(v)}`).join(", ")}</p>
        <p class="small muted">Тест: ${t.n} новостей, из них касаются компании ${t.n_relevant}. Параметры: k=${m.params.k}, min_similarity=${m.params.min_similarity}, weight_power=${m.params.weight_power}.</p></section>
      <section class="card"><h2>MAE по категориям и подразделения</h2>
        <table>${Object.entries(t.mae_categories).map(([k, v]) => `<tr><td>${esc(APP.catLabels[k] || k)}</td><td>${f2(v)}</td></tr>`).join("")}
        <tr><td>Подразделения: precision</td><td>${pct(t.dept_precision)}</td></tr><tr><td>Подразделения: recall</td><td>${pct(t.dept_recall)}</td></tr></table></section>
    </div>
    <section class="card" style="margin-top:var(--space-4)"><h2>Подбор параметров (кросс-валидация по эталону)</h2>
      <table><tr><th>k</th><th>min_similarity</th><th>weight_power</th><th>Точность «касается» (среднее по группам)</th><th>MAE влияния</th><th>Recall крупных</th></tr>
      ${(m.grid || []).map(g => `<tr><td>${g.k}</td><td>${g.min_similarity}</td><td>${g.weight_power}</td><td>${f2(g.macro_group_accuracy)}</td><td>${f2(g.mae_impact)}</td><td>${pct(g.recall_big)}</td></tr>`).join("")}</table></section>
    <section class="card" style="margin-top:var(--space-4)"><h2>Примеры ошибок</h2>
      <table><tr><th>Новость</th><th>Эталон</th><th>Система</th><th>Тип</th></tr>${errs || '<tr><td colspan="4" class="muted">Ошибок нет</td></tr>'}</table></section>`;
})().catch(e => { document.getElementById("quality").innerHTML = `<p class="error">${esc(e.message)}</p>`; });
