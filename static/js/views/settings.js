import { api, specs } from '../api.js';
import { h, toast } from '../dom.js';

const WHISPER_MODELS = [
  ['base.en', 'base.en — fastest, less accurate'],
  ['small.en', 'small.en — recommended balance'],
  ['distil-small.en', 'distil-small.en — fast, good accuracy'],
  ['medium.en', 'medium.en — most accurate, slow on CPU'],
];

const AUTH_MODES = [
  ['auto', 'Sign-in first, API key as backup'],
  ['signin', 'Sign-in only (ignore any API key)'],
  ['api_key', 'API key from .env only'],
];

const BACKENDS = [
  ['api', 'Claude API (Console credits or API key)'],
  ['claude_code', 'Claude Code: my Claude subscription (personal use only)'],
];

function claudeCodeStatus(cc) {
  if (cc.ready) {
    const plan = cc.subscription ? `your ${cc.subscription[0].toUpperCase()}${cc.subscription.slice(1)} plan` : 'your Claude plan';
    return [`Claude Code ${cc.version}, signed in with ${plan} ✓`,
      ['Grading and generation count against your plan\'s usage limits (no per-call charge). Personal use only: don\'t share the app in this mode.']];
  }
  return ['Claude Code not ready', [cc.problem]];
}

function claudeStatus(health) {
  const a = health.claude_auth;
  const code = (t) => h('code', {}, t);
  let line;
  let tip = null;
  if (health.claude_backend === 'claude_code') {
    [line, tip] = claudeCodeStatus(health.claude_code);
  } else if (a.method === 'signin') {
    line = `signed in with ant auth login (profile "${a.profile}") ✓`;
    if (a.key_in_env) tip = ['An ANTHROPIC_API_KEY is also in .env (or your shell) but isn\'t used. For safety you can delete it.'];
  } else if (a.method === 'api_key') {
    line = 'using ANTHROPIC_API_KEY from .env ✓';
    tip = a.mode === 'auto'
      ? ['Safer: run ', code('ant auth login'), ' in a terminal. The app switches to the sign-in by itself; then delete the key from .env.']
      : ['Safer: run ', code('ant auth login'), ' in a terminal, set Sign-in below to "Sign-in first", then delete the key from .env.'];
  } else if (a.method === 'auth_token') {
    line = 'using ANTHROPIC_AUTH_TOKEN from the environment ✓';
  } else {
    line = 'not connected';
    tip = a.mode === 'api_key'
      ? ['Add ANTHROPIC_API_KEY to .env and restart the app.']
      : ['In a terminal, run ', code('ant auth login'), ' and approve in the browser. No restart needed.'];
  }

  const result = h('small', { class: 'muted' });
  async function test(e) {
    e.target.disabled = true;
    result.textContent = 'Testing…';
    try {
      const { models, backend } = await api.get('/api/models');
      result.textContent = backend === 'claude_code'
        ? 'Claude Code is installed and signed in ✓. This check uses none of your allowance.'
        : `Connected ✓ (${models.length} models available). This check is free.`;
    } catch (err) {
      result.textContent = err.message;
    } finally { e.target.disabled = false; }
  }
  return h('div', { class: 'stack' },
    h('p', {}, `Claude: ${line}`),
    tip ? h('small', { class: 'muted' }, tip) : null,
    h('div', { class: 'row' }, h('button', { class: 'ghost small', onclick: test }, 'Test connection'), result));
}

export async function settingsView(root) {
  const [{ settings, effort_levels: efforts }, usage, health, s] = await Promise.all([
    api.get('/api/settings'), api.get('/api/usage'), api.get('/api/health'), specs()]);
  const form = {};
  const statusBox = h('div', {}, claudeStatus(health));

  const select = (key, options) => {
    const el = h('select', { onchange: (e) => { form[key] = e.target.value; } },
      options.map(([v, l]) => h('option', { value: v }, l)));
    el.value = String(settings[key]);
    return el;
  };
  const check = (key, label, note) => h('label', { class: 'check' },
    h('input', { type: 'checkbox', checked: settings[key], onchange: (e) => { form[key] = e.target.checked; } }),
    h('span', {}, label, note ? h('br') : null, note ? h('small', { class: 'muted' }, note) : null));
  const field = (label, control, note) => h('label', { class: 'field' }, label, control, note ? h('small', { class: 'muted' }, note) : null);
  const number = (key, attrs) => h('input', { type: 'number', value: settings[key], ...attrs, onchange: (e) => { form[key] = Number(e.target.value); } });

  const modelSel = select('claude_model', [[settings.claude_model, settings.claude_model]]);
  const loadModels = () => api.get('/api/models').then(({ models }) => {
    const current = form.claude_model || settings.claude_model;
    const all = Array.from(new Set([current, ...models]));
    modelSel.replaceChildren(...all.map((m) => h('option', { value: m }, m)));
    modelSel.value = current;
  }).catch(() => { /* offline or not connected: keep current */ });
  loadModels();
  const effortOpts = efforts.map((e) => [e, e]);

  async function save() {
    try {
      await api.put('/api/settings', form);
      toast('Settings saved.', 'ok');
      if ('claude_auth' in form || 'claude_backend' in form) {
        statusBox.replaceChildren(claudeStatus(await api.get('/api/health')));
        loadModels();
      }
    } catch (e) { toast(e.message, 'error'); }
  }

  const usageRow = (label, u) => h('tr', {}, h('td', {}, label), h('td', {}, u.calls), h('td', { class: 'mono' }, `${u.input_tokens.toLocaleString()} / ${u.output_tokens.toLocaleString()}`),
    h('td', { class: 'mono' }, u.cache_read_tokens.toLocaleString()), h('td', { class: 'mono' }, `$${u.cost_usd.toFixed(3)}`));

  root.append(h('div', { class: 'stack' },
    h('h1', {}, 'Settings'),
    h('div', { class: 'card stack' },
      h('h2', {}, 'Status'),
      statusBox,
      h('small', { class: 'muted' }, 'The app uses the Claude account signed in on this computer, and only you can open it: it refuses connections from other computers and from other websites.'),
      h('p', {}, `Whisper (${health.whisper_model}): ${health.whisper_ready ? 'downloaded ✓' : 'not downloaded'} · Kokoro voices: ${health.kokoro_ready ? 'downloaded ✓' : 'not downloaded'}`),
      !health.whisper_ready || !health.kokoro_ready ? h('small', { class: 'muted' }, 'Run python scripts/download_models.py once to fetch the local models.') : null),
    h('div', { class: 'grid two' },
      h('div', { class: 'card stack' },
        h('h2', {}, 'Claude'),
        field('Backend', select('claude_backend', BACKENDS), 'Claude Code runs the official claude program signed in with your claude.ai plan, for your own use only. It counts against your plan\'s usage limits; Sonnet uses less of them than Opus.'),
        field('API sign-in', select('claude_auth', AUTH_MODES), 'Claude API backend only. Sign-in (ant auth login) keeps no key in this project: its tokens are short-lived, renew themselves, and ant auth logout revokes them.'),
        field('Model', modelSel, 'Opus 5.5 is the default. Sonnet is cheaper; Haiku is cheapest but grades less reliably.'),
        field('Effort when grading', select('claude_effort_grading', effortOpts), 'Higher effort means more careful grading but more cost and time. High is recommended.'),
        field('Effort when generating tasks', select('claude_effort_generation', effortOpts)),
        field('Effort for drills & pictures', select('claude_effort_light', effortOpts)),
        check('claude_fallbacks', 'Refusal fallback', 'Claude API backend only. If Claude declines a request, the API automatically retries it on a fallback model.'),
        check('scene_illustrations', 'Draw pictures for Speaking Tasks 3, 4 and 8', 'Claude draws an SVG picture (~$0.05–0.20 each). Off: the scene is described in words.')),
      h('div', { class: 'card stack' },
        h('h2', {}, 'Grading precision'),
        check('precise_mode', 'Precise mode', 'Grades each answer several times independently and takes the median per dimension. Flags low confidence when passes disagree. Costs about N× more.'),
        field('Passes in precise mode', number('precise_passes', { min: 2, max: 5 })),
        check('apply_length_caps', 'Apply Task Fulfillment caps', 'Caps the score for answers far under length, missing requirements, or using little of the speaking time.'),
        field('Target level', number('target_level', { min: 4, max: 12 })),
        h('h2', {}, 'Local models'),
        field('Whisper model (speech-to-text)', select('whisper_model', WHISPER_MODELS)),
        field('Listening voices', select('tts_engine', [['kokoro', 'Kokoro (local, natural)'], ['browser', 'Browser voice']])),
        field('Voice speed', number('tts_speed', { min: 0.7, max: 1.3, step: 0.05 })))),
    h('div', { class: 'row' }, h('button', { class: 'primary', onclick: save }, 'Save settings')),
    h('div', { class: 'card stack' },
      h('h2', {}, 'Claude usage & cost'),
      h('table', { class: 'list' },
        h('thead', {}, h('tr', {}, h('th', {}, ''), h('th', {}, 'Calls'), h('th', {}, 'Tokens in / out'), h('th', {}, 'Cached reads'), h('th', {}, 'Est. cost'))),
        h('tbody', {}, usageRow('Today (UTC)', usage.today), usageRow('All time', usage.all_time))),
      usage.by_purpose.length ? h('small', { class: 'muted' }, usage.by_purpose.map((p) => `${p.purpose}: ${p.calls} calls, $${p.cost_usd}`).join(' · ')) : null,
      usage.all_time.subscription_calls ? h('small', { class: 'muted' }, `${usage.all_time.subscription_calls} of these calls ran through Claude Code on your subscription: no API cost, but they count against your plan's usage limits.`) : null,
      h('small', { class: 'muted' }, 'API costs are estimated from list prices; your Anthropic Console shows the exact bill.')),
    await calibrationCard(s)));
}

async function calibrationCard(s) {
  const kinds = [...Object.values(s.writing), ...Object.values(s.speaking)];
  const list = h('div', { class: 'stack' });
  const kind = h('select', {}, kinds.map((k) => h('option', { value: k.code }, k.name)));
  const prompt = h('textarea', { rows: 3, placeholder: 'The task prompt' });
  const response = h('textarea', { rows: 6, placeholder: 'The response (for Speaking: a transcript)' });
  const overall = h('input', { type: 'number', min: 1, max: 12, placeholder: 'Official level' });
  const dimInputs = ['content_coherence', 'vocabulary', 'readability', 'listenability', 'task_fulfillment']
    .map((d) => [d, h('input', { type: 'number', min: 1, max: 12, placeholder: s.dimension_labels[d], title: s.dimension_labels[d], style: { width: '9rem' } })]);

  async function load() {
    const rows = await api.get('/api/calibration');
    list.replaceChildren(...rows.map((r) => h('div', { class: 'taskrow' },
      h('div', { class: 'meta' }, h('strong', {}, `${r.kind.toUpperCase()} · official level ${r.official.overall}`), h('small', { class: 'muted' }, r.prompt.slice(0, 120))),
      h('button', { class: 'ghost small', onclick: async () => { await api.del(`/api/calibration/${r.id}`); load(); } }, 'Delete'))));
  }

  async function add() {
    const official = { overall: Number(overall.value) || null };
    for (const [d, el] of dimInputs) if (el.value) official[d] = Number(el.value);
    try {
      await api.post('/api/calibration', { kind: kind.value, prompt: prompt.value, response: response.value, official });
      prompt.value = response.value = overall.value = '';
      dimInputs.forEach(([, el]) => { el.value = ''; });
      toast('Calibration sample added.', 'ok');
      load();
    } catch (e) { toast(e.message, 'error'); }
  }

  await load();
  return h('div', { class: 'card stack' },
    h('h2', {}, 'Calibration samples'),
    h('p', { class: 'muted' }, 'Add responses that were scored officially (e.g. your real test result, or an official sample with its published level). The grader uses up to 3 per task type as anchors, and scripts/calibrate.py measures how close the grader gets to the official scores.'),
    h('div', { class: 'grid two' },
      h('div', { class: 'stack' }, kind, prompt, response),
      h('div', { class: 'stack' }, overall, h('small', { class: 'muted' }, 'Per-dimension levels (optional):'), h('div', { class: 'row' }, dimInputs.map(([, el]) => el)),
        h('button', { class: 'primary', onclick: add }, 'Add sample'))),
    list);
}
