// Общие помощники: запросы к /api, форматирование, цвета из CSS-переменных (в JS нет собственных цветов).
async function api(path, opts) {
  const r = await fetch(path, opts);
  if (!r.ok) {
    let msg = r.statusText;
    try { const j = await r.json(); msg = j.detail || msg; } catch (e) {}
    throw new Error(msg);
  }
  return r.json();
}
function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }
function cssVar(name) { return getComputedStyle(document.documentElement).getPropertyValue(name).trim(); }
function signed(v, d = 0) { const n = Number(v); return (n > 0 ? "+" : n < 0 ? "−" : "") + Math.abs(n).toFixed(d); }
function signClass(v) { return v > 0 ? "pos" : v < 0 ? "neg" : "zero"; }
function zoneName(z) { return { good: "Благоприятно", neutral: "Нейтрально", warn: "Внимание", bad: "Риск" }[z] || z; }
function severity(impact) {
  const a = Math.abs(impact);
  if (a >= APP.marker) return impact < 0 ? "sev-high" : "opp-high";
  if (a >= APP.markerMid) return impact < 0 ? "sev-mid" : "";
  return "";
}
const CATS = ["econ", "polit", "social", "tech", "nature"];
function catBars(ev) {
  return '<div class="cats">' + CATS.map(c => {
    const v = ev["cat_" + c] || 0;
    return `<span>${esc(APP.catLabels[c])}</span><div class="bar"><i style="width:${v * 20}%; background:${cssVar("--cat-" + c)}"></i></div><b>${v}</b>`;
  }).join("") + "</div>";
}
function neighborsTable(ns) {
  if (!ns || !ns.length) return '<p class="muted small">Соседей нет.</p>';
  return '<table><tr><th>Сходство</th><th>Похожая новость из эталона</th><th>Влияние</th></tr>' + ns.map(n =>
    `<tr><td>${(n.similarity * 100).toFixed(0)}%</td><td>${n.url ? `<a href="${esc(n.url)}" target="_blank" rel="noopener">${esc(n.title)}</a>` : esc(n.title)}<div class="muted small">${esc(n.date || "")}</div></td><td class="${signClass(n.impact)}">${n.impact == null ? "" : signed(n.impact)}</td></tr>`).join("") + "</table>";
}
function reviewChip(ev) { return ev.needs_review ? '<span class="chip review" title="Низкая уверенность: стоит проверить вручную">проверить</span>' : ""; }
