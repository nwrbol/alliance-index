/* Alliance Altyn DS — compiled component. React is read from the global at call time. */
const h = (...a) => React.createElement(...a);
function ensureCss(id, css) { if (typeof document === 'undefined' || document.getElementById(id)) return; const s = document.createElement('style'); s.id = id; s.textContent = css; document.head.appendChild(s); }
function cx(...a) { return a.filter(Boolean).join(' '); }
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

function fmtSize(b) { const kb = b / 1024; return kb >= 1024 ? (kb / 1024).toFixed(1) + ' МБ' : Math.max(1, Math.round(kb)) + ' КБ'; }
const UploadIcon = () => h('svg', { width: 22, height: 22, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', strokeWidth: 1.8, strokeLinecap: 'round', strokeLinejoin: 'round', 'aria-hidden': true },
  h('path', { d: 'M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4' }), h('polyline', { points: '17 8 12 3 7 8' }), h('line', { x1: 12, y1: 3, x2: 12, y2: 15 }));
/** FileUploader — Figma /UI-kit/FileUploader: grey #F4F4F4 drop area, radius 12, dashed until filled. */
export function FileUploader({ label = 'Прикрепить файл', hint = 'PDF, DOC, XLS, JPG, PNG · до 10 МБ', accept, multiple = false, error, onChange, className, ...rest }) {
  ensureCss('aa-css-upload', CSS);
  const [files, setFiles] = React.useState([]);
  const handle = (e) => { const list = Array.from(e.target.files || []); setFiles(list); if (onChange) onChange(multiple ? list : list[0] || null); };
  const filled = files.length > 0;
  const title = filled ? files.map((f) => f.name).join(', ') : label;
  const sub = typeof error === 'string' ? error : filled ? files.reduce((s, f) => s + f.size, 0) && fmtSize(files.reduce((s, f) => s + f.size, 0)) + ' · нажмите, чтобы заменить' : hint;
  return h('label', { className: cx('aa-upload', filled && 'aa-upload--filled', error && 'aa-upload--error', className), ...rest },
    h('input', { type: 'file', className: 'aa-upload__input', accept, multiple, onChange: handle }),
    h('span', { className: 'aa-upload__icon' }, h(UploadIcon)),
    h('span', { className: 'aa-upload__text' },
      h('span', { className: 'aa-upload__title' }, title),
      h('span', { className: 'aa-upload__hint' }, sub)));
}
