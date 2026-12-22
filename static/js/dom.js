// Safe DOM building: strings always become text nodes, never HTML.

export function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k === 'class') el.className = v;
    else if (k === 'style' && typeof v === 'object') Object.assign(el.style, v);
    else if (k === 'dataset') Object.assign(el.dataset, v);
    else if (k.startsWith('on') && typeof v === 'function') el.addEventListener(k.slice(2).toLowerCase(), v);
    else if (k === 'value') el.value = v;
    else if (k === 'checked') el.checked = !!v;
    else if (v === true) el.setAttribute(k, '');
    else el.setAttribute(k, String(v));
  }
  append(el, children);
  return el;
}

export function append(el, children) {
  for (const c of [children].flat(Infinity)) {
    if (c == null || c === false) continue;
    el.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return el;
}

// Like el.replaceChildren(), but skips null/false (the native one renders them as text).
export function setChildren(el, ...children) {
  el.replaceChildren();
  return append(el, children);
}

export function svg(tag, attrs = {}, ...children) {
  const el = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [k, v] of Object.entries(attrs)) if (v != null) el.setAttribute(k, String(v));
  for (const c of children.flat()) if (c != null) el.append(c instanceof Node ? c : document.createTextNode(String(c)));
  return el;
}

export function toast(message, type = '') {
  const box = document.getElementById('toasts');
  const t = h('div', { class: `toast ${type}`, role: 'status' }, message);
  box.append(t);
  setTimeout(() => t.remove(), type === 'error' ? 8000 : 4000);
}

export function fmtTime(seconds) {
  const s = Math.max(0, Math.ceil(seconds));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
}

export function fmtDate(iso) {
  if (!iso) return '';
  const d = new Date(iso);
  return d.toLocaleDateString(undefined, { month: 'short', day: 'numeric' }) + ' ' +
    d.toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' });
}

export function levelClass(level, target = 9) {
  if (level == null) return '';
  if (level >= target) return 'good';
  if (level >= target - 2) return 'warn';
  return 'bad';
}

export function bar(value, max = 12, cls = '') {
  const pct = Math.max(0, Math.min(100, (value / max) * 100));
  return h('div', { class: `bar ${cls}` }, h('i', { style: { width: `${pct}%` } }));
}

// Paragraphs from plain text, keeping single line breaks.
export function paragraphs(text) {
  return String(text || '').split(/\n\s*\n/).filter((p) => p.trim()).map((p) => h('p', { class: 'prompt-box' }, p.trim()));
}

export function overlay(title, message = '', detail = null) {
  const msg = h('p', { class: 'muted' }, message);
  const bar_ = h('div', { class: 'bar' }, h('i', { style: { width: '3%' } }));
  const el = h('div', { class: 'overlay' }, h('div', { class: 'card stack' }, h('div', { class: 'spinner' }), h('h2', {}, title),
    detail ? h('strong', { class: 'overlay-detail' }, detail) : null, msg, bar_));
  document.body.append(el);
  return {
    update(text, fraction) {
      if (text) msg.textContent = text;
      if (fraction != null) bar_.firstChild.style.width = `${Math.max(3, Math.round(fraction * 100))}%`;
    },
    close() { el.remove(); },
  };
}

export function confirmDialog(title, message, buttons) {
  return new Promise((resolve) => {
    const el = h('div', { class: 'overlay' },
      h('div', { class: 'card stack' },
        h('h2', {}, title), h('p', {}, message),
        h('div', { class: 'row', style: { justifyContent: 'center' } },
          buttons.map((b) => h('button', { class: b.class || '', onclick: () => { el.remove(); resolve(b.value); } }, b.label)))));
    document.body.append(el);
  });
}
