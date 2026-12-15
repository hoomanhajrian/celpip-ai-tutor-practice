import { api, pollJob, specs } from '../api.js';
import { fmtDate, h, levelClass, overlay, toast } from '../dom.js';
import { pageHead } from '../icons.js';

const INTRO = {
  writing: 'Two tasks, 150–200 words each. Graded by Claude on Content/Coherence, Vocabulary, Readability and Task Fulfillment.',
  speaking: 'Eight tasks with official preparation and speaking times. Your recording is transcribed locally by Whisper, then graded by Claude.',
  reading: 'Four parts with official question counts and timers. Answer keys are double-checked by an independent solver before you see them.',
  listening: 'Six parts. Audio is generated locally with Kokoro voices and plays once only, as on the real test.',
};
const TITLES = { writing: 'Writing', speaking: 'Speaking', reading: 'Reading', listening: 'Listening' };

export async function healthWarnings(section) {
  const health = await api.get('/api/health');
  const out = [];
  if (!health.claude_ready && health.claude_backend === 'claude_code') {
    out.push(h('div', { class: 'card warn' },
      h('strong', {}, 'Claude Code isn\'t ready. '), health.claude_code.problem, ' ',
      'Generating and grading need it (or switch the backend in ', h('a', { href: '#/settings' }, 'Settings'), ').'));
  } else if (!health.claude_ready) {
    const mode = health.claude_auth.mode;
    out.push(h('div', { class: 'card warn' },
      h('strong', {}, 'Claude isn\'t connected. '),
      'Generating and grading need Claude. ',
      mode === 'api_key'
        ? ['Add ANTHROPIC_API_KEY to the .env file and restart the app, or switch to sign-in in ', h('a', { href: '#/settings' }, 'Settings'), '.']
        : ['In a terminal, run ', h('code', {}, 'ant auth login'), ' and approve in the browser, then reload this page (no restart needed). ',
          mode === 'auto' ? 'An API key in .env also works.' : null]));
  }
  if (section === 'speaking' && !health.whisper_ready) {
    out.push(h('div', { class: 'card warn' }, h('strong', {}, 'Whisper model not downloaded yet. '),
      'Run ', h('code', {}, 'python scripts/download_models.py'), ' once, or the first grading will download it (~460 MB) and take longer.'));
  }
  if (section === 'listening' && !health.kokoro_ready) {
    out.push(h('div', { class: 'card warn' }, h('strong', {}, 'Kokoro voices not downloaded. '),
      'Listening will use your browser\'s built-in voice instead. Run ', h('code', {}, 'python scripts/download_models.py'), ' for natural local voices.'));
  }
  return out;
}

export async function startGeneration(kind, name, ctx) {
  const { task_id: taskId, job_id: jobId } = await api.post('/api/tasks/generate', { kind });
  const ov = overlay(`Creating ${name}`, 'Starting…');
  let background = false;
  const bgBtn = h('button', { class: 'ghost small', onclick: () => { background = true; ov.close(); } }, 'Continue in background');
  document.querySelector('.overlay .card')?.append(bgBtn);
  try {
    await pollJob(jobId, (j) => ov.update(j.message, j.progress), () => ctx.active && !background);
    if (!background && ctx.active) {
      ov.close();
      location.hash = `#/task/${taskId}`;
    } else {
      toast(`${name} is ready.`, 'ok');
    }
  } catch (e) {
    ov.close();
    toast(e.message, 'error');
  }
}

export async function sectionView(root, ctx, section) {
  const s = await specs();
  const kinds = Object.values(s[section]);
  const listBox = h('div', { class: 'tasklist' });

  const kindCards = kinds.map((k) => {
    const timing = section === 'writing' ? `${k.minutes} min · ${k.min_words}–${k.max_words} words`
      : section === 'speaking' ? `${k.choose ? `choose ${k.choose}s · ` : ''}prep ${k.prep}s · speak ${k.speak}s`
        : section === 'reading' ? `${k.questions} questions · ${k.minutes} min`
          : `${k.questions} questions`;
    return h('button', { class: 'kind', onclick: () => startGeneration(k.code, k.name, ctx) },
      h('strong', {}, k.name), h('small', { class: 'muted' }, timing), h('small', { class: 'muted' }, k.description || k.layout),
      h('span', { class: 'badge brand', style: { justifySelf: 'start', marginTop: '.3rem' } }, '+ New task'));
  });

  root.append(
    h('div', { class: `stack sec-${section}` },
      pageHead(TITLES[section], INTRO[section], section),
      ...(await healthWarnings(section)),
      h('div', { class: 'section-title' }, h('h2', {}, 'Start a new task'), h('small', { class: 'muted' }, 'Claude writes a fresh, exam-style task each time')),
      h('div', { class: 'kind-grid' }, kindCards),
      h('a', { href: `#/guide/${{ writing: 'w1', speaking: 's1' }[section] || section}` },
        section === 'writing' || section === 'speaking' ? 'See sample answers at levels 5–11 and templates for every task →' : 'See the score needed for each level, and strategies for every part →'),
      h('div', { class: 'section-title' }, h('h2', {}, 'Your tasks')),
      listBox));

  async function refresh() {
    const tasks = await api.get(`/api/tasks?section=${section}`);
    listBox.replaceChildren(...(tasks.length ? tasks.map((t) => taskRow(t, s[section][t.kind], refresh)) :
      [h('div', { class: 'empty' }, 'No tasks yet. Pick a task type above to generate one.')]));
    return tasks.some((t) => t.status === 'generating');
  }
  let pending = await refresh();
  const timer = setInterval(async () => { if (pending) pending = await refresh(); }, 3000);
  ctx.onCleanup(() => clearInterval(timer));
  // Re-check periodically even if nothing was pending (background generation started from another page).
  const slow = setInterval(async () => { pending = await refresh(); }, 15000);
  ctx.onCleanup(() => clearInterval(slow));
}

function taskRow(t, spec, refresh) {
  const status = t.status === 'ready' ? null
    : t.status === 'generating' ? h('span', { class: 'badge warn' }, 'Generating…')
      : h('span', { class: 'badge bad', title: t.error || '' }, 'Failed');
  const best = t.best != null ? h('span', { class: `badge ${levelClass(t.best)}` }, `Best ${t.best}`) : null;
  return h('div', { class: 'taskrow' },
    h('div', { class: 'meta' },
      h('strong', {}, t.title),
      h('small', { class: 'muted' }, `${spec?.name || t.kind} · ${fmtDate(t.created_at)} · ${t.attempts} attempt${t.attempts === 1 ? '' : 's'}`),
      t.status === 'failed' && t.error ? h('small', { class: 'muted' }, t.error) : null),
    h('div', { class: 'row' }, status, best,
      t.status === 'ready' ? h('a', { class: 'btn primary', href: `#/task/${t.id}` }, t.attempts ? 'Try again' : 'Start') : null,
      t.status !== 'generating' ? h('button', {
        class: 'ghost small', title: 'Delete task',
        onclick: async () => {
          if (!window.confirm('Delete this task? Your past attempts stay in History.')) return;
          try { await api.del(`/api/tasks/${t.id}`); refresh(); } catch (e) { toast(e.message, 'error'); }
        },
      }, 'Delete') : null));
}
