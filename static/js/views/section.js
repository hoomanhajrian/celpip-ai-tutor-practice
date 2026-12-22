import { api, pollJob, specs } from '../api.js';
import { fmtDate, h, levelClass, overlay, toast } from '../dom.js';
import { icon, pageHead } from '../icons.js';
import { modelsDownload } from '../setup.js';
import { needsSignIn, signInPanel } from '../signin.js';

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
  const signIn = needsSignIn(health);
  if (!health.claude_ready && (health.claude_backend === 'antigravity' || health.claude_backend === 'claude_code')) {
    const gemini = health.claude_backend === 'antigravity';
    const st = gemini ? health.antigravity : health.claude_code;
    // Not signed in yet: a button does it (the problem text with the terminal command is for everything else).
    const why = signIn && !st.shared_account
      ? `${gemini ? 'Antigravity' : 'Claude Code'} isn't signed in${health.profile.computer_login ? '' : ' for this profile'} yet. `
      : `${st.problem} `;
    out.push(h('div', { class: 'card warn stack' },
      h('div', {}, h('strong', {}, `${gemini ? 'Gemini (Antigravity)' : 'Claude Code'} isn't ready. `), why,
        'Generating and grading need it (or switch the backend in ', h('a', { href: '#/settings' }, 'Settings'), ').'),
      signIn ? signInPanel(signIn, health) : null));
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
  if (section === 'dashboard' && (!health.whisper_ready || !health.kokoro_ready)) {
    out.push(h('div', { class: 'card warn stack' },
      h('div', {}, h('strong', {}, 'One more setup step: the speech models. '),
        'Speaking needs Whisper (it turns your recording into text) and Listening needs the Kokoro voices. Both run on this computer; download them once.'),
      modelsDownload()));
  }
  if (section === 'speaking' && !health.whisper_ready) {
    out.push(h('div', { class: 'card warn stack' },
      h('div', {}, h('strong', {}, 'Whisper model not downloaded yet. '),
        'It turns your recording into text on this computer. Download it now, or the first grading downloads it (~460 MB) and takes longer.'),
      modelsDownload()));
  }
  if (section === 'listening' && !health.kokoro_ready) {
    out.push(h('div', { class: 'card warn stack' },
      h('div', {}, h('strong', {}, 'Kokoro voices not downloaded. '),
        'Listening uses your browser\'s built-in voice until you download the natural local voices.'),
      modelsDownload()));
  }
  return out;
}

// Ask Claude for a new task, show progress, then open it. `what` is { kind: 'r2' } for one task type, or
// { section: 'reading' } to let the server pick the type you've practised least.
export async function startGeneration(what, ctx) {
  let out;
  try {
    out = await api.post('/api/tasks/generate', what);
  } catch (e) {
    toast(e.message, 'error');
    return;
  }
  const section = TITLES[out.section];
  const ov = overlay(`Creating a new ${section} task`, 'Starting…', out.name);
  let background = false;
  let closed;
  const overlayClosed = new Promise((resolve) => { closed = resolve; });
  const close = () => { ov.close(); closed(); };
  const bgBtn = h('button', {
    class: 'ghost small',
    onclick: () => {
      background = true;
      close();
      toast(`Creating ${out.name} in the background. You'll see a message when it's ready.`);
    },
  }, 'Continue in background');
  document.querySelector('.overlay .card')?.append(bgBtn);
  // Keep watching after "Continue in background" too, so the "ready" message is true when it appears.
  (async () => {
    try {
      await pollJob(out.job_id, (j) => { if (!background) ov.update(j.message, j.progress); });
      close();
      if (!background && ctx.active) location.hash = `#/task/${out.task_id}`;
      else toast(`New ${section} task ready: ${out.name}`, 'ok');
    } catch (e) {
      close();
      toast(e.message, 'error');
    }
  })();
  await overlayClosed; // resolves when the overlay goes away, so the caller can re-enable its button
}

// A button that generates a new task in `section` (the type you've practised least). Used on each section
// page and on the plan page. `tile` gives the larger coloured tile used on the plan page.
export function generateButton(section, ctx, { tile = false } = {}) {
  const name = TITLES[section];
  const btn = h('button', {
    class: tile ? `gen-tile sec-${section}` : `gen-btn sec-${section}`,
    title: `Claude writes a new ${name} task of the type you've practised least, then opens it.`,
    onclick: async () => {
      btn.disabled = true;
      try { await startGeneration({ section }, ctx); } finally { btn.disabled = false; }
    },
  }, tile
    ? [h('span', { class: 'icon-chip' }, icon(section)), h('span', { class: 'gen-tile-text' }, h('strong', {}, name), h('small', {}, 'Generate a new task')), icon('generate')]
    : [icon('generate'), `Generate new ${name} task`]);
  return btn;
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
    const card = h('button', {
      class: 'kind',
      onclick: async () => {
        card.disabled = true;
        try { await startGeneration({ kind: k.code }, ctx); } finally { card.disabled = false; }
      },
    },
    h('strong', {}, k.name), h('small', { class: 'muted' }, timing), h('small', { class: 'muted' }, k.description || k.layout),
    h('span', { class: 'badge brand kind-go' }, icon('generate'), 'Generate this task'));
    return card;
  });

  root.append(
    h('div', { class: `stack sec-${section}` },
      pageHead(TITLES[section], INTRO[section], section, generateButton(section, ctx)),
      ...(await healthWarnings(section)),
      h('div', { class: 'section-title' }, h('h2', {}, 'Or choose the task type'), h('small', { class: 'muted' }, 'Claude writes a fresh, exam-style task each time')),
      h('div', { class: 'kind-grid' }, kindCards),
      h('a', { href: `#/guide/${{ writing: 'w1', speaking: 's1' }[section] || section}` },
        section === 'writing' || section === 'speaking' ? 'See sample answers at levels 5–11 and templates for every task →' : 'See the score needed for each level, and strategies for every part →'),
      h('div', { class: 'section-title' }, h('h2', {}, 'Your tasks')),
      listBox));

  async function refresh() {
    const tasks = await api.get(`/api/tasks?section=${section}`);
    listBox.replaceChildren(...(tasks.length ? tasks.map((t) => taskRow(t, s[section][t.kind], refresh)) :
      [h('div', { class: 'empty' }, `No tasks yet. Press “Generate new ${TITLES[section]} task” above, or pick a task type.`)]));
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
