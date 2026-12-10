// Страница «Качество»: метрики Qwen из data/metrics.json и таблица «было → стало» с базовой линией прежней системы.
(async function () {
  const box = document.getElementById("quality");
  const m = await api("/api/metrics");
  if (!m.available) { box.innerHTML = '<p class="muted">Метрики ещё не посчитаны: запустите <code>python scripts/evaluate.py</code> (модель должна быть установлена).</p>'; return; }
  const pct = v => (v == null ? "—" : (v * 100).toFixed(0) + "%");
  const f2 = v => (v == null ? "—" : Number(v).toFixed(2));
  const t = m.test, nr = m.no_rules, b = m.baseline;
  const warn = m.test_labels_note ? `<div class="banner" style="border-radius:var(--radius-card);margin-bottom:var(--space-4)">${esc(m.test_labels_note)}</div>` : "";
  const cm = t.confusion_relevant;
  const errs = (t.errors || []).map(e => `<tr><td>${esc(e.title)}</td><td>${e.true_impact == null ? "" : signed(e.true_impact)}</td><td>${signed(e.pred_impact)}</td><td>${esc(e.kind)}</td></tr>`).join("");
  // таблица «было → стало»: строки — метрики, колонки — прежняя система / Qwen с правилами / Qwen «чистая»
  const rows = [
    ["Recall крупных событий (|влияние| ≥ " + m.big_event_abs_impact + "), главная", "recall_big", pct],
    ["F1 «касается компании»", "f1_relevant", f2], ["Совпадение знака", "sign_accuracy", pct], ["Точность тона", "tone_accuracy", pct],
    ["MAE влияния", "mae_impact", f2], ["Подразделения: precision", "dept_precision", pct], ["Подразделения: recall", "dept_recall", pct],
    ["Доля «требует проверки»", "needs_review_share", pct],
  ];
  const cmp = b ? `<section class="card" style="margin-top:var(--space-4)"><h2>Было → стало</h2>
      <table><tr><th>Метрика</th><th>${esc(b.label || "Прежняя система")}</th><th>${esc(m.model || "Qwen")} + правила</th><th>${esc(m.model || "Qwen")}, чистая модель</th></tr>
      ${rows.map(([l, k, f]) => `<tr><td>${l}</td><td>${f(b.test[k])}</td><td><b>${f(t[k])}</b></td><td>${nr ? f(nr[k]) : "—"}</td></tr>`).join("")}
      <tr><td>Среднее время на новость</td><td>доли секунды</td><td colspan="2">${m.mean_latency_s == null ? "—" : f2(m.mean_latency_s) + " с (на процессоре)"}</td></tr></table>
      <p class="small muted">«Чистая модель» — те же ответы Qwen без защиты маркерами критических событий и разворота (rules). Маркеры подбирались по описанию погрома Джеруя, а он есть в тесте, поэтому цифра «с правилами» не является чистой проверкой на новых данных.</p></section>` : "";
  // Подразделения: было (список названий без обоснований) → стало (с обоснованиями, правилами-связками)
  const dd = m.departments, d0 = m.departments_before;
  const f = (x, k) => (x ? Number(x[k]).toFixed(2) : "—");
  const deptTable = dd && d0 ? `<section class="card" style="margin-top:var(--space-4)"><h2>Подразделения: было → стало</h2>
      <table><tr><th>Подразделение</th><th>В тесте</th><th>Было P / R / F1</th><th>Стало P / R / F1 (модель + правила)</th><th>Только модель F1</th></tr>
      <tr><td><b>Все службы (micro)</b></td><td>${dd.model_plus_rules.true}</td><td>${f(d0.test.micro, "precision")} / ${f(d0.test.micro, "recall")} / <b>${f(d0.test.micro, "f1")}</b></td>
        <td>${f(dd.model_plus_rules.micro, "precision")} / ${f(dd.model_plus_rules.micro, "recall")} / <b>${f(dd.model_plus_rules.micro, "f1")}</b></td><td>${f(dd.model_only.micro, "f1")}</td></tr>
      <tr><td>Главное подразделение совпало с разметкой</td><td>${dd.model_plus_rules.n_with_departments}</td><td>${pct(d0.test.main_match)}</td><td><b>${pct(dd.model_plus_rules.main_match)}</b></td><td>${pct(dd.model_only.main_match)}</td></tr>
      ${Object.entries(dd.model_plus_rules.per_department).filter(([k, v]) => v.true > 0 || v.pred > 0).sort((a, b) => b[1].true - a[1].true).map(([k, v]) => {
        const b = d0.test.per_department[k], o = dd.model_only.per_department[k];
        return `<tr><td>${esc(v.name)}</td><td>${v.true}</td><td>${f(b, "precision")} / ${f(b, "recall")} / ${f(b, "f1")}</td><td>${f(v, "precision")} / ${f(v, "recall")} / ${f(v, "f1")}</td><td>${f(o, "f1")}</td></tr>`;
      }).join("")}</table>
      <p class="small muted">Правила-связки добавили службу в ${pct(dd.rule_added_share)} новостей; повторный запрос из-за пустого списка — в ${pct(dd.retried_share)}. «Было» — предыдущая версия подсказки (список названий без обоснований).</p></section>` : "";
  // Ручные правки: где модель ошибается (по исправлениям, которые сделали Руководство и Аналитик)
  let manual = "";
  try {
    const c = await api("/api/corrections/stats");
    manual = `<section class="card" style="margin-top:var(--space-4)"><h2>Ручные правки <a class="small" href="/api/corrections.csv">выгрузить правки CSV</a></h2>
      ${c.edited ? `<div class="grid even"><div><table>
        <tr><td>Исправлено новостей</td><td><b>${c.edited}</b> из ${c.total} (${pct(c.share)})</td></tr>
        <tr><td>Влияние изменено у</td><td>${c.impact_changed}</td></tr>
        <tr><td>Средняя разница влияния «человек − модель»</td><td>${f2(c.mean_impact_diff)} (по модулю ${f2(c.mean_abs_impact_diff)})</td></tr>
        <tr><td>Добавлено в эталон</td><td>${c.to_reference}</td></tr></table>
        <h3>Какие поля правят чаще всего</h3><table>${c.fields.map(x => `<tr><td>${esc(x.label)}</td><td>${x.count}</td></tr>`).join("")}</table></div>
        <div><h3>Службы, которые чаще добавляют</h3><table>${c.departments_added.map(x => `<tr><td>${esc(x.name)}</td><td>${x.count}</td></tr>`).join("") || '<tr><td class="muted">Не добавляли</td></tr>'}</table>
        <h3>Службы, которые чаще убирают</h3><table>${c.departments_removed.map(x => `<tr><td>${esc(x.name)}</td><td>${x.count}</td></tr>`).join("") || '<tr><td class="muted">Не убирали</td></tr>'}</table></div></div>`
      : '<p class="muted">Ручных правок пока нет. Исправить оценку можно в карточке события, журнале или таблице дашборда.</p>'}
      <p class="small muted">Это показывает, где модель ошибается. Правки хранятся отдельным слоем, ответ модели не меняется.</p></section>`;
  } catch (e) { /* блок необязателен */ }
  box.innerHTML = warn + `
    <div class="grid tiles">
      <div class="card tile"><div class="label">Recall крупных событий (|влияние| ≥ ${m.big_event_abs_impact})</div><div class="value">${pct(t.recall_big)}</div><div class="small muted">главная метрика</div></div>
      <div class="card tile"><div class="label">F1 «касается компании»</div><div class="value">${f2(t.f1_relevant)}</div></div>
      <div class="card tile"><div class="label">Совпадение знака</div><div class="value">${pct(t.sign_accuracy)}</div></div>
      <div class="card tile"><div class="label">Точность тона</div><div class="value">${pct(t.tone_accuracy)}</div></div>
      <div class="card tile"><div class="label">MAE влияния</div><div class="value">${f2(t.mae_impact)}</div></div>
      <div class="card tile"><div class="label">Доля «требует проверки»</div><div class="value">${pct(t.needs_review_share)}</div></div>
    </div>${cmp}${deptTable}
    <div class="grid even" style="margin-top:var(--space-4)">
      <section class="card"><h2>Матрица ошибок: «касается»</h2>
        <table><tr><th></th><th>предсказано: да</th><th>предсказано: нет</th></tr>
        <tr><th>на самом деле: да</th><td>${cm.tp}</td><td>${cm.fn}</td></tr>
        <tr><th>на самом деле: нет</th><td>${cm.fp}</td><td>${cm.tn}</td></tr></table>
        <p class="small">Точность «касается» по группам: ${Object.entries(t.accuracy_by_group || {}).map(([k, v]) => `${esc(k)} ${pct(v)}`).join(", ")}</p>
        <p class="small muted">Тест: ${t.n} новостей, из них касаются компании ${t.n_relevant}. Модель: ${esc(m.model || "")} (${esc(m.model_file || "")}), llama.cpp ${esc(m.llama_cpp_build || "")}, подсказка ${esc(m.prompt_version || "")}. Эталон: ${m.reference_size} новостей.</p></section>
      <section class="card"><h2>MAE по категориям и подразделения</h2>
        <table>${Object.entries(t.mae_categories).map(([k, v]) => `<tr><td>${esc(APP.catLabels[k] || k)}</td><td>${f2(v)}</td></tr>`).join("")}
        <tr><td>Подразделения: precision</td><td>${pct(t.dept_precision)}</td></tr><tr><td>Подразделения: recall</td><td>${pct(t.dept_recall)}</td></tr></table></section>
    </div>
    <section class="card" style="margin-top:var(--space-4)"><h2>Примеры ошибок</h2>
      <table><tr><th>Новость</th><th>Эталон</th><th>Система</th><th>Тип</th></tr>${errs || '<tr><td colspan="4" class="muted">Ошибок нет</td></tr>'}</table></section>` + manual;
})().catch(e => { document.getElementById("quality").innerHTML = `<p class="error">${esc(e.message)}</p>`; });
