import { api, specs } from '../api.js';
import { fmtDate, h, levelClass, toast } from '../dom.js';
import { gradedBy } from '../grader.js';

export async function historyView(root) {
  const [rows, s] = await Promise.all([api.get('/api/attempts?limit=300'), specs()]);
  const body = h('tbody');
  const label = (r) => s[r.section]?.[r.kind]?.name || r.kind;
  for (const r of rows) {
    const status = r.status === 'graded'
      ? h('span', { class: `badge ${levelClass(r.overall)}` }, r.overall != null ? `Level ${r.overall}` : '—')
      : h('span', { class: `badge ${r.status === 'failed' ? 'bad' : 'warn'}`, title: r.error || '' }, r.status);
    const tr = h('tr', {},
      h('td', {}, fmtDate(r.created_at)),
      h('td', {}, h('span', { class: 'badge' }, r.section)),
      h('td', {}, h('a', { href: `#/attempt/${r.id}` }, r.title || '(deleted task)'), h('br'), h('small', { class: 'muted' }, label(r))),
      h('td', {}, status),
      h('td', {}, h('small', { class: 'muted' }, r.model ? gradedBy(r) : r.section === 'reading' || r.section === 'listening' ? 'Answer key' : '')),
      h('td', {}, h('button', {
        class: 'ghost small', onclick: async () => {
          if (!window.confirm('Delete this attempt and its recording?')) return;
          try { await api.del(`/api/attempts/${r.id}`); tr.remove(); } catch (e) { toast(e.message, 'error'); }
        },
      }, 'Delete')));
    body.append(tr);
  }
  root.append(h('div', { class: 'stack' },
    h('h1', {}, 'History'),
    rows.length ? h('div', { class: 'card' }, h('table', { class: 'list' },
      h('thead', {}, h('tr', {}, h('th', {}, 'When'), h('th', {}, 'Section'), h('th', {}, 'Task'), h('th', {}, 'Result'), h('th', {}, 'Graded by'), h('th', {}, ''))), body))
      : h('div', { class: 'empty' }, 'No attempts yet.')));
}
