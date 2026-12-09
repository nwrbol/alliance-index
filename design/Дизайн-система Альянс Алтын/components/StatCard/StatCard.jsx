/* Alliance Altyn DS — compiled component. React is read from the global at call time. */
const h = (...a) => React.createElement(...a);
function ensureCss(id, css) { if (typeof document === 'undefined' || document.getElementById(id)) return; const s = document.createElement('style'); s.id = id; s.textContent = css; document.head.appendChild(s); }
function cx(...a) { return a.filter(Boolean).join(' '); }
const CSS = `.aa-stat{box-sizing:border-box;border-radius:var(--radius-lg);padding:var(--sp-6);display:flex;flex-direction:column;justify-content:space-between;gap:var(--sp-3);min-height:calc(var(--sp-20) * 2);font-family:var(--font-sans);background:var(--corp-white);color:var(--fg-primary)}
.aa-stat--yellow{background:var(--corp-yellow-soft)}
.aa-stat--dark{background:var(--corp-black);color:var(--corp-white)}
.aa-stat__label{font-size:var(--fs-caption);letter-spacing:0.06em;text-transform:uppercase;color:var(--fg-secondary)}
.aa-stat--dark .aa-stat__label{color:var(--fg-tertiary)}
.aa-stat__value{font-family:var(--font-number);font-weight:500;font-size:var(--fs-number-2);line-height:1;letter-spacing:-0.02em;color:var(--corp-orange);display:flex;align-items:baseline;gap:var(--sp-1)}
.aa-stat--dark .aa-stat__value{color:var(--corp-yellow)}
.aa-stat__unit{font-family:var(--font-sans);font-size:var(--fs-h4);font-weight:400;letter-spacing:0;color:var(--fg-secondary)}
.aa-stat--dark .aa-stat__unit{color:var(--fg-tertiary)}
.aa-stat__caption{font-size:var(--fs-body-sm);line-height:1.4}
.aa-stat--dark .aa-stat__caption{color:var(--fg-tertiary)}`;

/** StatCard — KPI tile: uppercase label, Lato numeral, caption. tone: light | yellow | dark */
export function StatCard({ label, value, unit, caption, tone = 'light', className, style, ...rest }) {
  ensureCss('aa-css-stat', CSS);
  return h('div', { className: cx('aa-stat', tone !== 'light' && 'aa-stat--' + tone, className), style, ...rest },
    label ? h('div', { className: 'aa-stat__label' }, label) : null,
    h('div', { className: 'aa-stat__value' }, value, unit ? h('span', { className: 'aa-stat__unit' }, unit) : null),
    caption ? h('div', { className: 'aa-stat__caption' }, caption) : null);
}
