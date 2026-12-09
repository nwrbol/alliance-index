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

.aa-xg{display:grid;grid-template-columns:repeat(var(--xg-cols,6),minmax(0,1fr));column-gap:var(--gutter);row-gap:var(--gutter);padding:var(--gutter-sm) 0;position:relative;box-sizing:border-box}
.aa-xg__item{position:relative;grid-column:span var(--xg-span,2);min-height:var(--xg-min-h,12.5rem);box-sizing:border-box}
.aa-xg__item--interactive{cursor:pointer}
.aa-xg__item--interactive:hover{z-index:10}
.aa-xg__line{position:absolute;z-index:2;background:var(--line);transition:background var(--dur-slow)}
.aa-xg__line--t{left:0;right:0;top:calc(var(--gutter) / -2);height:1px}
.aa-xg__line--b{left:0;right:0;bottom:calc(var(--gutter) / -2);height:1px}
.aa-xg__line--l{top:0;bottom:0;left:calc(var(--gutter) / -2);width:1px}
.aa-xg__line--r{top:0;bottom:0;right:calc(var(--gutter) / -2);width:1px}
.aa-xg__item > .aa-cross{position:absolute;z-index:3}
.aa-xg__cross--tl{top:calc(var(--cross-size) * -1);left:calc(var(--cross-size) * -1)}
.aa-xg__cross--tr{top:calc(var(--cross-size) * -1);right:calc(var(--cross-size) * -1)}
.aa-xg__cross--bl{bottom:calc(var(--cross-size) * -1);left:calc(var(--cross-size) * -1)}
.aa-xg__cross--br{bottom:calc(var(--cross-size) * -1);right:calc(var(--cross-size) * -1)}
.aa-xg__item--interactive:hover .aa-xg__line{background:var(--corp-orange)}
.aa-xg__item--interactive:hover .aa-cross::before,.aa-xg__item--interactive:hover .aa-cross::after{background:var(--corp-orange)}
.aa-xg__link{position:absolute;inset:0;z-index:4}
@media (max-width:768px){
.aa-xg{grid-template-columns:repeat(2,minmax(0,1fr));column-gap:var(--gutter-sm)}
.aa-xg__item{grid-column:span 1}
.aa-xg__line--l{left:calc(var(--gutter-sm) / -2)}
.aa-xg__line--r{right:calc(var(--gutter-sm) / -2)}
.aa-xg__cross--tl,.aa-xg__cross--tr,.aa-xg__cross--bl,.aa-xg__cross--br{display:none}
}`;

/** Cross — the "+" in a square pad. Lines stop at the pad edge, so the gap line→cross is (size − bar) / 2 = 14px. */
function Cross({ color = 'orange', size = 'md', bg = 'white', className, ...rest }) {
  ensureCss('aa-css-cross', CSS);
  return h('span', { className: cx('aa-cross', size === 'sm' && 'aa-cross--sm', color !== 'orange' && 'aa-cross--' + color, bg !== 'white' && 'aa-cross--bg-' + bg, className), 'aria-hidden': true, ...rest });
}

/** CrossGridItem — one cell. Draws top+left lines and the tl cross; right/bottom/tr/bl/br only on the last column/row (set by CrossGrid). */
export function CrossGridItem({ span = 2, interactive = false, href, crossColor, crossBg = 'white', _lastCol = false, _lastRow = false, _cross = 'gray', className, style, children, ...rest }) {
  ensureCss('aa-css-xg', CSS);
  const c = crossColor || _cross;
  const cross = (pos) => h(Cross, { key: pos, color: c, bg: crossBg, className: 'aa-xg__cross--' + pos });
  return h('div', { className: cx('aa-xg__item', interactive && 'aa-xg__item--interactive', className), style: { '--xg-span': span, ...style }, ...rest },
    h('span', { className: 'aa-xg__line aa-xg__line--t' }), h('span', { className: 'aa-xg__line aa-xg__line--l' }),
    _lastCol ? h('span', { className: 'aa-xg__line aa-xg__line--r' }) : null,
    _lastRow ? h('span', { className: 'aa-xg__line aa-xg__line--b' }) : null,
    cross('tl'), _lastCol ? cross('tr') : null, _lastRow ? cross('bl') : null, (_lastCol && _lastRow) ? cross('br') : null,
    children,
    href ? h('a', { className: 'aa-xg__link', href, 'aria-label': typeof children === 'string' ? children : undefined }) : null);
}
/** CrossGrid — 6-column grid (2 on mobile), 40px gutters, 1px lines mid-gutter, "+" pads on every intersection. */
export function CrossGrid({ columns = 6, crossColor = 'gray', minHeight, className, style, children, ...rest }) {
  ensureCss('aa-css-xg', CSS);
  const kids = React.Children.toArray(children);
  let col = 0, row = 0; const pos = [];
  kids.forEach((k) => { const span = Math.min(columns, (k.props && k.props.span) || 2); if (col + span > columns) { col = 0; row++; } pos.push({ col, row, span }); col += span; if (col >= columns) { col = 0; row++; } });
  const lastRow = pos.length ? Math.max(...pos.map((p) => p.row)) : 0;
  return h('div', { className: cx('aa-xg', className), style: { '--xg-cols': columns, ...(minHeight ? { '--xg-min-h': minHeight } : {}), ...style }, ...rest },
    kids.map((k, i) => React.isValidElement(k) ? React.cloneElement(k, { _lastCol: pos[i].col + pos[i].span >= columns, _lastRow: pos[i].row === lastRow, _cross: crossColor }) : k));
}
