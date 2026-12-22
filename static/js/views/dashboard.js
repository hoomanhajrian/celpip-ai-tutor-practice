import { api } from '../api.js';
import { levelChart } from '../chart.js';
import { bar, h, levelClass } from '../dom.js';
import { iconChip, pageHead } from '../icons.js';
import { daysLeftText, fmtDay } from './plan.js';
import { categoryLabel } from './result.js';
import { healthWarnings } from './section.js';

const ORDER = [['listening', 'Listening'], ['reading', 'Reading'], ['writing', 'Writing'], ['speaking', 'Speaking']];

export async function dashboardView(root) {
  const [prog, warnings, planData] = await Promise.all([api.get('/api/progress'), healthWarnings('dashboard'), api.get('/api/plan')]);
  const target = prog.target;

  const cards = ORDER.map(([key, label]) => {
    const s = prog.sections[key];
    const weakest = [...s.dimensions].sort((a, b) => a.average - b.average)[0];
    return h('div', { class: `card stack sec-${key}` },
      h('div', { class: 'row spread' }, h('div', { class: 'card-head' }, iconChip(key), h('h2', {}, label)), h('a', { class: 'btn small', href: `#/${key}` }, 'Practise')),
      s.attempts ? h('div', { class: 'row spread' },
        h('div', { class: 'level' }, s.recent_average ?? '—', h('small', {}, ' avg (last 5)')),
        h('span', { class: `badge ${levelClass(s.recent_average, target)}` }, s.clb)) :
        h('p', { class: 'muted' }, 'No attempts yet.'),
      s.attempts ? levelChart(s.series, { target }) : null,
      s.dimensions.length ? h('div', { class: 'stack' }, s.dimensions.map((d) => h('div', {},
        h('div', { class: 'row spread' }, h('small', {}, d.label), h('small', { class: 'mono' }, d.average)),
        bar(d.average, 12, levelClass(d.average, target))))) : null,
      weakest && weakest.average < target ? h('small', { class: 'muted' }, `Focus: ${weakest.label} (${weakest.average}).`) : null,
      h('small', { class: 'muted' }, `${s.attempts} graded attempt${s.attempts === 1 ? '' : 's'}`));
  });

  const cats = prog.mistake_categories;
  const maxCat = Math.max(1, ...cats.map((c) => c.n));
  root.append(h('div', { class: 'stack' },
    pageHead('Your progress', h('span', {}, `Target: level ${target} in every skill (CLB ${target}). `, h('a', { href: '#/settings', onclick: () => sessionStorage.setItem('celpip-scroll', 'target-level') }, 'Change'))),
    ...warnings,
    planCard(planData),
    h('div', { class: 'grid sections' }, cards),
    h('div', { class: 'card stack' },
      h('div', { class: 'row spread' }, h('h2', {}, 'Open mistakes by type'), h('a', { href: '#/mistakes' }, 'Mistake bank →')),
      cats.length ? cats.map((c) => h('div', {},
        h('div', { class: 'row spread' }, h('small', {}, categoryLabel(c.category)), h('small', { class: 'mono' }, c.n)),
        bar(c.n, maxCat, 'bad'))) : h('p', { class: 'muted' }, 'Graded Writing and Speaking mistakes will show up here.'))));
}

function planCard(plan) {
  if (!plan.configured) {
    return h('div', { class: 'card hero row spread' },
      h('div', { class: 'card-head' }, iconChip('plan'),
        h('div', {}, h('h2', {}, 'Set up your study plan'),
          h('small', { class: 'muted' }, 'Tell the app your test date, and it schedules full practice tests until then.'))),
      h('a', { class: 'btn primary small', href: '#/plan' }, 'Set up'));
  }
  const next = plan.tests.find((t) => t.n === plan.next_test);
  if (!next || plan.days_left < 0) {
    return h('div', { class: 'card hero row spread' },
      h('strong', {}, plan.days_left < 0 ? 'Your test date has passed. Plan for the next one?' : 'All practice tests taken 🎉'),
      h('a', { class: 'btn small', href: '#/plan' }, 'Open plan'));
  }
  return h('div', { class: 'card hero stack' },
    h('div', { class: 'row spread' },
      h('div', { class: 'card-head' }, iconChip('plan'), h('h2', {}, `Next: Test ${next.n} of ${plan.total_tests}`)),
      h('a', { class: 'btn primary small', href: `#/plan/test/${next.n}` }, next.status === 'in_progress' ? 'Continue' : 'Start')),
    h('div', { class: 'row', style: { gap: '.4rem' } }, ORDER.map(([s, name]) => {
      const r = next.sections[s];
      return h('span', { class: `badge brand sec-${s}` }, `${name} ${r.submitted}/${r.parts}`);
    })),
    h('small', { class: 'muted' }, `Planned for ${fmtDay(next.date)} · ${daysLeftText(plan.days_left)}`),
    h('small', { class: 'muted' }, plan.bank.total
      ? `Practice bank: ${plan.bank.ready} of ${plan.bank.total} parts ready for the next tests${plan.bank.autofill ? '' : ' (background preparation is off)'}`
      : 'Practice bank: nothing left to prepare'));
}
