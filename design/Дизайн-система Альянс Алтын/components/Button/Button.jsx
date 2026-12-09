/* Alliance Altyn DS — compiled component (source: alliance-altyn.kg theme + Figma /UI-kit). React is read from the global at call time. */
const h = (...a) => React.createElement(...a);
function ensureCss(id, css) { if (typeof document === 'undefined' || document.getElementById(id)) return; const s = document.createElement('style'); s.id = id; s.textContent = css; document.head.appendChild(s); }
function cx(...a) { return a.filter(Boolean).join(' '); }
const CSS = `.aa-btn{appearance:none;border:0;cursor:pointer;display:inline-flex;align-items:center;justify-content:center;column-gap:2px;box-sizing:border-box;font-family:var(--font-sans);font-weight:400;font-size:var(--fs-body);line-height:1.12;border-radius:var(--radius-button);padding:var(--sp-4) var(--sp-9);white-space:nowrap;text-decoration:none;transition:background-color var(--dur-slow),color var(--dur-slow),box-shadow var(--dur-slow)}
.aa-btn--small{border-radius:var(--radius-md);padding:var(--sp-3) var(--sp-3);font-size:var(--fs-body-sm)}
.aa-btn--primary{background:var(--btn-primary);color:var(--btn-primary-fg)}
.aa-btn--primary:hover{background:var(--btn-primary-hover)}
.aa-btn--primary:active{background:var(--btn-primary-press)}
.aa-btn--secondary{background:var(--btn-secondary);color:var(--corp-white)}
.aa-btn--secondary:hover{background:var(--btn-secondary-hover)}
.aa-btn--secondary:active{background:var(--btn-secondary-press)}
.aa-btn--inverted{background:var(--btn-inverted);color:var(--corp-white)}
.aa-btn--inverted:hover{background:var(--btn-inverted-hover)}
.aa-btn--inverted:active{background:var(--btn-inverted-press)}
.aa-btn--white{background:var(--btn-white);color:var(--fg-primary)}
.aa-btn--white:hover{background:var(--corp-gray-100)}
.aa-btn--outline{background:transparent;color:var(--fg-primary);box-shadow:inset 0 0 0 1px var(--btn-inverted)}
.aa-btn--outline:hover{background:var(--btn-inverted-hover);color:var(--corp-white);box-shadow:inset 0 0 0 1px var(--btn-inverted-hover)}
.aa-btn--outline:active{background:var(--btn-inverted-press)}
.aa-btn--outline.aa-btn--on-dark{color:var(--corp-white);box-shadow:inset 0 0 0 1px var(--corp-white)}
.aa-btn--outline.aa-btn--on-dark:hover{background:var(--corp-white);color:var(--fg-primary)}
.aa-btn--filter{background:var(--btn-inverted);color:var(--corp-white);font-size:var(--fs-caption);column-gap:var(--sp-2);padding:var(--sp-3) var(--sp-4);border-radius:var(--radius-md)}
.aa-btn--filter:hover{background:var(--btn-inverted-hover)}
.aa-btn--text{position:relative;background:transparent;color:var(--btn-inverted);padding:0;border-radius:0;font-size:var(--fs-body-sm);font-weight:500;line-height:1.08;text-transform:uppercase}
.aa-btn--text::after{content:"";position:absolute;left:0;right:0;bottom:-2px;height:1px;background:currentColor;transform:scaleX(0);transform-origin:0 50%;transition:transform var(--dur-slow)}
.aa-btn--text:hover::after{transform:scaleX(1)}
.aa-btn--text.aa-btn--on-dark{color:var(--corp-white)}
.aa-btn--icon{width:var(--size-icon-btn);height:var(--size-icon-btn);padding:0;border-radius:var(--radius-pill);background:var(--btn-inverted);color:var(--corp-white)}
.aa-btn--icon:hover{background:var(--btn-inverted-hover)}
.aa-btn--icon.aa-btn--on-dark{background:var(--corp-white);color:var(--fg-primary)}
.aa-btn--icon.aa-btn--yellow{background:var(--btn-primary);color:var(--corp-white)}
.aa-btn__icon{display:inline-flex;line-height:0}
.aa-btn__counter{font-size:var(--fs-caption);line-height:1.08;align-self:flex-start;margin-left:2px}
.aa-btn:disabled,.aa-btn[aria-disabled="true"]{background:var(--btn-disabled);color:var(--corp-white);cursor:not-allowed;box-shadow:none}
.aa-btn:focus-visible{outline:2px solid var(--corp-orange);outline-offset:2px}`;

/** Button — alliance-altyn.kg .button. primary = yellow, secondary = orange, inverted = #262626, white, outline, filter, text (caps, growing underline). */
export function Button({ variant = 'primary', size = 'big', tone, onDark = false, icon, counter, href, as, className, children, ...rest }) {
  ensureCss('aa-css-button', CSS);
  const tag = as || (href ? 'a' : 'button');
  const props = { className: cx('aa-btn', 'aa-btn--' + variant, size === 'small' && 'aa-btn--small', tone === 'yellow' && 'aa-btn--yellow', onDark && 'aa-btn--on-dark', className), ...rest };
  if (tag === 'button' && !props.type) props.type = 'button';
  if (href) props.href = href;
  return h(tag, props,
    icon ? h('span', { className: 'aa-btn__icon', 'aria-hidden': true }, icon) : null,
    children,
    counter != null ? h('span', { className: 'aa-btn__counter' }, '(' + counter + ')') : null);
}
