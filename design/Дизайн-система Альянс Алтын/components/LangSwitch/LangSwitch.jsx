/* Alliance Altyn DS — compiled component (source: alliance-altyn.kg theme + Figma /UI-kit). React is read from the global at call time. */
const h = (...a) => React.createElement(...a);
function ensureCss(id, css) { if (typeof document === 'undefined' || document.getElementById(id)) return; const s = document.createElement('style'); s.id = id; s.textContent = css; document.head.appendChild(s); }
function cx(...a) { return a.filter(Boolean).join(' '); }
const CSS = `.aa-lang{position:relative;display:inline-block;font-family:var(--font-sans)}
.aa-lang__btn{appearance:none;border:0;cursor:pointer;display:inline-flex;align-items:center;justify-content:center;box-sizing:border-box;width:var(--size-icon-btn);height:var(--size-icon-btn);border-radius:var(--radius-md);background:var(--btn-inverted);color:var(--corp-white);font-family:inherit;font-size:var(--fs-body-sm);font-weight:500;line-height:1;text-transform:uppercase;transition:background-color var(--dur-slow),color var(--dur-slow)}
.aa-lang__btn:hover{background:var(--btn-inverted-hover)}
.aa-lang--light .aa-lang__btn{background:var(--corp-white);color:var(--fg-primary);border-radius:var(--radius-pill)}
.aa-lang--light .aa-lang__btn:hover{background:var(--corp-gray-100)}
.aa-lang__menu{position:absolute;top:calc(100% + var(--sp-2));left:0;z-index:20;min-width:calc(var(--sp-20) * 2);box-sizing:border-box;padding:var(--sp-4) var(--sp-5);border-radius:var(--radius-md);background:var(--btn-inverted);display:flex;flex-direction:column;gap:var(--sp-3);box-shadow:var(--shadow-md)}
.aa-lang--right .aa-lang__menu{left:auto;right:0}
.aa-lang__item{appearance:none;background:none;border:0;padding:0;margin:0;text-align:left;cursor:pointer;font-family:inherit;font-size:var(--fs-body);line-height:1.12;color:var(--corp-light-gray);transition:color var(--dur-slow)}
.aa-lang__item:hover,.aa-lang__item--active{color:var(--corp-white)}`;

/** LangSwitch — dark 40px square with the current code ("RU"); click opens a dark list of languages. light = white circle on the transparent header. */
export function LangSwitch({ languages = [{ code: 'ru', label: 'Русский' }, { code: 'ky', label: 'Кыргызча' }, { code: 'en', label: 'English' }], value, defaultValue, onChange, light = false, align = 'left', className, ...rest }) {
  ensureCss('aa-css-lang', CSS);
  const [open, setOpen] = React.useState(false);
  const [inner, setInner] = React.useState(defaultValue || (languages[0] && languages[0].code));
  const current = value !== undefined ? value : inner;
  const pick = (code) => { if (value === undefined) setInner(code); if (onChange) onChange(code); setOpen(false); };
  return h('div', { className: cx('aa-lang', light && 'aa-lang--light', align === 'right' && 'aa-lang--right', className), ...rest },
    h('button', { type: 'button', className: 'aa-lang__btn', 'aria-haspopup': 'listbox', 'aria-expanded': open, onClick: () => setOpen(!open) }, current),
    open ? h('div', { className: 'aa-lang__menu', role: 'listbox' },
      languages.map((l) => h('button', { key: l.code, type: 'button', role: 'option', 'aria-selected': l.code === current, className: cx('aa-lang__item', l.code === current && 'aa-lang__item--active'), onClick: () => pick(l.code) }, l.label))) : null);
}
