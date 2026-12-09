/* Alliance Altyn DS — compiled component (source: alliance-altyn.kg theme + Figma /UI-kit). React is read from the global at call time. */
const h = (...a) => React.createElement(...a);
function ensureCss(id, css) { if (typeof document === 'undefined' || document.getElementById(id)) return; const s = document.createElement('style'); s.id = id; s.textContent = css; document.head.appendChild(s); }
function cx(...a) { return a.filter(Boolean).join(' '); }
const CSS = `.aa-ibtn{appearance:none;border:0;cursor:pointer;display:inline-flex;align-items:center;justify-content:center;box-sizing:border-box;width:var(--size-icon-btn);height:var(--size-icon-btn);padding:0;border-radius:var(--radius-md);font-family:var(--font-sans);font-size:var(--fs-body-sm);font-weight:500;line-height:1;text-decoration:none;transition:background-color var(--dur-slow),color var(--dur-slow)}
.aa-ibtn svg{width:var(--sp-5);height:var(--sp-5);display:block}
.aa-ibtn--small{width:var(--sp-6);height:var(--sp-6)}
.aa-ibtn--small svg{width:var(--sp-4);height:var(--sp-4)}
.aa-ibtn--primary{background:var(--btn-primary);color:var(--corp-white)}
.aa-ibtn--primary:hover{background:var(--btn-primary-hover)}
.aa-ibtn--primary:active{background:var(--corp-white);color:var(--fg-primary)}
.aa-ibtn--secondary{background:var(--btn-inverted);color:var(--corp-white)}
.aa-ibtn--secondary:hover{background:var(--btn-inverted-hover)}
.aa-ibtn--no-back-white{background:transparent;color:var(--corp-white)}
.aa-ibtn--no-back-white:hover{background:var(--border-inverted)}
.aa-ibtn--no-back-black{background:transparent;color:var(--fg-primary)}
.aa-ibtn--no-back-black:hover{background:var(--corp-gray-100)}
.aa-ibtn--round{border-radius:var(--radius-pill)}
.aa-ibtn--inverted{background:transparent;color:var(--corp-white);border-radius:var(--radius-pill);box-shadow:inset 0 0 0 1px var(--border-inverted)}
.aa-ibtn--inverted:hover{background:var(--corp-white);color:var(--fg-primary)}
.aa-ibtn:disabled{background:var(--btn-disabled);color:var(--corp-white);cursor:not-allowed}
.aa-ibtn:focus-visible{outline:2px solid var(--corp-orange);outline-offset:2px}`;

/** IconButton — 40px square (radius 12) or 24px small; header uses yellow (search, menu) and dark (language) squares. */
export function IconButton({ variant = 'secondary', size = 'big', round = false, label, href, as, className, children, ...rest }) {
  ensureCss('aa-css-ibtn', CSS);
  const tag = as || (href ? 'a' : 'button');
  const props = { className: cx('aa-ibtn', 'aa-ibtn--' + variant, size === 'small' && 'aa-ibtn--small', round && 'aa-ibtn--round', className), ...rest };
  if (tag === 'button' && !props.type) props.type = 'button';
  if (href) props.href = href;
  return h(tag, props, label != null ? label : children);
}
