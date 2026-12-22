import { api, pollJob } from '../api.js';
import { bar, fmtDate, h, levelClass, overlay, toast } from '../dom.js';
import { gradedBy, graderNote, IMPACT, impactBadge, impactOf } from '../grader.js';
import { applyOutput } from '../audio.js';
import { speakingPicture } from './speaking.js';
import { writingPromptCard } from './writing.js';

const CATEGORY_LABELS = {
  grammar: 'Grammar', vocabulary: 'Vocabulary', word_choice: 'Word choice', spelling: 'Spelling', punctuation: 'Punctuation',
  coherence: 'Coherence', register: 'Register/tone', task: 'Task', pronunciation: 'Pronunciation', fluency: 'Fluency',
};
export const categoryLabel = (c) => CATEGORY_LABELS[c] || c;

// Wrap each mistake quote found in the text with a <mark>; overlapping matches are skipped.
function highlighted(text, mistakes) {
  const hits = [];
  const lower = text.toLowerCase();
  for (const m of mistakes) {
    const q = (m.quote || '').trim();
    if (q.length < 2) continue;
    let idx = text.indexOf(q);
    if (idx < 0) idx = lower.indexOf(q.toLowerCase());
    if (idx >= 0) hits.push({ start: idx, end: idx + q.length, m });
  }
  hits.sort((a, b) => a.start - b.start);
  const out = [];
  let pos = 0;
  for (const hit of hits) {
    if (hit.start < pos) continue;
    out.push(text.slice(pos, hit.start));
    out.push(h('mark', { class: `mistake impact-${hit.m.impact || 'none'}`, title: `${impactOf(hit.m).label} · ${categoryLabel(hit.m.category)}: ${hit.m.fix} — ${hit.m.why}` }, text.slice(hit.start, hit.end)));
    pos = hit.end;
  }
  out.push(text.slice(pos));
  return h('div', { class: 'response-text' }, out);
}

function dimensionCard(d, passes) {
  return h('div', { class: 'card dim stack' },
    h('div', { class: 'row spread' }, h('strong', {}, d.label), h('span', { class: 'score' }, d.score)),
    bar(d.score, 12, levelClass(d.score)),
    d.model_score !== d.score ? h('small', { class: 'muted' }, `The grader gave ${d.model_score}; capped by an app rule (see below).`) : null,
    passes > 1 ? h('small', { class: 'muted' }, `Passes: ${d.passes.join(', ')}${d.spread > 1 ? ' — graders disagreed' : ''}`) : null,
    h('p', {}, d.reasoning),
    d.evidence?.length ? h('div', {}, d.evidence.map((e) => h('blockquote', {}, `“${e}”`))) : null,
    h('div', { class: 'card soft tight' }, h('strong', {}, 'Next level: '), d.next_level_tip));
}

function metricsCard(f) {
  const metric = (label, value, note) => h('div', { class: 'metric' }, h('small', { class: 'muted' }, label), h('b', {}, value), note ? h('small', { class: 'muted' }, note) : null);
  return h('div', { class: 'card stack' },
    h('h3', {}, 'Delivery metrics'),
    h('div', { class: 'grid four' },
      metric('Speaking rate', `${f.wpm} wpm`, '110–160 is comfortable'),
      metric('Time used', `${f.time_used_seconds}s / ${f.time_allowed_seconds}s`, `${f.time_used_pct}%`),
      metric('Fillers', `${f.filler_count}`, `${f.fillers_per_min}/min (aim < 4)`),
      metric('Pauses ≥ 1.5s', `${f.long_pauses}`, `longest ${f.longest_pause}s`),
      metric('Start delay', `${f.start_delay_seconds}s`, 'silence before first word'),
      metric('Recognizer confidence', `${Math.round((f.mean_confidence || 0) * 100)}%`, 'rough clarity signal')),
    f.low_confidence_words?.length ? h('p', {}, h('strong', {}, 'Possibly unclear words: '),
      f.low_confidence_words.map((w) => `${w.word} (${Math.round(w.confidence * 100)}%)`).join(', '),
      h('br'), h('small', { class: 'muted' }, 'Words the local recognizer was unsure about. Often a pronunciation hint, sometimes just recognizer error.')) : null,
    h('small', { class: 'muted' }, 'Timing comes from local Whisper word timestamps and is approximate (±0.2 s).'));
}

async function waitForGrade(root, ctx, attempt) {
  const box = h('div', { class: 'card stack' }, h('div', { class: 'spinner' }), h('p', { style: { textAlign: 'center' } }, 'Grading in progress…'));
  root.append(box);
  const timer = setInterval(async () => {
    const a = await api.get(`/api/attempts/${attempt.id}`);
    if (a.status !== 'pending') { clearInterval(timer); if (ctx.active) window.dispatchEvent(new HashChangeEvent('hashchange')); }
  }, 2500);
  ctx.onCleanup(() => clearInterval(timer));
}

async function regrade(attemptId) {
  const ov = overlay('Re-grading', 'Starting…');
  try {
    const { job_id: jobId } = await api.post(`/api/attempts/${attemptId}/regrade`);
    await pollJob(jobId, (j) => ov.update(j.message, j.progress));
    ov.close();
    window.dispatchEvent(new HashChangeEvent('hashchange'));
  } catch (e) {
    ov.close();
    toast(e.message, 'error');
  }
}

export async function gradedResult(root, ctx, attempt, spec) {
  const back = h('a', { href: `#/${attempt.section}` }, `← ${attempt.section === 'writing' ? 'Writing' : 'Speaking'}`);
  root.append(back);
  if (attempt.status === 'pending') return waitForGrade(root, ctx, attempt);
  if (attempt.status === 'failed' || !attempt.result) {
    root.append(h('div', { class: 'card bad stack' }, h('h2', {}, 'Grading failed'), h('p', {}, attempt.error || 'Unknown error.'),
      h('button', { class: 'primary', onclick: () => regrade(attempt.id) }, 'Try grading again')));
    return;
  }
  const r = attempt.result;
  const task = attempt.task;
  const f = attempt.facts || {};
  const isSpeaking = attempt.section === 'speaking';

  const header = h('div', { class: 'card stack' },
    h('div', { class: 'row spread' },
      h('div', {},
        h('span', { class: 'badge brand' }, spec?.name || attempt.kind),
        h('h1', {}, task?.title || 'Result'),
        h('small', { class: 'muted' }, `${fmtDate(attempt.created_at)} · graded by ${gradedBy(r)}${r.passes > 1 ? ` · median of ${r.passes} passes` : ''}`)),
      h('div', { style: { textAlign: 'right' } },
        h('div', { class: 'level' }, r.overall, h('small', {}, ' / 12')),
        h('span', { class: `badge ${levelClass(r.overall)}` }, r.clb),
        h('div', {}, h('small', { class: 'muted' }, `mean ${r.overall_mean}`)))),
    r.low_confidence ? h('div', { class: 'card warn tight' }, 'Low confidence: the grading passes disagreed by more than one level on at least one dimension. Treat this score as a range.') : null,
    !isSpeaking ? h('small', { class: 'muted' }, `${f.word_count} words · ${f.paragraphs} paragraphs · ${f.minutes_used} of ${f.time_limit_minutes} min`) : null,
    h('div', { class: 'row' },
      task ? h('a', { class: 'btn primary', href: `#/task/${task.id}` }, 'Try this task again') : null,
      h('button', { onclick: () => regrade(attempt.id) }, 'Re-grade'),
      h('a', { class: 'btn', href: `#/${attempt.section}` }, 'New task'),
      h('a', { class: 'btn ghost', href: `#/guide/${attempt.kind}` }, 'Compare with level samples')));

  const requirements = h('div', { class: 'card stack' }, h('h3', {}, 'Task requirements'),
    h('table', { class: 'list req' }, h('tbody', {}, r.requirements.map((q) => h('tr', {},
      h('td', {}, h('span', { class: `badge ${q.addressed === 'fully' ? 'good' : q.addressed === 'partially' ? 'warn' : 'bad'}` }, q.addressed)),
      h('td', {}, h('strong', {}, q.requirement), h('br'), h('small', { class: 'muted' }, q.note)))))),
    r.caps_applied?.length ? h('div', { class: 'card warn tight' }, h('strong', {}, 'App rules applied: '), r.caps_applied.join('; '),
      h('br'), h('small', {}, 'You can turn these off in Settings.')) : null);

  const responseCard = h('div', { class: 'card stack' },
    h('h3', {}, isSpeaking ? 'Your answer (transcript)' : 'Your answer'),
    isSpeaking && attempt.audio_path ? applyOutput(h('audio', { controls: true, src: `/media/${attempt.audio_path.split('/').map(encodeURIComponent).join('/')}` })) : null,
    highlighted(isSpeaking ? (attempt.transcript || '(no speech detected)') : attempt.response, r.mistakes),
    h('small', { class: 'muted' }, 'Hover over highlighted text to see the correction.'));

  const mistakes = h('div', { class: 'card stack' }, h('h3', {}, `Mistakes (${r.mistakes.length})`),
    r.mistakes.length ? [mistakeSummary(r.mistakes), mistakeTable(r.mistakes)] : h('p', { class: 'muted' }, 'No language errors found.'),
    h('a', { href: '#/mistakes' }, 'Practise these in the Mistake bank →'));

  const model = h('div', { class: 'card stack' }, h('h3', {}, 'Model answer (level 11–12, your ideas)'),
    h('div', { class: 'response-text' }, r.model_answer),
    r.strengths?.length ? h('div', {}, h('strong', {}, 'What you did well'), h('ul', {}, r.strengths.map((s) => h('li', {}, s)))) : null);

  const prompt = task ? (isSpeaking
    ? h('details', { class: 'card' }, h('summary', {}, 'Show the task'), h('div', { class: 'stack' }, h('p', { class: 'prompt-box' }, task.payload.instructions), speakingPicture(task)))
    : h('details', { class: 'card' }, h('summary', {}, 'Show the task'), writingPromptCard(task, spec))) : null;

  root.append(h('div', { class: 'stack' },
    header,
    h('div', { class: 'dims' }, r.dimensions.map((d) => dimensionCard(d, r.passes))),
    isSpeaking ? metricsCard(f) : null,
    isSpeaking ? h('small', { class: 'muted' }, `Listenability basis: ${r.listenability_basis}.`) : null,
    requirements, responseCard, mistakes, model, prompt,
    graderNote(r, attempt)));
}

// "2 with a big effect, 4 with some effect, 3 minor": where to start.
function mistakeSummary(list) {
  const n = (k) => list.filter((m) => (m.impact || null) === k).length;
  const parts = [[n('high'), 'with a big effect on your score'], [n('medium'), 'with some effect'], [n('low'), 'minor']]
    .filter(([c]) => c).map(([c, t]) => `${c} ${t}`);
  if (!parts.length) return null;
  return h('p', { class: 'muted' }, `${parts.join(', ')}. ${n('high') ? 'Fix the big ones first: they raise your level the most.' : ''}`);
}

// Grouped by impact (biggest first), as the grader rated them.
function mistakeTable(list) {
  const groups = ['high', 'medium', 'low', null].map((k) => [k, list.filter((m) => (m.impact || null) === k)]).filter(([, ms]) => ms.length);
  return h('table', { class: 'list mistakes-table' },
    h('thead', {}, h('tr', {}, h('th', {}, 'Effect'), h('th', {}, 'Type'), h('th', {}, 'You wrote'), h('th', {}, 'Better'), h('th', {}, 'Why'))),
    groups.map(([k, ms]) => h('tbody', {},
      h('tr', { class: 'group-row' }, h('th', { colspan: '5' }, `${IMPACT[k].group} (${ms.length})`)),
      ms.map((m) => h('tr', {},
        h('td', {}, impactBadge(m)),
        h('td', {}, h('span', { class: 'badge' }, categoryLabel(m.category))),
        h('td', { class: 'wrongtxt' }, m.quote), h('td', { class: 'fix' }, m.fix), h('td', {}, m.why))))));
}
