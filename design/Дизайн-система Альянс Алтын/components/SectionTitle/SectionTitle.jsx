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

.aa-sec{display:flex;align-items:center;gap:var(--gutter);width:100%;box-sizing:border-box}
.aa-sec__title{flex:none;margin:0;font-family:var(--font-sans);font-size:var(--fs-caption);font-weight:500;line-height:1;text-transform:uppercase;color:var(--corp-orange);white-space:nowrap}
.aa-sec--heading .aa-sec__title{font-size:var(--fs-h2);font-weight:600;line-height:1.1;letter-spacing:-0.01em;text-transform:none;color:var(--fg-primary);white-space:normal}
.aa-sec--on-dark .aa-sec__title{color:var(--corp-white)}
.aa-sec__decor{position:relative;flex:1;min-width:0;height:var(--cross-size)}
.aa-sec__decor::before{content:"";position:absolute;left:calc(var(--sp-6) * -1);right:0;top:50%;height:1px;background:var(--line);transform:translateY(-50%)}
.aa-sec--on-dark .aa-sec__decor::before{background:var(--border-inverted)}
.aa-sec__decor .aa-cross{position:absolute;top:0}
.aa-sec__decor .aa-cross:nth-of-type(1){left:calc(14.2857% - 34.29px)}
.aa-sec__decor .aa-cross:nth-of-type(2){left:calc(42.8571% - 22.86px)}
.aa-sec__decor .aa-cross:nth-of-type(3){left:calc(71.4286% - 11.43px)}
@media (max-width:768px){.aa-sec{gap:var(--gutter-sm)}.aa-sec__decor .aa-cross:nth-of-type(1),.aa-sec__decor .aa-cross:nth-of-type(2){display:none}.aa-sec__decor .aa-cross:nth-of-type(3){left:auto;right:0}}`;

/** Cross — the "+" in a square pad. Lines stop at the pad edge, so the gap line→cross is (size − bar) / 2 = 14px. */
function Cross({ color = 'orange', size = 'md', bg = 'white', className, ...rest }) {
  ensureCss('aa-css-cross', CSS);
  return h('span', { className: cx('aa-cross', size === 'sm' && 'aa-cross--sm', color !== 'orange' && 'aa-cross--' + color, bg !== 'white' && 'aa-cross--bg-' + bg, className), 'aria-hidden': true, ...rest });
}

/** SectionTitle — orange caps label (or a 32px heading) with a 1px line and three "+" pads at 1/7, 3/7, 5/7 of the decor. */
export function SectionTitle({ children, variant = 'label', as, crossColor = 'orange', crossBg = 'white', onDark = false, className, ...rest }) {
  ensureCss('aa-css-sec', CSS);
  const tag = as || (variant === 'heading' ? 'h2' : 'div');
  return h('div', { className: cx('aa-sec', variant === 'heading' && 'aa-sec--heading', onDark && 'aa-sec--on-dark', className), ...rest },
    h(tag, { className: 'aa-sec__title' }, children),
    h('div', { className: 'aa-sec__decor', 'aria-hidden': true }, h(Cross, { color: crossColor, bg: crossBg }), h(Cross, { color: crossColor, bg: crossBg }), h(Cross, { color: crossColor, bg: crossBg })));
}
