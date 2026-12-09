(() => {

const __ds_ns = (window.AllianceAltynDesignSystem_ab1ff2 = window.AllianceAltynDesignSystem_ab1ff2 || {});

const __ds_scope = {};

(__ds_ns.__errors = __ds_ns.__errors || []);

// components/Button/Button.jsx
try { (() => {
/* Alliance Altyn DS — compiled component (source: alliance-altyn.kg theme + Figma /UI-kit). React is read from the global at call time. */
const h = (...a) => React.createElement(...a);
function ensureCss(id, css) {
  if (typeof document === 'undefined' || document.getElementById(id)) return;
  const s = document.createElement('style');
  s.id = id;
  s.textContent = css;
  document.head.appendChild(s);
}
function cx(...a) {
  return a.filter(Boolean).join(' ');
}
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
function Button({
  variant = 'primary',
  size = 'big',
  tone,
  onDark = false,
  icon,
  counter,
  href,
  as,
  className,
  children,
  ...rest
}) {
  ensureCss('aa-css-button', CSS);
  const tag = as || (href ? 'a' : 'button');
  const props = {
    className: cx('aa-btn', 'aa-btn--' + variant, size === 'small' && 'aa-btn--small', tone === 'yellow' && 'aa-btn--yellow', onDark && 'aa-btn--on-dark', className),
    ...rest
  };
  if (tag === 'button' && !props.type) props.type = 'button';
  if (href) props.href = href;
  return h(tag, props, icon ? h('span', {
    className: 'aa-btn__icon',
    'aria-hidden': true
  }, icon) : null, children, counter != null ? h('span', {
    className: 'aa-btn__counter'
  }, '(' + counter + ')') : null);
}
Object.assign(__ds_scope, { Button });
})(); } catch (e) { __ds_ns.__errors.push({ path: "components/Button/Button.jsx", error: String((e && e.message) || e) }); }

// components/Choice/Checkbox.jsx
try { (() => {
/* Alliance Altyn DS — compiled component (source: alliance-altyn.kg theme + Figma /UI-kit). React is read from the global at call time. */
const h = (...a) => React.createElement(...a);
function ensureCss(id, css) {
  if (typeof document === 'undefined' || document.getElementById(id)) return;
  const s = document.createElement('style');
  s.id = id;
  s.textContent = css;
  document.head.appendChild(s);
}
function cx(...a) {
  return a.filter(Boolean).join(' ');
}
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
function Checkbox({
  label,
  surface = false,
  className,
  disabled,
  ...rest
}) {
  ensureCss('aa-css-choice', CSS);
  return h('label', {
    className: cx('aa-choice', surface && 'aa-choice--surface', disabled && 'aa-choice--disabled', className)
  }, h('input', {
    type: 'checkbox',
    className: 'aa-choice__input',
    disabled,
    ...rest
  }), h('span', {
    className: 'aa-choice__box',
    'aria-hidden': true
  }), label != null ? h('span', {
    className: 'aa-choice__label'
  }, label) : null);
}
Object.assign(__ds_scope, { Checkbox });
})(); } catch (e) { __ds_ns.__errors.push({ path: "components/Choice/Checkbox.jsx", error: String((e && e.message) || e) }); }

// components/Choice/Radio.jsx
try { (() => {
/* Alliance Altyn DS — compiled component (source: alliance-altyn.kg theme + Figma /UI-kit). React is read from the global at call time. */
const h = (...a) => React.createElement(...a);
function ensureCss(id, css) {
  if (typeof document === 'undefined' || document.getElementById(id)) return;
  const s = document.createElement('style');
  s.id = id;
  s.textContent = css;
  document.head.appendChild(s);
}
function cx(...a) {
  return a.filter(Boolean).join(' ');
}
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

/** Radio — site: 16×16 circle; checked = 1px orange ring + 8px orange dot scaling 0→1 in .3s. */
function Radio({
  label,
  surface = false,
  className,
  disabled,
  ...rest
}) {
  ensureCss('aa-css-choice', CSS);
  return h('label', {
    className: cx('aa-choice', surface && 'aa-choice--surface', disabled && 'aa-choice--disabled', className)
  }, h('input', {
    type: 'radio',
    className: 'aa-choice__input',
    disabled,
    ...rest
  }), h('span', {
    className: 'aa-choice__dot',
    'aria-hidden': true
  }), label != null ? h('span', {
    className: 'aa-choice__label'
  }, label) : null);
}
Object.assign(__ds_scope, { Radio });
})(); } catch (e) { __ds_ns.__errors.push({ path: "components/Choice/Radio.jsx", error: String((e && e.message) || e) }); }

// components/CrossGrid/Cross.jsx
try { (() => {
/* Alliance Altyn DS — compiled component (source: alliance-altyn.kg theme + Figma /UI-kit). React is read from the global at call time. */
const h = (...a) => React.createElement(...a);
function ensureCss(id, css) {
  if (typeof document === 'undefined' || document.getElementById(id)) return;
  const s = document.createElement('style');
  s.id = id;
  s.textContent = css;
  document.head.appendChild(s);
}
function cx(...a) {
  return a.filter(Boolean).join(' ');
}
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
.aa-cross--bg-dark{background:var(--corp-black)}`;

/** Cross — the "+" in a square pad. Lines stop at the pad edge, so the gap line→cross is (size − bar) / 2 = 14px. */
function Cross({
  color = 'orange',
  size = 'md',
  bg = 'white',
  className,
  ...rest
}) {
  ensureCss('aa-css-cross', CSS);
  return h('span', {
    className: cx('aa-cross', size === 'sm' && 'aa-cross--sm', color !== 'orange' && 'aa-cross--' + color, bg !== 'white' && 'aa-cross--bg-' + bg, className),
    'aria-hidden': true,
    ...rest
  });
}
Object.assign(__ds_scope, { Cross });
})(); } catch (e) { __ds_ns.__errors.push({ path: "components/CrossGrid/Cross.jsx", error: String((e && e.message) || e) }); }

// components/CrossGrid/CrossGrid.jsx
try { (() => {
/* Alliance Altyn DS — compiled component (source: alliance-altyn.kg theme + Figma /UI-kit). React is read from the global at call time. */
const h = (...a) => React.createElement(...a);
function ensureCss(id, css) {
  if (typeof document === 'undefined' || document.getElementById(id)) return;
  const s = document.createElement('style');
  s.id = id;
  s.textContent = css;
  document.head.appendChild(s);
}
function cx(...a) {
  return a.filter(Boolean).join(' ');
}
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
function Cross({
  color = 'orange',
  size = 'md',
  bg = 'white',
  className,
  ...rest
}) {
  ensureCss('aa-css-cross', CSS);
  return h('span', {
    className: cx('aa-cross', size === 'sm' && 'aa-cross--sm', color !== 'orange' && 'aa-cross--' + color, bg !== 'white' && 'aa-cross--bg-' + bg, className),
    'aria-hidden': true,
    ...rest
  });
}

/** CrossGridItem — one cell. Draws top+left lines and the tl cross; right/bottom/tr/bl/br only on the last column/row (set by CrossGrid). */
function CrossGridItem({
  span = 2,
  interactive = false,
  href,
  crossColor,
  crossBg = 'white',
  _lastCol = false,
  _lastRow = false,
  _cross = 'gray',
  className,
  style,
  children,
  ...rest
}) {
  ensureCss('aa-css-xg', CSS);
  const c = crossColor || _cross;
  const cross = pos => h(Cross, {
    key: pos,
    color: c,
    bg: crossBg,
    className: 'aa-xg__cross--' + pos
  });
  return h('div', {
    className: cx('aa-xg__item', interactive && 'aa-xg__item--interactive', className),
    style: {
      '--xg-span': span,
      ...style
    },
    ...rest
  }, h('span', {
    className: 'aa-xg__line aa-xg__line--t'
  }), h('span', {
    className: 'aa-xg__line aa-xg__line--l'
  }), _lastCol ? h('span', {
    className: 'aa-xg__line aa-xg__line--r'
  }) : null, _lastRow ? h('span', {
    className: 'aa-xg__line aa-xg__line--b'
  }) : null, cross('tl'), _lastCol ? cross('tr') : null, _lastRow ? cross('bl') : null, _lastCol && _lastRow ? cross('br') : null, children, href ? h('a', {
    className: 'aa-xg__link',
    href,
    'aria-label': typeof children === 'string' ? children : undefined
  }) : null);
}
/** CrossGrid — 6-column grid (2 on mobile), 40px gutters, 1px lines mid-gutter, "+" pads on every intersection. */
function CrossGrid({
  columns = 6,
  crossColor = 'gray',
  minHeight,
  className,
  style,
  children,
  ...rest
}) {
  ensureCss('aa-css-xg', CSS);
  const kids = React.Children.toArray(children);
  let col = 0,
    row = 0;
  const pos = [];
  kids.forEach(k => {
    const span = Math.min(columns, k.props && k.props.span || 2);
    if (col + span > columns) {
      col = 0;
      row++;
    }
    pos.push({
      col,
      row,
      span
    });
    col += span;
    if (col >= columns) {
      col = 0;
      row++;
    }
  });
  const lastRow = pos.length ? Math.max(...pos.map(p => p.row)) : 0;
  return h('div', {
    className: cx('aa-xg', className),
    style: {
      '--xg-cols': columns,
      ...(minHeight ? {
        '--xg-min-h': minHeight
      } : {}),
      ...style
    },
    ...rest
  }, kids.map((k, i) => React.isValidElement(k) ? React.cloneElement(k, {
    _lastCol: pos[i].col + pos[i].span >= columns,
    _lastRow: pos[i].row === lastRow,
    _cross: crossColor
  }) : k));
}
Object.assign(__ds_scope, { CrossGridItem, CrossGrid });
})(); } catch (e) { __ds_ns.__errors.push({ path: "components/CrossGrid/CrossGrid.jsx", error: String((e && e.message) || e) }); }

// components/DecorLine/DecorLine.jsx
try { (() => {
/* Alliance Altyn DS — compiled component (source: alliance-altyn.kg theme + Figma /UI-kit). React is read from the global at call time. */
const h = (...a) => React.createElement(...a);
function ensureCss(id, css) {
  if (typeof document === 'undefined' || document.getElementById(id)) return;
  const s = document.createElement('style');
  s.id = id;
  s.textContent = css;
  document.head.appendChild(s);
}
function cx(...a) {
  return a.filter(Boolean).join(' ');
}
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
function Cross({
  color = 'orange',
  size = 'md',
  bg = 'white',
  className,
  ...rest
}) {
  ensureCss('aa-css-cross', CSS);
  return h('span', {
    className: cx('aa-cross', size === 'sm' && 'aa-cross--sm', color !== 'orange' && 'aa-cross--' + color, bg !== 'white' && 'aa-cross--bg-' + bg, className),
    'aria-hidden': true,
    ...rest
  });
}

/** DecorLine — flex row of 1px segments and "+" pads with the 14px line→cross gap (hero overlay lines, preloader). */
function DecorLine({
  plus = 2,
  color = 'gray',
  crossBg = 'transparent',
  size = 'md',
  className,
  ...rest
}) {
  ensureCss('aa-css-decor', CSS);
  const crossColor = color === 'gray' ? 'gray' : color;
  const kids = [h('span', {
    key: 'l0',
    className: 'aa-decor__line'
  })];
  for (let i = 0; i < Math.max(0, plus); i++) {
    kids.push(h(Cross, {
      key: 'c' + i,
      color: crossColor,
      bg: crossBg,
      size
    }));
    kids.push(h('span', {
      key: 'l' + (i + 1),
      className: 'aa-decor__line'
    }));
  }
  return h('div', {
    className: cx('aa-decor', color !== 'gray' && 'aa-decor--' + color, className),
    'aria-hidden': true,
    ...rest
  }, kids);
}
Object.assign(__ds_scope, { DecorLine });
})(); } catch (e) { __ds_ns.__errors.push({ path: "components/DecorLine/DecorLine.jsx", error: String((e && e.message) || e) }); }

// components/Field/Input.jsx
try { (() => {
/* Alliance Altyn DS — compiled component. React is read from the global at call time. */
const h = (...a) => React.createElement(...a);
function ensureCss(id, css) {
  if (typeof document === 'undefined' || document.getElementById(id)) return;
  const s = document.createElement('style');
  s.id = id;
  s.textContent = css;
  document.head.appendChild(s);
}
function cx(...a) {
  return a.filter(Boolean).join(' ');
}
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
function Field({
  label,
  helper,
  error,
  id,
  className,
  style,
  control
}) {
  const isErr = !!error;
  const msg = typeof error === 'string' ? error : helper;
  return h('div', {
    className: cx('aa-field', isErr && 'aa-field--error', className),
    style
  }, label ? h('label', {
    className: 'aa-field__label',
    htmlFor: id
  }, label) : null, control, msg ? h('div', {
    className: 'aa-field__helper'
  }, msg) : null);
}

/** Input — Figma /UI-kit/Input. h52 · radius 12 · white · states hover/focus/error/disabled. */
function Input({
  label,
  helper,
  error,
  id,
  className,
  style,
  ...rest
}) {
  ensureCss('aa-css-field', CSS);
  const uid = React.useId();
  const inputId = id || uid;
  return Field({
    label,
    helper,
    error,
    id: inputId,
    className,
    style,
    control: h('input', {
      id: inputId,
      className: 'aa-input',
      'aria-invalid': error ? true : undefined,
      ...rest
    })
  });
}
Object.assign(__ds_scope, { Input });
})(); } catch (e) { __ds_ns.__errors.push({ path: "components/Field/Input.jsx", error: String((e && e.message) || e) }); }

// components/Field/Select.jsx
try { (() => {
/* Alliance Altyn DS — compiled component. React is read from the global at call time. */
const h = (...a) => React.createElement(...a);
function ensureCss(id, css) {
  if (typeof document === 'undefined' || document.getElementById(id)) return;
  const s = document.createElement('style');
  s.id = id;
  s.textContent = css;
  document.head.appendChild(s);
}
function cx(...a) {
  return a.filter(Boolean).join(' ');
}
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
function Field({
  label,
  helper,
  error,
  id,
  className,
  style,
  control
}) {
  const isErr = !!error;
  const msg = typeof error === 'string' ? error : helper;
  return h('div', {
    className: cx('aa-field', isErr && 'aa-field--error', className),
    style
  }, label ? h('label', {
    className: 'aa-field__label',
    htmlFor: id
  }, label) : null, control, msg ? h('div', {
    className: 'aa-field__helper'
  }, msg) : null);
}

/** Select — native select styled as Input, chevron on the right. options: string[] | {value,label}[] */
function Select({
  label,
  helper,
  error,
  id,
  options = [],
  placeholder,
  value,
  defaultValue,
  onChange,
  className,
  style,
  ...rest
}) {
  ensureCss('aa-css-field', CSS);
  const uid = React.useId();
  const inputId = id || uid;
  const [inner, setInner] = React.useState(defaultValue ?? '');
  const current = value !== undefined ? value : inner;
  const handle = e => {
    if (value === undefined) setInner(e.target.value);
    if (onChange) onChange(e);
  };
  const opts = options.map(o => typeof o === 'string' ? {
    value: o,
    label: o
  } : o);
  return Field({
    label,
    helper,
    error,
    id: inputId,
    className,
    style,
    control: h('select', {
      id: inputId,
      className: cx('aa-input', 'aa-select', current === '' && 'aa-select--empty'),
      value: current,
      onChange: handle,
      'aria-invalid': error ? true : undefined,
      ...rest
    }, placeholder ? h('option', {
      value: ''
    }, placeholder) : null, opts.map(o => h('option', {
      key: o.value,
      value: o.value
    }, o.label)))
  });
}
Object.assign(__ds_scope, { Select });
})(); } catch (e) { __ds_ns.__errors.push({ path: "components/Field/Select.jsx", error: String((e && e.message) || e) }); }

// components/Field/Textarea.jsx
try { (() => {
/* Alliance Altyn DS — compiled component. React is read from the global at call time. */
const h = (...a) => React.createElement(...a);
function ensureCss(id, css) {
  if (typeof document === 'undefined' || document.getElementById(id)) return;
  const s = document.createElement('style');
  s.id = id;
  s.textContent = css;
  document.head.appendChild(s);
}
function cx(...a) {
  return a.filter(Boolean).join(' ');
}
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
function Field({
  label,
  helper,
  error,
  id,
  className,
  style,
  control
}) {
  const isErr = !!error;
  const msg = typeof error === 'string' ? error : helper;
  return h('div', {
    className: cx('aa-field', isErr && 'aa-field--error', className),
    style
  }, label ? h('label', {
    className: 'aa-field__label',
    htmlFor: id
  }, label) : null, control, msg ? h('div', {
    className: 'aa-field__helper'
  }, msg) : null);
}

/** Textarea — same field anatomy as Input, auto height, vertical resize. */
function Textarea({
  label,
  helper,
  error,
  id,
  rows = 4,
  className,
  style,
  ...rest
}) {
  ensureCss('aa-css-field', CSS);
  const uid = React.useId();
  const inputId = id || uid;
  return Field({
    label,
    helper,
    error,
    id: inputId,
    className,
    style,
    control: h('textarea', {
      id: inputId,
      rows,
      className: 'aa-input aa-textarea',
      'aria-invalid': error ? true : undefined,
      ...rest
    })
  });
}
Object.assign(__ds_scope, { Textarea });
})(); } catch (e) { __ds_ns.__errors.push({ path: "components/Field/Textarea.jsx", error: String((e && e.message) || e) }); }

// components/FileUploader/FileUploader.jsx
try { (() => {
/* Alliance Altyn DS — compiled component. React is read from the global at call time. */
const h = (...a) => React.createElement(...a);
function ensureCss(id, css) {
  if (typeof document === 'undefined' || document.getElementById(id)) return;
  const s = document.createElement('style');
  s.id = id;
  s.textContent = css;
  document.head.appendChild(s);
}
function cx(...a) {
  return a.filter(Boolean).join(' ');
}
const CSS = `.aa-upload{box-sizing:border-box;display:flex;align-items:center;gap:var(--sp-4);padding:var(--sp-5);background:var(--corp-gray-100);border:1px dashed var(--corp-gray-400);border-radius:var(--radius-md);cursor:pointer;font-family:var(--font-sans);transition:border-color var(--dur-fast),background var(--dur-fast)}
.aa-upload:hover{border-color:var(--corp-orange)}
.aa-upload--filled{border-style:solid;border-color:var(--corp-gray-300)}
.aa-upload--error{border-style:solid;border-color:var(--corp-avariya)}
.aa-upload__input{display:none}
.aa-upload__icon{flex:none;width:var(--sp-10);height:var(--sp-10);border-radius:var(--radius-sm);background:var(--corp-white);color:var(--fg-primary);display:flex;align-items:center;justify-content:center}
.aa-upload__text{display:flex;flex-direction:column;gap:2px;min-width:0}
.aa-upload__title{font-size:var(--fs-body-sm);font-weight:500;color:var(--fg-primary);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.aa-upload__hint{font-size:var(--fs-caption);color:var(--fg-secondary)}
.aa-upload--error .aa-upload__hint{color:var(--corp-avariya)}`;
function fmtSize(b) {
  const kb = b / 1024;
  return kb >= 1024 ? (kb / 1024).toFixed(1) + ' МБ' : Math.max(1, Math.round(kb)) + ' КБ';
}
const UploadIcon = () => h('svg', {
  width: 22,
  height: 22,
  viewBox: '0 0 24 24',
  fill: 'none',
  stroke: 'currentColor',
  strokeWidth: 1.8,
  strokeLinecap: 'round',
  strokeLinejoin: 'round',
  'aria-hidden': true
}, h('path', {
  d: 'M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4'
}), h('polyline', {
  points: '17 8 12 3 7 8'
}), h('line', {
  x1: 12,
  y1: 3,
  x2: 12,
  y2: 15
}));
/** FileUploader — Figma /UI-kit/FileUploader: grey #F4F4F4 drop area, radius 12, dashed until filled. */
function FileUploader({
  label = 'Прикрепить файл',
  hint = 'PDF, DOC, XLS, JPG, PNG · до 10 МБ',
  accept,
  multiple = false,
  error,
  onChange,
  className,
  ...rest
}) {
  ensureCss('aa-css-upload', CSS);
  const [files, setFiles] = React.useState([]);
  const handle = e => {
    const list = Array.from(e.target.files || []);
    setFiles(list);
    if (onChange) onChange(multiple ? list : list[0] || null);
  };
  const filled = files.length > 0;
  const title = filled ? files.map(f => f.name).join(', ') : label;
  const sub = typeof error === 'string' ? error : filled ? files.reduce((s, f) => s + f.size, 0) && fmtSize(files.reduce((s, f) => s + f.size, 0)) + ' · нажмите, чтобы заменить' : hint;
  return h('label', {
    className: cx('aa-upload', filled && 'aa-upload--filled', error && 'aa-upload--error', className),
    ...rest
  }, h('input', {
    type: 'file',
    className: 'aa-upload__input',
    accept,
    multiple,
    onChange: handle
  }), h('span', {
    className: 'aa-upload__icon'
  }, h(UploadIcon)), h('span', {
    className: 'aa-upload__text'
  }, h('span', {
    className: 'aa-upload__title'
  }, title), h('span', {
    className: 'aa-upload__hint'
  }, sub)));
}
Object.assign(__ds_scope, { FileUploader });
})(); } catch (e) { __ds_ns.__errors.push({ path: "components/FileUploader/FileUploader.jsx", error: String((e && e.message) || e) }); }

// components/IconButton/IconButton.jsx
try { (() => {
/* Alliance Altyn DS — compiled component (source: alliance-altyn.kg theme + Figma /UI-kit). React is read from the global at call time. */
const h = (...a) => React.createElement(...a);
function ensureCss(id, css) {
  if (typeof document === 'undefined' || document.getElementById(id)) return;
  const s = document.createElement('style');
  s.id = id;
  s.textContent = css;
  document.head.appendChild(s);
}
function cx(...a) {
  return a.filter(Boolean).join(' ');
}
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
function IconButton({
  variant = 'secondary',
  size = 'big',
  round = false,
  label,
  href,
  as,
  className,
  children,
  ...rest
}) {
  ensureCss('aa-css-ibtn', CSS);
  const tag = as || (href ? 'a' : 'button');
  const props = {
    className: cx('aa-ibtn', 'aa-ibtn--' + variant, size === 'small' && 'aa-ibtn--small', round && 'aa-ibtn--round', className),
    ...rest
  };
  if (tag === 'button' && !props.type) props.type = 'button';
  if (href) props.href = href;
  return h(tag, props, label != null ? label : children);
}
Object.assign(__ds_scope, { IconButton });
})(); } catch (e) { __ds_ns.__errors.push({ path: "components/IconButton/IconButton.jsx", error: String((e && e.message) || e) }); }

// components/LangSwitch/LangSwitch.jsx
try { (() => {
/* Alliance Altyn DS — compiled component (source: alliance-altyn.kg theme + Figma /UI-kit). React is read from the global at call time. */
const h = (...a) => React.createElement(...a);
function ensureCss(id, css) {
  if (typeof document === 'undefined' || document.getElementById(id)) return;
  const s = document.createElement('style');
  s.id = id;
  s.textContent = css;
  document.head.appendChild(s);
}
function cx(...a) {
  return a.filter(Boolean).join(' ');
}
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
function LangSwitch({
  languages = [{
    code: 'ru',
    label: 'Русский'
  }, {
    code: 'ky',
    label: 'Кыргызча'
  }, {
    code: 'en',
    label: 'English'
  }],
  value,
  defaultValue,
  onChange,
  light = false,
  align = 'left',
  className,
  ...rest
}) {
  ensureCss('aa-css-lang', CSS);
  const [open, setOpen] = React.useState(false);
  const [inner, setInner] = React.useState(defaultValue || languages[0] && languages[0].code);
  const current = value !== undefined ? value : inner;
  const pick = code => {
    if (value === undefined) setInner(code);
    if (onChange) onChange(code);
    setOpen(false);
  };
  return h('div', {
    className: cx('aa-lang', light && 'aa-lang--light', align === 'right' && 'aa-lang--right', className),
    ...rest
  }, h('button', {
    type: 'button',
    className: 'aa-lang__btn',
    'aria-haspopup': 'listbox',
    'aria-expanded': open,
    onClick: () => setOpen(!open)
  }, current), open ? h('div', {
    className: 'aa-lang__menu',
    role: 'listbox'
  }, languages.map(l => h('button', {
    key: l.code,
    type: 'button',
    role: 'option',
    'aria-selected': l.code === current,
    className: cx('aa-lang__item', l.code === current && 'aa-lang__item--active'),
    onClick: () => pick(l.code)
  }, l.label))) : null);
}
Object.assign(__ds_scope, { LangSwitch });
})(); } catch (e) { __ds_ns.__errors.push({ path: "components/LangSwitch/LangSwitch.jsx", error: String((e && e.message) || e) }); }

// components/LinkCard/LinkCard.jsx
try { (() => {
/* Alliance Altyn DS — compiled component (source: alliance-altyn.kg theme + Figma /UI-kit). React is read from the global at call time. */
const h = (...a) => React.createElement(...a);
function ensureCss(id, css) {
  if (typeof document === 'undefined' || document.getElementById(id)) return;
  const s = document.createElement('style');
  s.id = id;
  s.textContent = css;
  document.head.appendChild(s);
}
function cx(...a) {
  return a.filter(Boolean).join(' ');
}
const CSS = `.aa-lcard{position:relative;display:flex;flex-direction:column;justify-content:space-between;gap:var(--sp-12);box-sizing:border-box;height:100%;padding:var(--sp-5);color:var(--fg-primary);text-decoration:none;font-family:var(--font-sans)}
.aa-lcard__head{display:flex;justify-content:space-between;align-items:flex-start;gap:var(--sp-3)}
.aa-lcard__title{margin:0;font-size:var(--fs-card);font-weight:400;line-height:var(--lh-card)}
.aa-lcard__arrow{flex:none;display:inline-flex;align-items:center;justify-content:center;width:var(--sp-6);height:var(--sp-6);border-radius:var(--radius-md);color:var(--fg-primary);transition:background-color var(--dur-slow)}
.aa-lcard:hover .aa-lcard__arrow{background:var(--corp-gray-100)}
.aa-lcard__img{align-self:flex-end;width:50%;aspect-ratio:150/100;object-fit:cover;border-radius:var(--radius-card);background:var(--corp-gray-100);display:block}
@media (max-width:768px){.aa-lcard{padding:var(--sp-3) 0;gap:var(--sp-2)}.aa-lcard__img{width:45%;aspect-ratio:70/50;border-radius:var(--radius-md)}}`;
const ArrowUpRight = () => h('svg', {
  width: 16,
  height: 16,
  viewBox: '0 0 24 24',
  fill: 'none',
  stroke: 'currentColor',
  strokeWidth: 1.5,
  strokeLinecap: 'round',
  strokeLinejoin: 'round',
  'aria-hidden': true
}, h('path', {
  d: 'M7 17L17 7M8 7h9v9'
}));
/** LinkCard — cross-grid link cell: 24px title, ↗ top-right, image bottom-right (radius 24). Put inside CrossGridItem interactive. */
function LinkCard({
  title,
  image,
  imageAlt = '',
  href,
  as,
  className,
  children,
  ...rest
}) {
  ensureCss('aa-css-lcard', CSS);
  const tag = as || (href ? 'a' : 'div');
  const props = {
    className: cx('aa-lcard', className),
    ...rest
  };
  if (href) props.href = href;
  return h(tag, props, h('div', {
    className: 'aa-lcard__head'
  }, h('h3', {
    className: 'aa-lcard__title'
  }, title), h('span', {
    className: 'aa-lcard__arrow',
    'aria-hidden': true
  }, h(ArrowUpRight))), children, image ? h('img', {
    className: 'aa-lcard__img',
    src: image,
    alt: imageAlt
  }) : null);
}
Object.assign(__ds_scope, { LinkCard });
})(); } catch (e) { __ds_ns.__errors.push({ path: "components/LinkCard/LinkCard.jsx", error: String((e && e.message) || e) }); }

// components/SectionTitle/SectionTitle.jsx
try { (() => {
/* Alliance Altyn DS — compiled component (source: alliance-altyn.kg theme + Figma /UI-kit). React is read from the global at call time. */
const h = (...a) => React.createElement(...a);
function ensureCss(id, css) {
  if (typeof document === 'undefined' || document.getElementById(id)) return;
  const s = document.createElement('style');
  s.id = id;
  s.textContent = css;
  document.head.appendChild(s);
}
function cx(...a) {
  return a.filter(Boolean).join(' ');
}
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
function Cross({
  color = 'orange',
  size = 'md',
  bg = 'white',
  className,
  ...rest
}) {
  ensureCss('aa-css-cross', CSS);
  return h('span', {
    className: cx('aa-cross', size === 'sm' && 'aa-cross--sm', color !== 'orange' && 'aa-cross--' + color, bg !== 'white' && 'aa-cross--bg-' + bg, className),
    'aria-hidden': true,
    ...rest
  });
}

/** SectionTitle — orange caps label (or a 32px heading) with a 1px line and three "+" pads at 1/7, 3/7, 5/7 of the decor. */
function SectionTitle({
  children,
  variant = 'label',
  as,
  crossColor = 'orange',
  crossBg = 'white',
  onDark = false,
  className,
  ...rest
}) {
  ensureCss('aa-css-sec', CSS);
  const tag = as || (variant === 'heading' ? 'h2' : 'div');
  return h('div', {
    className: cx('aa-sec', variant === 'heading' && 'aa-sec--heading', onDark && 'aa-sec--on-dark', className),
    ...rest
  }, h(tag, {
    className: 'aa-sec__title'
  }, children), h('div', {
    className: 'aa-sec__decor',
    'aria-hidden': true
  }, h(Cross, {
    color: crossColor,
    bg: crossBg
  }), h(Cross, {
    color: crossColor,
    bg: crossBg
  }), h(Cross, {
    color: crossColor,
    bg: crossBg
  })));
}
Object.assign(__ds_scope, { SectionTitle });
})(); } catch (e) { __ds_ns.__errors.push({ path: "components/SectionTitle/SectionTitle.jsx", error: String((e && e.message) || e) }); }

// components/StatCard/StatCard.jsx
try { (() => {
/* Alliance Altyn DS — compiled component. React is read from the global at call time. */
const h = (...a) => React.createElement(...a);
function ensureCss(id, css) {
  if (typeof document === 'undefined' || document.getElementById(id)) return;
  const s = document.createElement('style');
  s.id = id;
  s.textContent = css;
  document.head.appendChild(s);
}
function cx(...a) {
  return a.filter(Boolean).join(' ');
}
const CSS = `.aa-stat{box-sizing:border-box;border-radius:var(--radius-lg);padding:var(--sp-6);display:flex;flex-direction:column;justify-content:space-between;gap:var(--sp-3);min-height:calc(var(--sp-20) * 2);font-family:var(--font-sans);background:var(--corp-white);color:var(--fg-primary)}
.aa-stat--yellow{background:var(--corp-yellow-soft)}
.aa-stat--dark{background:var(--corp-black);color:var(--corp-white)}
.aa-stat__label{font-size:var(--fs-caption);letter-spacing:0.06em;text-transform:uppercase;color:var(--fg-secondary)}
.aa-stat--dark .aa-stat__label{color:var(--fg-tertiary)}
.aa-stat__value{font-family:var(--font-number);font-weight:500;font-size:var(--fs-number-2);line-height:1;letter-spacing:-0.02em;color:var(--corp-orange);display:flex;align-items:baseline;gap:var(--sp-1)}
.aa-stat--dark .aa-stat__value{color:var(--corp-yellow)}
.aa-stat__unit{font-family:var(--font-sans);font-size:var(--fs-h4);font-weight:400;letter-spacing:0;color:var(--fg-secondary)}
.aa-stat--dark .aa-stat__unit{color:var(--fg-tertiary)}
.aa-stat__caption{font-size:var(--fs-body-sm);line-height:1.4}
.aa-stat--dark .aa-stat__caption{color:var(--fg-tertiary)}`;

/** StatCard — KPI tile: uppercase label, Lato numeral, caption. tone: light | yellow | dark */
function StatCard({
  label,
  value,
  unit,
  caption,
  tone = 'light',
  className,
  style,
  ...rest
}) {
  ensureCss('aa-css-stat', CSS);
  return h('div', {
    className: cx('aa-stat', tone !== 'light' && 'aa-stat--' + tone, className),
    style,
    ...rest
  }, label ? h('div', {
    className: 'aa-stat__label'
  }, label) : null, h('div', {
    className: 'aa-stat__value'
  }, value, unit ? h('span', {
    className: 'aa-stat__unit'
  }, unit) : null), caption ? h('div', {
    className: 'aa-stat__caption'
  }, caption) : null);
}
Object.assign(__ds_scope, { StatCard });
})(); } catch (e) { __ds_ns.__errors.push({ path: "components/StatCard/StatCard.jsx", error: String((e && e.message) || e) }); }

// components/Tabs/Tabs.jsx
try { (() => {
/* Alliance Altyn DS — compiled component. React is read from the global at call time. */
const h = (...a) => React.createElement(...a);
function ensureCss(id, css) {
  if (typeof document === 'undefined' || document.getElementById(id)) return;
  const s = document.createElement('style');
  s.id = id;
  s.textContent = css;
  document.head.appendChild(s);
}
function cx(...a) {
  return a.filter(Boolean).join(' ');
}
const CSS = `.aa-tabs{display:inline-flex;gap:var(--sp-1);font-family:var(--font-sans);max-width:100%;overflow-x:auto}
.aa-tabs--underline{gap:var(--sp-6);border-bottom:1px solid var(--border-default)}
.aa-tabs--on-dark.aa-tabs--underline{border-bottom-color:var(--border-inverted)}
.aa-tab{appearance:none;background:transparent;border:0;cursor:pointer;font:inherit;font-weight:500;font-size:var(--fs-body-sm);letter-spacing:-0.01em;color:var(--fg-secondary);padding:var(--sp-3) var(--sp-4);border-radius:var(--radius-md);white-space:nowrap;transition:color var(--dur-fast),background var(--dur-fast)}
.aa-tabs--pill .aa-tab:hover{background:var(--corp-gray-200);color:var(--fg-primary)}
.aa-tabs--pill .aa-tab[aria-selected="true"]{background:var(--corp-black);color:var(--corp-white)}
.aa-tabs--underline .aa-tab{padding:var(--sp-3) 0;border-radius:0;margin-bottom:-1px;border-bottom:2px solid transparent}
.aa-tabs--underline .aa-tab:hover{color:var(--fg-primary)}
.aa-tabs--underline .aa-tab[aria-selected="true"]{color:var(--fg-primary);border-bottom-color:var(--corp-orange)}
.aa-tabs--on-dark .aa-tab{color:var(--fg-tertiary)}
.aa-tabs--on-dark .aa-tab:hover{color:var(--corp-white);background:transparent}
.aa-tabs--on-dark.aa-tabs--pill .aa-tab[aria-selected="true"]{background:var(--corp-white);color:var(--corp-black)}
.aa-tabs--on-dark.aa-tabs--underline .aa-tab[aria-selected="true"]{color:var(--corp-white);border-bottom-color:var(--corp-yellow)}
.aa-tab:focus-visible{outline:2px solid var(--corp-orange);outline-offset:2px}`;

/** Tabs — pill (black active) or underline (orange rule). Controlled via value/onChange or uncontrolled via defaultValue. */
function Tabs({
  items = [],
  value,
  defaultValue,
  onChange,
  variant = 'pill',
  onDark = false,
  className,
  ...rest
}) {
  ensureCss('aa-css-tabs', CSS);
  const list = items.map(it => typeof it === 'string' ? {
    value: it,
    label: it
  } : it);
  const [inner, setInner] = React.useState(defaultValue ?? (list[0] && list[0].value));
  const current = value !== undefined ? value : inner;
  const pick = v => {
    if (value === undefined) setInner(v);
    if (onChange) onChange(v);
  };
  return h('div', {
    role: 'tablist',
    className: cx('aa-tabs', 'aa-tabs--' + variant, onDark && 'aa-tabs--on-dark', className),
    ...rest
  }, list.map(it => h('button', {
    key: it.value,
    type: 'button',
    role: 'tab',
    className: 'aa-tab',
    'aria-selected': current === it.value,
    onClick: () => pick(it.value)
  }, it.label)));
}
Object.assign(__ds_scope, { Tabs });
})(); } catch (e) { __ds_ns.__errors.push({ path: "components/Tabs/Tabs.jsx", error: String((e && e.message) || e) }); }

// components/Tag/Badge.jsx
try { (() => {
/* Alliance Altyn DS — compiled component (source: alliance-altyn.kg theme + Figma /UI-kit). React is read from the global at call time. */
const h = (...a) => React.createElement(...a);
function ensureCss(id, css) {
  if (typeof document === 'undefined' || document.getElementById(id)) return;
  const s = document.createElement('style');
  s.id = id;
  s.textContent = css;
  document.head.appendChild(s);
}
function cx(...a) {
  return a.filter(Boolean).join(' ');
}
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
const LABELS = {
  norma: 'Норма',
  avariya: 'Авария',
  success: 'Одобрено',
  error: 'Отклонено',
  info: 'На рассмотрении',
  pending: 'Ожидает',
  review: 'Рассмотрение',
  open: 'Приём заявок',
  done: 'Завершён',
  neutral: 'Черновик'
};
/** Badge — status pill 24px. Brandbook signals (norma/avariya) + portal statuses (success/error/info/pending/neutral). */
function Badge({
  status = 'neutral',
  dot = true,
  className,
  children,
  ...rest
}) {
  ensureCss('aa-css-tag', CSS);
  return h('span', {
    className: cx('aa-badge', 'aa-badge--' + status, className),
    ...rest
  }, dot ? h('span', {
    className: 'aa-badge__dot',
    'aria-hidden': true
  }) : null, children ?? LABELS[status]);
}
Object.assign(__ds_scope, { Badge });
})(); } catch (e) { __ds_ns.__errors.push({ path: "components/Tag/Badge.jsx", error: String((e && e.message) || e) }); }

// components/Tag/Tag.jsx
try { (() => {
/* Alliance Altyn DS — compiled component (source: alliance-altyn.kg theme + Figma /UI-kit). React is read from the global at call time. */
const h = (...a) => React.createElement(...a);
function ensureCss(id, css) {
  if (typeof document === 'undefined' || document.getElementById(id)) return;
  const s = document.createElement('style');
  s.id = id;
  s.textContent = css;
  document.head.appendChild(s);
}
function cx(...a) {
  return a.filter(Boolean).join(' ');
}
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
function Tag({
  variant = 'default',
  active = false,
  onClick,
  href,
  as,
  className,
  children,
  ...rest
}) {
  ensureCss('aa-css-tag', CSS);
  const tag = as || (href ? 'a' : onClick ? 'button' : 'span');
  const props = {
    className: cx('aa-tag', 'aa-tag--' + variant, active && 'aa-tag--active', className),
    onClick,
    ...rest
  };
  if (tag === 'button') {
    props.type = 'button';
    props['aria-pressed'] = active;
  }
  if (href) props.href = href;
  return h(tag, props, children);
}
Object.assign(__ds_scope, { Tag });
})(); } catch (e) { __ds_ns.__errors.push({ path: "components/Tag/Tag.jsx", error: String((e && e.message) || e) }); }

__ds_ns.Button = __ds_scope.Button;

__ds_ns.Checkbox = __ds_scope.Checkbox;

__ds_ns.Radio = __ds_scope.Radio;

__ds_ns.Cross = __ds_scope.Cross;

__ds_ns.CrossGridItem = __ds_scope.CrossGridItem;

__ds_ns.CrossGrid = __ds_scope.CrossGrid;

__ds_ns.DecorLine = __ds_scope.DecorLine;

__ds_ns.Input = __ds_scope.Input;

__ds_ns.Select = __ds_scope.Select;

__ds_ns.Textarea = __ds_scope.Textarea;

__ds_ns.FileUploader = __ds_scope.FileUploader;

__ds_ns.IconButton = __ds_scope.IconButton;

__ds_ns.LangSwitch = __ds_scope.LangSwitch;

__ds_ns.LinkCard = __ds_scope.LinkCard;

__ds_ns.SectionTitle = __ds_scope.SectionTitle;

__ds_ns.StatCard = __ds_scope.StatCard;

__ds_ns.Tabs = __ds_scope.Tabs;

__ds_ns.Badge = __ds_scope.Badge;

__ds_ns.Tag = __ds_scope.Tag;

})();
