/* Alliance Altyn DS — compiled component. React is read from the global at call time. */
const h = (...a) => React.createElement(...a);
function ensureCss(id, css) { if (typeof document === 'undefined' || document.getElementById(id)) return; const s = document.createElement('style'); s.id = id; s.textContent = css; document.head.appendChild(s); }
function cx(...a) { return a.filter(Boolean).join(' '); }
const CSS = `.aa-tabs{display:inline-flex;gap:var(--sp-1);font-family:var(--font-sans);max-width:100%;overflow-x:auto}
.aa-tabs--underline{gap:var(--sp-6);border-bottom:1px solid var(--border-default)}
.aa-tabs--on-dark.aa-tabs--underline{border-bottom-color:var(--border-inverted)}
.aa-tab{appearance:none;background:transparent;border:0;cursor:pointer;font:inherit;font-weight:500;font-size:var(--fs-body-sm);letter-spacing:-0.01em;color:var(--fg-secondary);padding:var(--sp-3) var(--sp-4);border-radius:var(--radius-md);white-space:nowrap;transition:color var(--dur-fast),background var(--dur-fast)}
.aa-tabs--pill .aa-tab:hover{background:var(--corp-gray-200);color:var(--fg-primary)}
.aa-tabs--pill .aa-tab[aria-selected="true"]{background:var(--corp-black);color:var(--corp-white)}
.aa-tabs--underline .aa-tab{padding:var(--sp-3) 0;border-radius:0;margin-bottom:-1px;border-bottom:2px solid transparent}
.aa-tabs--underline .aa-tab:hover{color:var(--fg-primary)}
.aa-tabs--underline .aa-tab[aria-selected="true"]{color:var(--fg-primary);border-bottom-color:var(--corp-orange)}
.aa-tabs--on-dark .aa-tab{color:var(--fg-tertiary)}
.aa-tabs--on-dark .aa-tab:hover{color:var(--corp-white);background:transparent}
.aa-tabs--on-dark.aa-tabs--pill .aa-tab[aria-selected="true"]{background:var(--corp-white);color:var(--corp-black)}
.aa-tabs--on-dark.aa-tabs--underline .aa-tab[aria-selected="true"]{color:var(--corp-white);border-bottom-color:var(--corp-yellow)}
.aa-tab:focus-visible{outline:2px solid var(--corp-orange);outline-offset:2px}`;

/** Tabs — pill (black active) or underline (orange rule). Controlled via value/onChange or uncontrolled via defaultValue. */
export function Tabs({ items = [], value, defaultValue, onChange, variant = 'pill', onDark = false, className, ...rest }) {
  ensureCss('aa-css-tabs', CSS);
  const list = items.map((it) => typeof it === 'string' ? { value: it, label: it } : it);
  const [inner, setInner] = React.useState(defaultValue ?? (list[0] && list[0].value));
  const current = value !== undefined ? value : inner;
  const pick = (v) => { if (value === undefined) setInner(v); if (onChange) onChange(v); };
  return h('div', { role: 'tablist', className: cx('aa-tabs', 'aa-tabs--' + variant, onDark && 'aa-tabs--on-dark', className), ...rest },
    list.map((it) => h('button', { key: it.value, type: 'button', role: 'tab', className: 'aa-tab', 'aria-selected': current === it.value, onClick: () => pick(it.value) }, it.label)));
}
