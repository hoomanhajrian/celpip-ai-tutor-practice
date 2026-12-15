import { api } from '../api.js';
import { h, levelClass, setChildren, toast } from '../dom.js';
import { pageHead } from '../icons.js';

const SHORT = (name) => name.replace(/^(Task|Part) (\d+): .*/, 'T$2');

function picker(kinds, current) {
  const group = (label, items) => h('div', { class: `row guide-picker sec-${label.toLowerCase()}` },
    h('small', { class: 'sec-label picker-label' }, label),
    items.map((k) => h('a', {
      class: `chip${k.kind === current ? ' active' : ''}`, href: `#/guide/${k.kind}`, title: k.name,
    }, k.section === 'reading' || k.section === 'listening' ? 'Scores & tips' : SHORT(k.name))));
  return h('div', { class: 'card stack tight' },
    group('Writing', kinds.filter((k) => k.section === 'writing')),
    group('Speaking', kinds.filter((k) => k.section === 'speaking')),
    h('div', { class: 'row', style: { gap: '1.5rem' } },
      group('Reading', kinds.filter((k) => k.kind === 'reading')),
      group('Listening', kinds.filter((k) => k.kind === 'listening'))));
}

function promptCard(g) {
  const p = g.prompt;
  return h('div', { class: 'card stack' },
    h('div', { class: 'row spread' }, h('h2', {}, g.name), h('small', { class: 'muted' }, g.timing)),
    h('strong', {}, p.title),
    h('div', { class: 'prompt-box' }, p.text),
    p.options ? h('div', { class: 'option-cards' }, p.options.map((o) =>
      h('div', { class: 'option-card' }, h('strong', {}, o.name), h('div', { class: 'muted' }, o.detail)))) : null,
    p.scene ? h('div', { class: 'card soft stack' }, h('small', { class: 'muted' }, 'The picture (described in words):'), h('span', {}, p.scene)) : null);
}

function sampleView(g, level) {
  const s = g.samples.find((x) => x.target === level);
  const next = g.samples.find((x) => x.target > level);
  const unit = g.section === 'writing' ? 'words' : 'words spoken';
  return h('div', { class: 'card stack' },
    h('div', { class: 'row spread' },
      h('h2', {}, `Level ${s.overall} sample`),
      h('div', { class: 'row' },
        h('span', { class: `badge ${levelClass(s.overall)}` }, s.clb),
        h('small', { class: 'muted' }, `${s.word_count} ${unit}`))),
    h('div', { class: 'row guide-dims' }, s.dimensions.map((d) =>
      h('span', { class: `badge ${levelClass(d.score)}` }, `${d.label}: ${d.score}`))),
    h('div', { class: 'response-text sample-text' }, s.text),
    h('div', { class: 'stack' },
      h('strong', {}, `Why this is level ${s.overall}`),
      h('ul', { class: 'bullets' }, s.why.map((w) => h('li', {}, w)))),
    h('div', { class: 'card soft stack' },
      h('div', {}, h('strong', {}, next ? `To reach level ${next.target}` : 'Going further')),
      h('div', {}, s.next),
      next ? h('div', {}, h('button', { class: 'small', onclick: () => { location.hash = `#/guide/${g.kind}/${next.target}`; } },
        `See the level ${next.target} sample →`)) : null));
}

function templateView(g) {
  const t = g.template;
  const pre = h('pre', { class: 'template-text' }, t.skeleton);
  return h('div', { class: 'stack' },
    h('div', { class: 'card stack' },
      h('h2', {}, 'Structure'),
      h('ol', { class: 'bullets' }, t.structure.map((x) => h('li', {}, x)))),
    h('div', { class: 'card stack' },
      h('div', { class: 'row spread' },
        h('h2', {}, 'Fill-in template (aimed at level 9+)'),
        h('button', {
          class: 'small',
          onclick: async () => {
            try { await navigator.clipboard.writeText(t.skeleton); toast('Template copied.', 'ok'); } catch { toast('Copy failed: select the text instead.', 'error'); }
          },
        }, 'Copy')),
      pre,
      h('small', { class: 'muted' }, 'Replace the [brackets] with your own content. Learn the shape, not the exact words. Graders notice memorized phrases that don\'t fit the task.')),
    h('div', { class: 'card stack' },
      h('h2', {}, 'The same move at each level'),
      h('p', { class: 'muted' }, 'How each part of the answer sounds at level 7, 9 and 11. Moving right means more precise words, more varied sentences and more natural connections.'),
      h('div', { class: 'table-scroll' }, h('table', { class: 'list ladder' },
        h('thead', {}, h('tr', {}, h('th', {}, ''), h('th', {}, 'Level 7'), h('th', {}, 'Level 9'), h('th', {}, 'Level 11'))),
        h('tbody', {}, t.ladder.map((r) => h('tr', {},
          h('th', {}, r.move), h('td', {}, r['7']), h('td', {}, r['9']), h('td', {}, r['11']))))))),
    h('div', { class: 'card stack' },
      h('h2', {}, 'Tips'),
      h('ul', { class: 'bullets' }, t.tips.map((x) => h('li', {}, x)))));
}

function objectiveView(g) {
  return h('div', { class: 'stack' },
    h('div', { class: 'card stack' },
      h('h2', {}, `${g.section === 'reading' ? 'Reading' : 'Listening'}: correct answers needed for each level`),
      h('table', { class: 'list' },
        h('thead', {}, h('tr', {}, h('th', {}, 'Level'), h('th', {}, 'At least … of 38 correct'), h('th', {}, 'About'))),
        h('tbody', {}, g.levels.map((r) => h('tr', {}, h('td', {}, r.level), h('td', { class: 'mono' }, r.min_correct_of_38), h('td', { class: 'mono' }, `${r.percent}%`))))),
      h('small', { class: 'muted' }, g.note)),
    h('div', { class: 'card stack' },
      h('h2', {}, 'Strategies'),
      h('ul', { class: 'bullets' }, g.general_tips.map((x) => h('li', {}, x)))),
    h('div', { class: 'grid two' }, g.parts.map((p) => h('div', { class: 'card stack' },
      h('strong', {}, p.name), h('small', { class: 'muted' }, `${p.questions} questions`),
      h('ul', { class: 'bullets' }, p.tips.map((x) => h('li', {}, x)))))));
}

export async function guideView(root, ctx, kind = 'w1', levelArg = null, tabArg = null) {
  const [{ kinds, note }, g] = await Promise.all([api.get('/api/guide'), api.get(`/api/guide/${kind}`)]);
  const page = h('div', { class: 'stack' },
    pageHead('Samples & templates',
      'Sample answers at levels 5, 7, 9 and 11 for every Writing and Speaking task, with what makes each level, plus templates showing how to build a level 9+ answer.', 'guide'),
    picker(kinds, kind));
  root.append(page);

  if (!g.samples) { page.append(objectiveView(g)); return; }

  let level = Number(levelArg) || 9;
  let tab = tabArg === 'template' ? 'template' : 'samples';
  const body = h('div', { class: 'stack' });
  const tabs = h('div', { class: 'row' });

  function render() {
    setChildren(tabs,
      h('button', { class: tab === 'samples' ? 'primary' : '', onclick: () => { tab = 'samples'; render(); } }, 'Samples by level'),
      h('button', { class: tab === 'template' ? 'primary' : '', onclick: () => { tab = 'template'; render(); } }, 'Template'),
      tab === 'samples' ? h('div', { class: 'row', style: { marginLeft: 'auto' } },
        h('small', { class: 'muted' }, 'Level:'),
        g.samples.map((s) => h('button', { class: `small${s.target === level ? ' primary' : ''}`, onclick: () => { level = s.target; render(); } }, String(s.target)))) : null);
    setChildren(body,tab === 'samples' ? sampleView(g, level) : templateView(g));
  }
  render();
  page.append(promptCard(g), tabs, body, h('small', { class: 'muted' }, g.note || note));
}
