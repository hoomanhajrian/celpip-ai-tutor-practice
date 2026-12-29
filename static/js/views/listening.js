import { api, specs } from '../api.js';
import { h, toast } from '../dom.js';
import { nextPart, partOfRun } from '../testrun.js';
import { timedControls } from '../timercontrols.js';
import { objectiveSummary, questionCard } from './reading.js';
import { applyOutput, audioSettings } from '../audio.js';
import { notesPanel } from '../notes.js';

function audioUrl(rel) {
  return `/media/audio/${rel.split('/').map(encodeURIComponent).join('/')}`;
}

// Fallback when Kokoro isn't installed: the browser's own speech synthesis (quality varies by OS).
function speakWithBrowser(lines, speakers, onProgress) {
  return new Promise((resolve, reject) => {
    if (!('speechSynthesis' in window)) { reject(new Error('No audio available and this browser has no speech synthesis.')); return; }
    const voices = speechSynthesis.getVoices().filter((v) => v.lang.startsWith('en'));
    const ids = speakers.map((s) => s.id);
    let i = 0;
    const next = () => {
      if (i >= lines.length) { resolve(); return; }
      const ln = lines[i];
      const u = new SpeechSynthesisUtterance(ln.text);
      if (voices.length) u.voice = voices[Math.max(0, ids.indexOf(ln.speaker)) % voices.length];
      u.rate = 0.98;
      u.volume = Math.max(0, Math.min(1, Number(audioSettings().volume)));
      u.onend = () => { i += 1; onProgress(i / lines.length); setTimeout(next, 350); };
      u.onerror = () => { i += 1; next(); };
      speechSynthesis.speak(u);
    };
    next();
  });
}

export async function listeningExam(root, ctx, task, spec) {
  const p = task.payload;
  const s = await specs();
  const perQ = s.listening_seconds_per_question;
  const answers = {};
  const stage = h('div', { class: 'stack' });
  // Notes stay beside every recording and question set. While a question timer is paused they are
  // locked with the questions (the "quiet" cover shows no second Paused message).
  const notes = notesPanel(task, { rows: 12, placeholder: 'Jot down names, places, numbers, times and what each speaker wants or thinks while you listen.' });
  notes.el.classList.add('pausable', 'quiet');
  let timer = null;
  let audio = null;
  let finished = false;
  // A change in the Sound panel applies to the recording that's playing.
  const onAudio = (e) => { if (audio) applyOutput(audio, e.detail); };
  window.addEventListener('celpip:audio', onAudio);
  ctx.onCleanup(() => { timer?.stop(); audio?.pause(); if ('speechSynthesis' in window) speechSynthesis.cancel(); window.removeEventListener('celpip:audio', onAudio); });

  function intro() {
    stage.replaceChildren(h('div', { class: 'card stack' },
      h('h2', {}, task.title),
      h('p', {}, p.context),
      p.scene_description ? h('div', { class: 'card soft' }, h('small', { class: 'muted' }, 'On the real test this part is a video. The scene: '), p.scene_description) : null,
      h('p', { class: 'muted' }, `${p.segments.length > 1 ? `${p.segments.length} recordings, each` : 'The recording'} plays once only. Questions appear after it ends, with about ${perQ} seconds per question.`),
      !p.audio ? h('p', { class: 'muted' }, 'Using your browser\'s voice (local Kokoro voices not installed).') : null,
      h('button', { class: 'primary', onclick: () => { window.onbeforeunload = () => true; listen(0); } }, 'Start listening')));
  }

  function listen(i) {
    const seg = p.segments[i];
    const fill = h('i', { style: { width: '0%' } });
    stage.replaceChildren(h('div', { class: 'card player' },
      h('span', { class: 'badge brand' }, `${seg.label} · ${i + 1} of ${p.segments.length}`),
      h('h2', {}, 'Listen carefully'),
      h('div', { class: 'bar meter' }, fill),
      h('small', { class: 'muted' }, 'The audio cannot be paused or replayed.')));
    const done = () => questions(i);
    if (p.audio?.[seg.id]) {
      audio = applyOutput(new Audio(audioUrl(p.audio[seg.id])));
      audio.addEventListener('timeupdate', () => { if (audio.duration) fill.style.width = `${(audio.currentTime / audio.duration) * 100}%`; });
      audio.addEventListener('ended', done, { once: true });
      audio.addEventListener('error', () => { toast('Audio file missing; using the browser voice.', 'error'); speakWithBrowser(seg.lines, p.speakers, (f) => { fill.style.width = `${f * 100}%`; }).then(done); }, { once: true });
      audio.play().catch((e) => toast(`Can't play audio: ${e.message}`, 'error'));
    } else {
      speakWithBrowser(seg.lines, p.speakers, (f) => { fill.style.width = `${f * 100}%`; }).then(done).catch((e) => toast(e.message, 'error'));
    }
  }

  function questions(i) {
    const seg = p.segments[i];
    const qs = p.questions.filter((q) => q.passage_id === seg.id || (!p.segments.some((sg) => sg.id === q.passage_id) && i === p.segments.length - 1));
    const last = i === p.segments.length - 1;
    const nextBtn = h('button', { class: 'primary', onclick: () => advance() }, last ? 'Submit' : 'Next recording');
    // The questions are locked while the timer is paused. (The recording itself plays once, without pausing, as on the test.)
    const work = h('div', { class: 'pausable' }, h('div', { class: 'stack' },
      qs.map((q) => questionCard(q, answers, { number: p.questions.indexOf(q) + 1 }))));
    const clock = timedControls(Math.max(30, qs.length * perQ), { lowAt: 15, cover: [work, notes.el], onDone: () => advance() });
    timer = clock.countdown;
    stage.replaceChildren(h('div', { class: 'stack' },
      h('div', { class: 'row spread' }, h('h2', {}, `Questions — ${seg.label}`), h('div', { class: 'row' }, clock.el, nextBtn)),
      work));
    function advance() {
      clock.release(); // stops the timer and unlocks the notes for the next recording
      if (last) submit(); else listen(i + 1);
    }
  }

  async function submit() {
    if (finished) return;
    finished = true;
    try {
      const res = await api.post('/api/objective/submit', { task_id: task.id, answers });
      window.onbeforeunload = null;
      notes.discard();
      const run = await partOfRun(task.id);
      if (run) { await nextPart(run, ctx); return; } // full test: results wait until the end
      location.hash = `#/attempt/${res.attempt_id}`;
    } catch (e) {
      finished = false;
      toast(e.message, 'error');
      stage.append(h('button', { class: 'primary', onclick: submit }, 'Retry submit'));
    }
  }

  intro();
  root.append(h('div', { class: 'stack' },
    h('div', {}, h('a', { href: '#/listening' }, '← Listening'), h('h1', {}, spec.name)),
    h('div', { class: 'split' }, stage, h('div', { class: 'sticky' }, notes.el))));
}

export async function listeningResult(root, ctx, attempt, spec) {
  const task = attempt.task;
  if (!task) throw new Error('The task for this attempt was deleted.');
  const p = task.payload;
  const answers = attempt.response || {};
  const review = Object.fromEntries(attempt.result.per_question.map((x) => [x.id, x]));
  const names = Object.fromEntries(p.speakers.map((sp) => [sp.id, sp.name]));
  root.append(h('div', { class: 'stack' },
    h('a', { href: '#/listening' }, '← Listening'),
    objectiveSummary(attempt, spec, 'Listening'),
    h('div', { class: 'row' }, h('a', { class: 'btn primary', href: `#/task/${task.id}` }, 'Retake this part'), h('a', { class: 'btn', href: '#/listening' }, 'New listening task')),
    p.segments.map((seg) => h('div', { class: 'split' },
      h('div', { class: 'card stack' },
        h('h3', {}, seg.label),
        p.audio?.[seg.id] ? applyOutput(h('audio', { controls: true, src: audioUrl(p.audio[seg.id]) })) : null,
        h('details', {}, h('summary', {}, 'Show transcript'),
          seg.lines.map((ln) => h('p', {}, h('strong', {}, `${names[ln.speaker] || ln.speaker}: `), ln.text)))),
      h('div', { class: 'stack' }, p.questions.filter((q) => q.passage_id === seg.id)
        .map((q) => questionCard(q, answers, { review, number: p.questions.indexOf(q) + 1 })))))));
}
