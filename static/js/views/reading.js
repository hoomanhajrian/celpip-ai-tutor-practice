import { api } from '../api.js';
import { confirmDialog, h, levelClass, toast } from '../dom.js';
import { nextPart, partOfRun } from '../testrun.js';
import { timedControls } from '../timercontrols.js';
import { notesPanel } from '../notes.js';
import { scoredNote } from '../grader.js';

// Render passage text, turning [[qN]] markers into dropdowns bound to answers[qN].
export function renderPassage(passage, questionsById, answers, { review = null, onChange = null } = {}) {
  const blocks = String(passage.text || '').split(/\n\s*\n/).filter((b) => b.trim());
  const paras = blocks.map((block) => {
    const p = h('p', {});
    for (const part of block.split(/(\[\[q\d+\]\])/g)) {
      const m = part.match(/^\[\[(q\d+)\]\]$/);
      if (!m) { if (part) p.append(part); continue; }
      const q = questionsById[m[1]];
      if (!q) { p.append('_____'); continue; }
      const sel = h('select', { class: 'blank', 'aria-label': q.prompt || q.id, disabled: review ? true : null },
        h('option', { value: '' }, `(${q.id.replace('q', '')}) choose…`),
        q.options.map((o, i) => h('option', { value: String(i) }, o)));
      if (answers[q.id] != null) sel.value = String(answers[q.id]);
      if (review) {
        const r = review[q.id];
        sel.classList.add(r?.correct ? 'correct' : 'wrong');
        sel.title = r?.correct ? 'Correct' : `Correct answer: ${q.options[q.answer_index]}`;
      } else {
        sel.addEventListener('change', () => { answers[q.id] = sel.value === '' ? null : Number(sel.value); onChange?.(); });
      }
      p.append(sel);
      if (review && !review[q.id]?.correct) p.append(h('span', { class: 'fix' }, ` [${q.options[q.answer_index]}]`));
    }
    return p;
  });
  const d = passage.diagram;
  const table = d ? h('div', {},
    h('strong', {}, d.title),
    h('table', { class: 'diagram' },
      h('thead', {}, h('tr', {}, d.columns.map((c) => h('th', {}, c)))),
      h('tbody', {}, d.rows.map((r) => h('tr', {}, r.map((c) => h('td', {}, c)))))),
    d.notes?.length ? h('ul', {}, d.notes.map((n) => h('li', {}, h('small', {}, n)))) : null) : null;
  return h('div', { class: 'card passage' }, h('h3', {}, passage.label), table, paras);
}

export function questionCard(q, answers, { review = null, onChange = null, number = null } = {}) {
  const name = `ans_${q.id}`;
  const r = review?.[q.id];
  const card = h('div', { class: `question${answers[q.id] != null ? ' answered' : ''}` },
    h('div', { class: 'q-prompt' }, `${number ?? q.id.replace('q', '')}. ${q.prompt}`),
    q.options.map((o, i) => {
      const cls = review ? (i === q.answer_index ? 'correct' : (answers[q.id] === i ? 'wrong' : '')) : '';
      const input = h('input', { type: 'radio', name, value: String(i), checked: answers[q.id] === i, disabled: review ? true : null });
      if (!review) input.addEventListener('change', () => { answers[q.id] = i; card.classList.add('answered'); onChange?.(); });
      return h('label', { class: `opt ${cls}` }, input, h('span', {}, o));
    }));
  if (review) {
    card.append(h('details', { open: !r?.correct ? true : null },
      h('summary', {}, r?.correct ? 'Correct ✓ — why' : 'Incorrect ✗ — explanation'),
      h('p', {}, q.explanation),
      q.evidence_quote ? h('blockquote', {}, `“${q.evidence_quote}”`) : null));
  }
  return card;
}

function layout(task, answers, opts) {
  const p = task.payload;
  const byId = Object.fromEntries(p.questions.map((q) => [q.id, q]));
  const passages = p.passages.map((ps) => renderPassage(ps, byId, answers, opts));
  const standalone = p.questions.filter((q) => !q.blank);
  const qCards = standalone.map((q) => questionCard(q, answers, opts));
  return { passages, qCards, byId };
}

export async function readingExam(root, ctx, task, spec) {
  const p = task.payload;
  const answers = {};
  const work = h('div', { class: 'pausable' }); // passages and questions, locked while the timer is paused
  const progressEl = h('small', { class: 'muted' });
  const updateProgress = () => {
    const n = Object.values(answers).filter((v) => v != null).length;
    progressEl.textContent = `${n} / ${p.questions.length} answered`;
  };
  const { passages, qCards } = layout(task, answers, { onChange: updateProgress });
  updateProgress();
  let submitted = false;
  const notes = notesPanel(task, { rows: 6, placeholder: 'Note key words, names, numbers or paragraph letters as you read.' });

  const clock = timedControls(spec.minutes * 60, {
    lowAt: 60,
    cover: work,
    onDone: () => { toast("Time's up — submitting your answers.", ''); submit(true); },
  });
  const { countdown } = clock;
  ctx.onCleanup(() => countdown.stop());
  window.onbeforeunload = () => (submitted ? undefined : true);

  async function submit(force) {
    if (submitted) return;
    const unanswered = p.questions.length - Object.values(answers).filter((v) => v != null).length;
    if (!force && unanswered) {
      const go = await confirmDialog('Submit answers?', `${unanswered} question(s) unanswered. There is no penalty for guessing.`, [
        { label: 'Go back', value: false }, { label: 'Submit', value: true, class: 'primary' }]);
      if (!go) return;
    }
    submitted = true;
    countdown.stop();
    try {
      const res = await api.post('/api/objective/submit', { task_id: task.id, answers, seconds_used: countdown.totalActive() });
      window.onbeforeunload = null;
      notes.discard();
      const run = await partOfRun(task.id);
      if (run) { await nextPart(run, ctx); return; } // full test: results wait until the end
      location.hash = `#/attempt/${res.attempt_id}`;
    } catch (e) {
      submitted = false;
      toast(e.message, 'error');
    }
  }

  root.append(h('div', { class: 'stack' },
    h('div', { class: 'row spread' },
      h('div', {}, h('a', { href: '#/reading' }, '← Reading'), h('h1', {}, spec.name), h('p', { class: 'muted' }, p.instructions)),
      h('div', { class: 'row' }, progressEl, clock.el, h('button', { class: 'primary', onclick: () => submit(false) }, 'Submit'))),
    work));
  work.append(h('div', { class: 'split' },
    h('div', { class: 'stack' }, passages, notes.el),
    h('div', { class: 'stack sticky' }, qCards.length ? qCards : h('div', { class: 'card muted' }, 'Answer the blanks in the passages.'))));
}

export function objectiveSummary(attempt, spec, sectionLabel) {
  const r = attempt.result;
  const mins = r.seconds_used ? ` · ${Math.round(r.seconds_used / 60)} min` : '';
  return h('div', { class: 'card stack' },
    h('div', { class: 'row spread' },
      h('div', {}, h('span', { class: 'badge brand' }, `${sectionLabel} · ${spec?.name || attempt.kind}`), h('h1', {}, attempt.task?.title || 'Result')),
      h('div', { style: { textAlign: 'right' } },
        h('div', { class: 'level' }, `${r.correct}/${r.total}`),
        h('span', { class: `badge ${levelClass(r.level)}` }, `≈ Level ${r.level_label} · ${r.clb}`))),
    h('small', { class: 'muted' },
      `Scaled to the full 38-question test: ${r.raw38}/38${mins}. Level conversion is an approximation, not an official score.`),
    attempt.task?.payload?.quality?.dropped_questions?.length
      ? h('small', { class: 'muted' }, `${attempt.task.payload.quality.dropped_questions.length} generated question(s) were removed by the answer-key checks.`) : null,
    scoredNote(attempt));
}

export async function readingResult(root, ctx, attempt, spec) {
  const task = attempt.task;
  if (!task) throw new Error('The task for this attempt was deleted.');
  const answers = attempt.response || {};
  const review = Object.fromEntries(attempt.result.per_question.map((x) => [x.id, x]));
  const { passages, qCards, byId } = layout(task, answers, { review });
  const blanks = task.payload.questions.filter((q) => q.blank);
  root.append(h('div', { class: 'stack' },
    h('a', { href: '#/reading' }, '← Reading'),
    objectiveSummary(attempt, spec, 'Reading'),
    h('div', { class: 'row' }, h('a', { class: 'btn primary', href: `#/task/${task.id}` }, 'Retake this part'), h('a', { class: 'btn', href: '#/reading' }, 'New reading task')),
    h('div', { class: 'split' },
      h('div', { class: 'stack' }, passages),
      h('div', { class: 'stack' }, qCards,
        blanks.length ? h('div', { class: 'card stack' }, h('h3', {}, 'Blanks explained'),
          blanks.map((q) => questionCard(byId[q.id], answers, { review }))) : null))));
}
