/* Alliance Altyn DS — compiled component. React is read from the global at call time. */
const h = (...a) => React.createElement(...a);
function ensureCss(id, css) { if (typeof document === 'undefined' || document.getElementById(id)) return; const s = document.createElement('style'); s.id = id; s.textContent = css; document.head.appendChild(s); }
function cx(...a) { return a.filter(Boolean).join(' '); }
const CSS = `.aa-field{display:flex;flex-direction:column;gap:var(--sp-1);font-family:var(--font-sans);min-width:0}
.aa-field__label{font-size:var(--fs-caption);font-weight:500;color:var(--fg-secondary);letter-spacing:0.02em;text-transform:uppercase}
.aa-input{width:100%;height:var(--size-control);box-sizing:border-box;border:1px solid transparent;border-radius:var(--radius-md);background:var(--corp-white);padding:var(--sp-3) var(--sp-4);font:inherit;font-size:var(--fs-body);letter-spacing:-0.01em;color:var(--fg-primary);outline:none;transition:border-color var(--dur-fast)}
.aa-input::placeholder{color:var(--fg-secondary)}
.aa-input:hover{border-color:var(--corp-gray-400)}
.aa-input:focus{border-color:var(--corp-black)}
.aa-input:disabled{background:var(--corp-gray-300);color:var(--fg-secondary);cursor:not-allowed}
.aa-field--error .aa-input{border-color:var(--corp-avariya);color:var(--corp-avariya)}
.aa-field__helper{font-size:var(--fs-caption);color:var(--fg-secondary);line-height:1.1}
.aa-field--error .aa-field__helper{color:var(--corp-avariya)}
.aa-textarea{height:auto;min-height:calc(var(--size-control) * 2.3);resize:vertical;line-height:var(--lh-body-sm)}
.aa-select{appearance:none;-webkit-appearance:none;padding-right:var(--sp-10);background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='1.8' stroke-linecap='round'%3E%3Cpath d='M6 9l6 6 6-6'/%3E%3C/svg%3E");background-repeat:no-repeat;background-size:var(--sp-4);background-position:right var(--sp-4) center;cursor:pointer}
.aa-select:invalid,.aa-select.aa-select--empty{color:var(--fg-secondary)}`;

function Field({ label, helper, error, id, className, style, control }) {
  const isErr = !!error;
  const msg = typeof error === 'string' ? error : helper;
  return h('div', { className: cx('aa-field', isErr && 'aa-field--error', className), style },
    label ? h('label', { className: 'aa-field__label', htmlFor: id }, label) : null,
    control,
    msg ? h('div', { className: 'aa-field__helper' }, msg) : null);
}

/** Select — native select styled as Input, chevron on the right. options: string[] | {value,label}[] */
export function Select({ label, helper, error, id, options = [], placeholder, value, defaultValue, onChange, className, style, ...rest }) {
  ensureCss('aa-css-field', CSS);
  const uid = React.useId();
  const inputId = id || uid;
  const [inner, setInner] = React.useState(defaultValue ?? '');
  const current = value !== undefined ? value : inner;
  const handle = (e) => { if (value === undefined) setInner(e.target.value); if (onChange) onChange(e); };
  const opts = options.map((o) => typeof o === 'string' ? { value: o, label: o } : o);
  return Field({ label, helper, error, id: inputId, className, style,
    control: h('select', { id: inputId, className: cx('aa-input', 'aa-select', current === '' && 'aa-select--empty'), value: current, onChange: handle, 'aria-invalid': error ? true : undefined, ...rest },
      placeholder ? h('option', { value: '' }, placeholder) : null,
      opts.map((o) => h('option', { key: o.value, value: o.value }, o.label))) });
}
