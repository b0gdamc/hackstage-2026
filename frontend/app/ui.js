// Small DOM helpers. All text goes through textContent (no HTML injection from data).

export function h(tag, attrs = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k === 'class') el.className = v;
    else if (k === 'style' && typeof v === 'object') Object.assign(el.style, v);
    else if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else if (k === 'text') el.textContent = v;
    else el.setAttribute(k, v === true ? '' : v);
  }
  for (const kid of kids.flat()) {
    if (kid == null || kid === false) continue;
    el.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
  }
  return el;
}

export const clear = (el, ...kids) => { el.replaceChildren(...kids.flat().filter(Boolean)); return el; };

export const tag = (kind, text) => h('span', {class: 'tag tag-' + kind}, text);
export const demoTag = (text = 'Date demo') => tag('demo', text);
export const realTag = (text = 'Date reale') => tag('real', text);
export const soonTag = (text = 'În curând') => tag('soon', text);

export function mmss(sec) {
  sec = Math.max(0, sec || 0);
  const m = Math.floor(sec / 60), s = Math.floor(sec % 60);
  return `${m}:${String(s).padStart(2, '0')}`;
}
export function clockAt(iso, plusMin = 0) {
  const d = new Date(new Date(iso).getTime() + plusMin * 60000);
  return d.toLocaleTimeString('ro-RO', {hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Bucharest'});
}
export function dayLabel(iso) {
  return new Date(iso).toLocaleDateString('ro-RO', {day: 'numeric', month: 'long', timeZone: 'Europe/Bucharest'});
}
export const shortName = f => (f || '').replace(/^\d{6}-[0-9a-f]{8}_/, '');
export const num = (x, d = 1) => (Math.round(x * 10 ** d) / 10 ** d).toLocaleString('ro-RO');

let toastTimer;
export function toast(msg) {
  const t = document.getElementById('toast');
  t.textContent = msg; t.classList.add('show');
  clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.remove('show'), 3200);
}

export function modal(title, body, {wide = true} = {}) {
  const root = document.getElementById('modalRoot');
  const close = () => { root.replaceChildren(); document.removeEventListener('keydown', onKey); };
  const onKey = e => { if (e.key === 'Escape') close(); };
  const box = h('div', {class: 'modal', role: 'dialog', 'aria-modal': 'true', 'aria-label': title, style: wide ? null : {width: 'min(520px,100%)'}},
    h('div', {class: 'modal-head'}, h('h2', {text: title}), h('button', {class: 'x', type: 'button', 'aria-label': 'Închide', onclick: close}, '×')),
    body);
  const bg = h('div', {class: 'modal-bg', onclick: e => { if (e.target === bg) close(); }}, box);
  root.replaceChildren(bg);
  document.addEventListener('keydown', onKey);
  box.querySelector('button, input, textarea')?.focus();
  return close;
}

// Score rows for the "why" card: [label, value 0..10, isAiScore]
export function scoreRows(rows) {
  const box = h('div', {class: 'scores'});
  for (const [label, v, ai] of rows) {
    if (v == null) continue;
    const pct = Math.max(0, Math.min(10, v)) * 10;
    box.append(h('span', {text: label}), h('span', {class: 'sb' + (ai ? ' ai' : '')}, h('i', {style: {width: pct + '%'}})),
      h('b', {text: num(v)}));
  }
  return box;
}

// Engine clip statuses (backend/pipeline/sync.py) in plain Romanian.
const STATUS_RO = {unmatched: 'nu se potrivește cu restul', silent: 'fără sunet', no_audio: 'fără pistă audio', error: 'fișier stricat'};
export const statusRo = s => STATUS_RO[s] || s;
