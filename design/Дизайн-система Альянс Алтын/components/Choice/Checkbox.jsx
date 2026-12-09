/* Alliance Altyn DS — compiled component (source: alliance-altyn.kg theme + Figma /UI-kit). React is read from the global at call time. */
const h = (...a) => React.createElement(...a);
function ensureCss(id, css) { if (typeof document === 'undefined' || document.getElementById(id)) return; const s = document.createElement('style'); s.id = id; s.textContent = css; document.head.appendChild(s); }
function cx(...a) { return a.filter(Boolean).join(' '); }
const CSS = `.aa-choice{display:inline-flex;align-items:flex-start;gap:var(--sp-2);cursor:pointer;font-family:var(--font-sans);font-size:var(--fs-body-sm);color:var(--fg-primary);line-height:1.4;user-select:none;position:relative}
.aa-choice--disabled{cursor:not-allowed;color:var(--text-disabled)}
.aa-choice__input{position:absolute;opacity:0;width:1px;height:1px;margin:0;pointer-events:none}
.aa-choice__box,.aa-choice__dot{flex:none;width:var(--size-check);height:var(--size-check);box-sizing:border-box;background:var(--corp-white);border:1px solid var(--corp-gray-400);display:inline-flex;align-items:center;justify-content:center;margin-top:2px;transition:background var(--dur-slow),border-color var(--dur-slow)}
.aa-choice--surface .aa-choice__box,.aa-choice--surface .aa-choice__dot{background:var(--corp-gray-100)}
.aa-choice__box{border-radius:var(--radius-xs)}
.aa-choice__dot{border-radius:var(--radius-pill)}
.aa-choice:hover .aa-choice__box,.aa-choice:hover .aa-choice__dot{border-color:var(--corp-orange)}
.aa-choice__input:checked+.aa-choice__box{background:var(--corp-orange);border-color:var(--corp-orange)}
.aa-choice__input:checked+.aa-choice__box::after{content:"";width:8px;height:4px;border-left:1.5px solid var(--corp-white);border-bottom:1.5px solid var(--corp-white);transform:translateY(-1px) rotate(-45deg)}
.aa-choice__dot::after{content:"";width:calc(var(--size-check) / 2);height:calc(var(--size-check) / 2);border-radius:var(--radius-pill);background:var(--corp-orange);transform:scale(0);transition:transform var(--dur-slow)}
.aa-choice__input:checked+.aa-choice__dot{border-color:var(--corp-orange)}
.aa-choice__input:checked+.aa-choice__dot::after{transform:scale(1)}
.aa-choice__input:focus-visible+.aa-choice__box,.aa-choice__input:focus-visible+.aa-choice__dot{outline:2px solid var(--corp-orange);outline-offset:2px}
.aa-choice__input:disabled+.aa-choice__box,.aa-choice__input:disabled+.aa-choice__dot{background:var(--btn-disabled);border-color:var(--btn-disabled)}`;

/** Checkbox — site: 16×16, radius 4, white (or #F4F4F4 in lists via surface), orange fill + white check when checked, .3s. */
export function Checkbox({ label, surface = false, className, disabled, ...rest }) {
  ensureCss('aa-css-choice', CSS);
  return h('label', { className: cx('aa-choice', surface && 'aa-choice--surface', disabled && 'aa-choice--disabled', className) },
    h('input', { type: 'checkbox', className: 'aa-choice__input', disabled, ...rest }),
    h('span', { className: 'aa-choice__box', 'aria-hidden': true }),
    label != null ? h('span', { className: 'aa-choice__label' }, label) : null);
}
