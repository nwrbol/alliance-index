/* Alliance Altyn DS — compiled component (source: alliance-altyn.kg theme + Figma /UI-kit). React is read from the global at call time. */
const h = (...a) => React.createElement(...a);
function ensureCss(id, css) { if (typeof document === 'undefined' || document.getElementById(id)) return; const s = document.createElement('style'); s.id = id; s.textContent = css; document.head.appendChild(s); }
function cx(...a) { return a.filter(Boolean).join(' '); }
const CSS = `.aa-cross{position:relative;display:inline-block;flex:none;box-sizing:border-box;width:var(--cross-size);height:var(--cross-size);background:var(--corp-white)}
.aa-cross::before,.aa-cross::after{content:"";position:absolute;top:50%;left:50%;transform:translate(-50%,-50%);background:var(--corp-orange);transition:background var(--dur-slow)}
.aa-cross::before{width:var(--cross-bar);height:var(--cross-stroke)}
.aa-cross::after{width:var(--cross-stroke);height:var(--cross-bar)}
.aa-cross--sm{width:var(--cross-size-sm);height:var(--cross-size-sm)}
.aa-cross--sm::before{width:var(--cross-bar-sm);height:var(--cross-stroke-sm)}
.aa-cross--sm::after{width:var(--cross-stroke-sm);height:var(--cross-bar-sm)}
.aa-cross--gray::before,.aa-cross--gray::after{background:var(--text-tertiary)}
.aa-cross--white::before,.aa-cross--white::after{background:var(--corp-white)}
.aa-cross--black::before,.aa-cross--black::after{background:var(--corp-black)}
.aa-cross--bg-transparent{background:transparent}
.aa-cross--bg-inherit{background:inherit}
.aa-cross--bg-surface{background:var(--corp-gray-100)}
.aa-cross--bg-dark{background:var(--corp-black)}

.aa-decor{display:flex;align-items:center;column-gap:var(--cross-gap);width:100%;color:var(--border-gray)}
.aa-decor--white{color:rgba(255,255,255,.75)}
.aa-decor--orange{color:var(--corp-orange)}
.aa-decor--black{color:var(--corp-black)}
.aa-decor__line{flex:1;height:1px;background:currentColor}`;

/** Cross — the "+" in a square pad. Lines stop at the pad edge, so the gap line→cross is (size − bar) / 2 = 14px. */
function Cross({ color = 'orange', size = 'md', bg = 'white', className, ...rest }) {
  ensureCss('aa-css-cross', CSS);
  return h('span', { className: cx('aa-cross', size === 'sm' && 'aa-cross--sm', color !== 'orange' && 'aa-cross--' + color, bg !== 'white' && 'aa-cross--bg-' + bg, className), 'aria-hidden': true, ...rest });
}

/** DecorLine — flex row of 1px segments and "+" pads with the 14px line→cross gap (hero overlay lines, preloader). */
export function DecorLine({ plus = 2, color = 'gray', crossBg = 'transparent', size = 'md', className, ...rest }) {
  ensureCss('aa-css-decor', CSS);
  const crossColor = color === 'gray' ? 'gray' : color;
  const kids = [h('span', { key: 'l0', className: 'aa-decor__line' })];
  for (let i = 0; i < Math.max(0, plus); i++) { kids.push(h(Cross, { key: 'c' + i, color: crossColor, bg: crossBg, size })); kids.push(h('span', { key: 'l' + (i + 1), className: 'aa-decor__line' })); }
  return h('div', { className: cx('aa-decor', color !== 'gray' && 'aa-decor--' + color, className), 'aria-hidden': true, ...rest }, kids);
}
