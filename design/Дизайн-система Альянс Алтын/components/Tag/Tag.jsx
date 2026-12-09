/* Alliance Altyn DS — compiled component (source: alliance-altyn.kg theme + Figma /UI-kit). React is read from the global at call time. */
const h = (...a) => React.createElement(...a);
function ensureCss(id, css) { if (typeof document === 'undefined' || document.getElementById(id)) return; const s = document.createElement('style'); s.id = id; s.textContent = css; document.head.appendChild(s); }
function cx(...a) { return a.filter(Boolean).join(' '); }
const CSS = `.aa-tag,.aa-badge{display:inline-flex;align-items:center;gap:var(--sp-1);box-sizing:border-box;border-radius:var(--radius-pill);font-family:var(--font-sans);font-weight:500;line-height:1;white-space:nowrap;border:1px solid transparent;transition:color var(--dur-slow),background-color var(--dur-slow),border-color var(--dur-slow)}
.aa-tag{padding:var(--sp-2) var(--sp-4);font-size:var(--fs-caption);text-transform:uppercase;appearance:none;background:transparent;color:var(--fg-primary)}
button.aa-tag{cursor:pointer}
.aa-tag--default{border-color:var(--fg-primary)}
.aa-tag--default.aa-tag--active,button.aa-tag--default:hover{background:var(--controls-primary);border-color:var(--controls-primary);color:var(--corp-white)}
.aa-tag--inverted{color:var(--corp-white);border-color:var(--corp-white)}
.aa-tag--inverted.aa-tag--active,button.aa-tag--inverted:hover{background:var(--corp-white);border-color:var(--corp-white);color:var(--fg-primary)}
.aa-tag--dark,.aa-tag--ghost,.aa-tag--yellow,.aa-tag--orange,.aa-tag--soft{text-transform:none;font-weight:400;font-size:var(--fs-tag);padding:var(--sp-2) var(--sp-3)}
.aa-tag--dark{background:var(--controls-primary);color:var(--corp-white)}
.aa-tag--ghost{background:var(--corp-gray-200);color:var(--fg-primary)}
.aa-tag--yellow{background:var(--corp-yellow);color:var(--fg-primary)}
.aa-tag--orange{background:var(--corp-orange);color:var(--corp-white)}
.aa-tag--soft{background:var(--corp-yellow-soft);color:var(--fg-primary)}
.aa-badge{padding:var(--sp-2) var(--sp-3);font-size:var(--fs-caption);height:var(--sp-6)}
.aa-badge__dot{width:6px;height:6px;border-radius:var(--radius-pill);background:currentColor;flex:none}
.aa-badge--norma{background:var(--status-norma);color:var(--corp-white)}
.aa-badge--avariya{background:var(--status-avariya);color:var(--corp-white)}
.aa-badge--success{background:var(--base-green);color:var(--corp-white)}
.aa-badge--error{background:var(--text-error);color:var(--corp-white)}
.aa-badge--info{background:var(--accent-gidro);color:var(--corp-white)}
.aa-badge--pending,.aa-badge--review,.aa-badge--open{background:var(--corp-yellow-soft);color:var(--btn-secondary-press)}
.aa-badge--neutral,.aa-badge--done{background:var(--corp-gray-200);color:var(--fg-secondary)}`;

/** Tag — site .tab pill: caps 12/500, 1px outline, fills #222 when active/hover. Fill variants (dark/ghost/yellow/orange/soft) come from Figma /UI-kit/Tag. */
export function Tag({ variant = 'default', active = false, onClick, href, as, className, children, ...rest }) {
  ensureCss('aa-css-tag', CSS);
  const tag = as || (href ? 'a' : onClick ? 'button' : 'span');
  const props = { className: cx('aa-tag', 'aa-tag--' + variant, active && 'aa-tag--active', className), onClick, ...rest };
  if (tag === 'button') { props.type = 'button'; props['aria-pressed'] = active; }
  if (href) props.href = href;
  return h(tag, props, children);
}
