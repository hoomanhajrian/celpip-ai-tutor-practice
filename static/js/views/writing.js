import { api, currentProfile, pollJob } from '../api.js';
import { confirmDialog, h, overlay, paragraphs, toast } from '../dom.js';
import { Stopwatch } from '../timer.js';
import { nextPart, partOfRun } from '../testrun.js';
import { timedControls } from '../timercontrols.js';
import { spellChecked } from '../spellcheck.js';
import { notesPanel } from '../notes.js';

const countWords = (text) => (text.match(/\S+/g) || []).filter((t) => /[A-Za-z0-9]/.test(t)).length;

export function writingPromptCard(task, spec) {
  const p = task.payload;
  return h('div', { class: 'card stack' },
    h('div', { class: 'row spread' }, h('span', { class: 'badge brand' }, spec.name), p.formality ? h('span', { class: 'badge' }, p.formality) : null),
    h('h2', {}, task.title),
    p.scenario ? paragraphs(p.scenario) : null,
    paragraphs(p.instructions),
    task.kind === 'w1' && p.requirements?.length ? h('ul', { class: 'bullets' }, p.requirements.map((r) => h('li', {}, r))) : null,
    p.option_a ? h('div', { class: 'stack' },
      h('div', { class: 'card tight' }, h('strong', {}, 'Option A: '), p.option_a),
      h('div', { class: 'card tight' }, h('strong', {}, 'Option B: '), p.option_b)) : null);
}

export async function writingExam(root, ctx, task, spec) {
  const draftKey = `draft_${currentProfile()?.id}_task_${task.id}`; // task numbers are per profile
  const work = h('div', { class: 'pausable' }); // the prompt and editor, locked while the timer is paused
  const wcEl = h('span', { class: 'wordcount' }, '0 words');
  // The real test's spell checker only (static/js/spellcheck.js): the browser's own checker, phone
  // keyboards' corrections and capitals, writing suggestions and grammar extensions are all turned off.
  const textarea = h('textarea', {
    class: 'essay', spellcheck: 'false', autocomplete: 'off', autocorrect: 'off', autocapitalize: 'off',
    writingsuggestions: 'false', 'data-gramm': 'false', 'data-gramm_editor': 'false', 'data-enable-grammarly': 'false',
    'data-lt-active': 'false', 'aria-label': 'Your answer',
    placeholder: task.kind === 'w1' ? 'Dear …,' : 'I prefer Option …',
  });
  // A draft saved before profiles existed belongs to the profile that kept this computer's data: move it over.
  const oldKey = `draft_task_${task.id}`;
  if (currentProfile()?.computer_login && localStorage.getItem(oldKey) && !localStorage.getItem(draftKey)) {
    localStorage.setItem(draftKey, localStorage.getItem(oldKey));
    localStorage.removeItem(oldKey);
  }
  textarea.value = localStorage.getItem(draftKey) || '';
  const notes = notesPanel(task, {
    rows: 7,
    placeholder: task.kind === 'w1'
      ? 'Plan before you write: who the email is to, what you will say for each bullet point, and how you will open and close.'
      : 'Plan before you write: the option you choose, two or three reasons, and an example for each.',
  });
  const submitBtn = h('button', { class: 'primary', onclick: () => submit(false) }, 'Submit for grading');
  let untimed = null;
  let submitted = false;

  function updateCount() {
    const n = countWords(textarea.value);
    wcEl.textContent = `${n} word${n === 1 ? '' : 's'} (${spec.min_words}–${spec.max_words})`;
    wcEl.className = `wordcount ${n < spec.min_words ? 'under' : n > spec.max_words ? 'over' : 'ok'}`;
  }
  textarea.addEventListener('input', () => { updateCount(); localStorage.setItem(draftKey, textarea.value); });
  updateCount();

  const clock = timedControls(spec.minutes * 60, {
    lowAt: 120,
    cover: work,
    onReset: () => { untimed = null; }, // a reset goes back to timed writing
    onDone: async () => {
      if (submitted) return;
      const choice = await confirmDialog("Time's up", 'On the real test your answer is submitted automatically now.', [
        { label: 'Submit now', value: 'submit', class: 'primary' },
        { label: 'Keep writing (untimed)', value: 'continue' },
      ]);
      if (choice === 'submit') submit(true);
      else { untimed = new Stopwatch(); clock.setText('untimed'); }
    },
  });
  const { countdown } = clock;
  ctx.onCleanup(() => countdown.stop());
  window.onbeforeunload = () => (submitted ? undefined : true);

  async function submit(fromTimeout) {
    const text = textarea.value.trim();
    if (!text) { toast('Write your answer first.', 'error'); return; }
    if (!fromTimeout && countWords(text) < spec.min_words) {
      const go = await confirmDialog('Submit now?', `You have ${countWords(text)} words; the task asks for ${spec.min_words}–${spec.max_words}. Short answers lose Task Fulfillment marks.`, [
        { label: 'Keep writing', value: false }, { label: 'Submit anyway', value: true, class: 'primary' }]);
      if (!go) return;
    }
    submitted = true;
    countdown.stop();
    submitBtn.disabled = true;
    const secondsUsed = countdown.totalActive() + (untimed ? untimed.elapsed() : 0);
    const ov = overlay('Grading your writing', 'Sending to Claude…');
    try {
      const { attempt_id: attemptId, job_id: jobId } = await api.post('/api/writing/submit', { task_id: task.id, text, seconds_used: secondsUsed });
      const run = await partOfRun(task.id);
      if (run) { // full test: Claude grades in the background while the next part opens
        localStorage.removeItem(draftKey);
        notes.discard();
        ov.close();
        window.onbeforeunload = null;
        await nextPart(run, ctx);
        return;
      }
      const done = await pollJob(jobId, (j) => ov.update(j.message, j.progress), () => ctx.active);
      if (!done) return; // user left the page; the grade still lands in History
      localStorage.removeItem(draftKey);
      notes.discard();
      ov.close();
      window.onbeforeunload = null;
      location.hash = `#/attempt/${attemptId}`;
    } catch (e) {
      ov.close();
      submitted = false;
      submitBtn.disabled = false;
      toast(`${e.message} Your text is kept as a draft here (and the attempt can be re-graded from History).`, 'error');
    }
  }

  root.append(
    h('div', { class: 'stack' },
      h('div', { class: 'row spread' },
        h('div', {}, h('a', { href: '#/writing' }, '← Writing'), h('h1', {}, spec.name)),
        h('div', { class: 'row' }, clock.el, submitBtn)),
      work));
  work.append(
    h('div', { class: 'split' },
      h('div', { class: 'stack sticky' }, writingPromptCard(task, spec), notes.el),
      h('div', { class: 'card stack' },
        spellChecked(textarea),
        h('div', { class: 'row spread' }, wcEl, h('small', { class: 'muted' },
          'Spell check as on the real test: click a word underlined in red for suggestions. Nothing is corrected for you, '
          + "and grammar, punctuation and capitals aren't checked. Your draft autosaves.")))));
  textarea.focus();
}
