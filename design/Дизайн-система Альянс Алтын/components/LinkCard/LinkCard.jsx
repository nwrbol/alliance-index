/* Alliance Altyn DS — compiled component (source: alliance-altyn.kg theme + Figma /UI-kit). React is read from the global at call time. */
const h = (...a) => React.createElement(...a);
function ensureCss(id, css) { if (typeof document === 'undefined' || document.getElementById(id)) return; const s = document.createElement('style'); s.id = id; s.textContent = css; document.head.appendChild(s); }
function cx(...a) { return a.filter(Boolean).join(' '); }
const CSS = `.aa-lcard{position:relative;display:flex;flex-direction:column;justify-content:space-between;gap:var(--sp-12);box-sizing:border-box;height:100%;padding:var(--sp-5);color:var(--fg-primary);text-decoration:none;font-family:var(--font-sans)}
.aa-lcard__head{display:flex;justify-content:space-between;align-items:flex-start;gap:var(--sp-3)}
.aa-lcard__title{margin:0;font-size:var(--fs-card);font-weight:400;line-height:var(--lh-card)}
.aa-lcard__arrow{flex:none;display:inline-flex;align-items:center;justify-content:center;width:var(--sp-6);height:var(--sp-6);border-radius:var(--radius-md);color:var(--fg-primary);transition:background-color var(--dur-slow)}
.aa-lcard:hover .aa-lcard__arrow{background:var(--corp-gray-100)}
.aa-lcard__img{align-self:flex-end;width:50%;aspect-ratio:150/100;object-fit:cover;border-radius:var(--radius-card);background:var(--corp-gray-100);display:block}
@media (max-width:768px){.aa-lcard{padding:var(--sp-3) 0;gap:var(--sp-2)}.aa-lcard__img{width:45%;aspect-ratio:70/50;border-radius:var(--radius-md)}}`;

const ArrowUpRight = () => h('svg', { width: 16, height: 16, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', strokeWidth: 1.5, strokeLinecap: 'round', strokeLinejoin: 'round', 'aria-hidden': true }, h('path', { d: 'M7 17L17 7M8 7h9v9' }));
/** LinkCard — cross-grid link cell: 24px title, ↗ top-right, image bottom-right (radius 24). Put inside CrossGridItem interactive. */
export function LinkCard({ title, image, imageAlt = '', href, as, className, children, ...rest }) {
  ensureCss('aa-css-lcard', CSS);
  const tag = as || (href ? 'a' : 'div');
  const props = { className: cx('aa-lcard', className), ...rest };
  if (href) props.href = href;
  return h(tag, props,
    h('div', { className: 'aa-lcard__head' }, h('h3', { className: 'aa-lcard__title' }, title), h('span', { className: 'aa-lcard__arrow', 'aria-hidden': true }, h(ArrowUpRight))),
    children,
    image ? h('img', { className: 'aa-lcard__img', src: image, alt: imageAlt }) : null);
}
