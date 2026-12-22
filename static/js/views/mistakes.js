import { api } from '../api.js';
import { h, toast } from '../dom.js';
import { categoryLabel } from './result.js';
import { impactBadge } from '../grader.js';

const CATEGORIES = ['', 'grammar', 'vocabulary', 'word_choice', 'spelling', 'punctuation', 'coherence', 'register', 'task', 'fluency', 'pronunciation'];

export async function mistakesView(root) {
  const state = { category: '', section: '', resolved: 0, impact: '' };
  const list = h('div', { class: 'stack' });

  const catSel = h('select', { onchange: (e) => { state.category = e.target.value; load(); } },
    CATEGORIES.map((c) => h('option', { value: c }, c ? categoryLabel(c) : 'All types')));
  const secSel = h('select', { onchange: (e) => { state.section = e.target.value; load(); } },
    h('option', { value: '' }, 'Writing & Speaking'), h('option', { value: 'writing' }, 'Writing'), h('option', { value: 'speaking' }, 'Speaking'));
  const impSel = h('select', { onchange: (e) => { state.impact = e.target.value; load(); } },
    h('option', { value: '' }, 'Any effect on the score'), h('option', { value: 'high' }, 'Big effect'),
    h('option', { value: 'medium' }, 'Some effect'), h('option', { value: 'low' }, 'Minor'));
  const resSel = h('select', { onchange: (e) => { state.resolved = Number(e.target.value); load(); } },
    h('option', { value: '0' }, 'Open'), h('option', { value: '1' }, 'Fixed'));

  async function load() {
    const q = new URLSearchParams({ resolved: state.resolved });
    if (state.category) q.set('category', state.category);
    if (state.section) q.set('section', state.section);
    if (state.impact) q.set('impact', state.impact);
    const rows = await api.get(`/api/mistakes?${q}`);
    list.replaceChildren(...(rows.length ? rows.map(mistakeCard) : [h('div', { class: 'empty' }, state.resolved ? 'Nothing fixed yet.' : 'No open mistakes. Nice!')]));
  }

  function mistakeCard(m) {
    const input = h('input', { type: 'text', placeholder: 'Rewrite the wrong part correctly, without looking…', style: { flex: '1', minWidth: '240px' } });
    const feedback = h('div');
    const reveal = h('div', { class: 'hidden' },
      h('p', {}, h('span', { class: 'fix' }, m.fix)), h('p', { class: 'muted' }, m.why));
    const card = h('div', { class: 'card stack' },
      h('div', { class: 'row spread' },
        h('div', { class: 'row' }, impactBadge(m), h('span', { class: 'badge' }, categoryLabel(m.category)), h('small', { class: 'muted' }, m.section)),
        h('div', { class: 'row' },
          h('button', { class: 'ghost small', onclick: () => reveal.classList.toggle('hidden') }, 'Show answer'),
          h('button', {
            class: 'small', onclick: async () => {
              await api.patch(`/api/mistakes/${m.id}`, { resolved: !m.resolved });
              card.remove();
            },
          }, m.resolved ? 'Reopen' : 'Mark fixed'))),
      h('p', { class: 'wrongtxt' }, m.quote),
      reveal,
      !m.resolved ? h('div', { class: 'row' }, input,
        h('button', {
          class: 'primary small', onclick: async (e) => {
            e.target.disabled = true;
            try {
              const r = await api.post(`/api/mistakes/${m.id}/drill`, { attempt: input.value });
              feedback.replaceChildren(h('div', { class: `card tight ${r.correct ? 'good' : 'warn'}` },
                h('strong', {}, r.correct ? 'Correct! Marked as fixed. ' : 'Not quite. '), r.feedback,
                r.better_version ? h('div', {}, h('small', {}, 'Natural version: '), h('span', { class: 'fix' }, r.better_version)) : null));
            } catch (err) { toast(err.message, 'error'); }
            e.target.disabled = false;
          },
        }, 'Check')) : null,
      feedback);
    return card;
  }

  root.append(h('div', { class: 'stack' },
    h('h1', {}, 'Mistake bank'),
    h('p', { class: 'muted' }, 'Every error from your graded Writing and Speaking, the ones with the biggest effect on your score first. Rewrite each one from memory; the AI checks it (a quick, low-cost call) and marks it fixed when you get it right.'),
    h('div', { class: 'row' }, impSel, catSel, secSel, resSel),
    list));
  await load();
}
