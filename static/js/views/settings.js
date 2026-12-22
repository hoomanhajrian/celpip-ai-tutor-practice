import { api, specs } from '../api.js';
import { h, toast } from '../dom.js';
import { needsSignIn, signInPanel } from '../signin.js';
import { audioCard } from './audiosettings.js';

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
  ['antigravity', 'Gemini through Google Antigravity: my Google account'],
];

const GOOGLE_DATA_NOTE = 'Google\'s Antigravity terms let Google use what you send (your answers and transcripts) to improve its products and models, and people at Google may review it. You can turn this off in Antigravity\'s settings (the Enable Telemetry setting).';

function antigravityStatus(ag) {
  const code = (t) => h('code', {}, t);
  if (ag.ready) {
    return [`Antigravity CLI ${ag.version || ''}, signed in with ${ag.own_login ? 'this profile\'s own' : 'your'} Google account ✓`,
      [ag.own_login ? 'This profile uses its own Google account, never the one signed in on this computer. ' : '',
        'Grading and generation use that Google plan\'s Antigravity quota (no per-call charge). Personal use only: Google doesn\'t allow sharing one person\'s plan. ', GOOGLE_DATA_NOTE]];
  }
  if (ag.allowed === false) return ['not available in this profile', [ag.problem]];
  if (ag.shared_account) return ['signed in with another profile\'s Google account', [ag.problem]];
  if (ag.found && !ag.logged_in && ag.own_login) {
    return ['Antigravity isn\'t signed in for this profile yet', [
      'This profile signs in with its own Google account: press Sign in with Google below. (Or, in a terminal, run ', code(ag.login_command),
      ', open the link it prints, sign in with your own Google account and paste the code back.)']];
  }
  if (!ag.found) {
    return ['the Antigravity CLI isn\'t installed', ['In a terminal, run ', code(ag.install_command), ', then ', code(ag.login_command),
      ' and sign in with your own Google account. Then press Test connection.']];
  }
  if (!ag.logged_in) {
    return ['the Antigravity CLI isn\'t signed in', ['Press Sign in with Google below. (Or, in a terminal, run ', code(ag.login_command), '.)']];
  }
  return ['not ready', [ag.problem]];
}

function claudeCodeStatus(cc) {
  const code = (t) => h('code', {}, t);
  if (cc.ready) {
    const plan = cc.subscription ? `your ${cc.subscription[0].toUpperCase()}${cc.subscription.slice(1)} plan` : 'your Claude plan';
    return [`Claude Code ${cc.version}, signed in with ${plan} ✓`,
      [cc.own_login ? 'This profile uses its own Claude account. ' : '',
        'Grading and generation count against that plan\'s usage limits (no per-call charge). Personal use only: each person needs their own Claude account.']];
  }
  if (cc.found && cc.version_ok && !cc.logged_in && cc.own_login) {
    return ['Claude Code isn\'t signed in for this profile yet', [
      'This profile signs in with its own Claude account: press Sign in with Claude below. (Or, in a terminal, run ', code(cc.login_command),
      ', type ', code('/login'), ' and sign in with your own Claude account.)']];
  }
  if (cc.found && cc.version_ok && !cc.logged_in) {
    return ['Claude Code isn\'t signed in', ['Press Sign in with Claude below. (Or, in a terminal, run ', code(cc.login_command), ' and type ', code('/login'), '.)']];
  }
  return ['Claude Code not ready', [cc.problem]];
}

function profileCard(health) {
  const p = health.profile;
  return h('div', { class: 'card stack' },
    h('div', { class: 'row spread' }, h('h2', {}, `Profile: ${p.name}`),
      h('div', { class: 'row' }, h('a', { class: 'btn small', href: '#/profiles' }, 'Switch profile'),
        h('a', { class: 'btn small', href: '#/profiles/manage' }, 'Manage profiles'))),
    h('small', { class: 'muted' }, p.computer_login
      ? 'This profile uses the Claude and Google sign-ins already set up on this computer. Other profiles each connect their own accounts.'
      : 'This profile uses its own accounts, never the ones already set up on this computer. Connect one below: Claude Code with your Claude subscription, the Claude API, or Gemini through Antigravity with your Google account.'));
}

function claudeStatus(health) {
  const a = health.claude_auth;
  const code = (t) => h('code', {}, t);
  let line;
  let tip = null;
  if (health.claude_backend === 'antigravity') {
    [line, tip] = antigravityStatus(health.antigravity);
  } else if (health.claude_backend === 'claude_code') {
    [line, tip] = claudeCodeStatus(health.claude_code);
  } else if (a.method === 'signin') {
    line = `signed in with ant auth login (ant profile "${a.profile}") ✓`;
    if (a.key_in_env) tip = ['An ANTHROPIC_API_KEY is also in .env (or your shell) but isn\'t used. For safety you can delete it.'];
  } else if (a.method === 'api_key') {
    line = 'using ANTHROPIC_API_KEY from .env ✓';
    tip = a.mode === 'auto'
      ? ['Safer: run ', code(health.ant_login_command), ' in a terminal. The app switches to the sign-in by itself; then delete the key from .env.']
      : ['Safer: run ', code(health.ant_login_command), ' in a terminal, set Sign-in below to "Sign-in first", then delete the key from .env.'];
  } else if (a.method === 'auth_token') {
    line = 'using ANTHROPIC_AUTH_TOKEN from the environment ✓';
  } else {
    line = 'not connected';
    tip = a.mode === 'api_key'
      ? ['Add ANTHROPIC_API_KEY to .env and restart the app.']
      : ['In a terminal, run ', code(health.ant_login_command), ' and approve in the browser. No restart needed.'];
  }

  const result = h('small', { class: 'muted' });
  async function test(e) {
    e.target.disabled = true;
    result.textContent = 'Testing…';
    try {
      const { models, backend } = await api.get('/api/models');
      result.textContent = backend === 'antigravity'
        ? `Antigravity is installed and signed in ✓ (${models.length} models for your account). This check uses none of your quota.`
        : backend === 'claude_code'
          ? 'Claude Code is installed and signed in ✓. This check uses none of your allowance.'
          : `Connected ✓ (${models.length} models available). This check is free.`;
    } catch (err) {
      result.textContent = err.message;
    } finally { e.target.disabled = false; }
  }
  const signIn = needsSignIn(health);
  return h('div', { class: 'stack' },
    h('p', {}, `${health.claude_backend === 'antigravity' ? 'Gemini' : 'Claude'}: ${line}`),
    tip ? h('small', { class: 'muted' }, tip) : null,
    signIn ? signInPanel(signIn, health) : null,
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
  const agyModelSel = select('agy_model', [['', 'Automatic: the first High model your plan offers'], ...(settings.agy_model ? [[settings.agy_model, settings.agy_model]] : [])]);
  const backendSel = select('claude_backend', BACKENDS);
  if (!health.antigravity_allowed) {
    const opt = backendSel.querySelector('option[value=antigravity]');
    opt.textContent += ' (not in this profile)';
    opt.disabled = settings.claude_backend !== 'antigravity';
  }
  const chosenBackend = () => form.claude_backend || settings.claude_backend;
  const loadModels = () => api.get('/api/models').then(({ models, names, backend }) => {
    if (backend === 'antigravity') {
      const current = form.agy_model ?? settings.agy_model;
      const ids = Array.from(new Set([...(current ? [current] : []), ...models]));
      agyModelSel.replaceChildren(h('option', { value: '' }, 'Automatic: the first High model your plan offers'),
        ...ids.map((m) => h('option', { value: m }, names?.[m] ? `${names[m]} · ${m}` : m)));
      agyModelSel.value = current;
      return;
    }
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
      for (const k of Object.keys(form)) { settings[k] = form[k]; delete form[k]; }
    } catch (e) { toast(e.message, 'error'); }
  }

  const claudeOnly = [
    field('API sign-in', select('claude_auth', AUTH_MODES), 'Claude API backend only. Sign-in (ant auth login) keeps no key in this project: its tokens are short-lived, renew themselves, and ant auth logout revokes them.'),
    field('Model', modelSel, 'Opus 5.5 is the default. Sonnet is cheaper; Haiku is cheapest but grades less reliably.'),
    field('Effort when grading', select('claude_effort_grading', effortOpts), 'Higher effort means more careful grading but more cost and time. High is recommended.'),
    field('Effort when generating tasks', select('claude_effort_generation', effortOpts)),
    field('Effort for drills & pictures', select('claude_effort_light', effortOpts)),
    check('claude_fallbacks', 'Refusal fallback', 'Claude API backend only. If Claude declines a request, the API automatically retries it on a fallback model.'),
  ];
  const agyOnly = [
    field('Gemini model', agyModelSel, 'The models your Google plan includes (from agy models). The part after the name is the effort level: High is best for grading. Save, then Test connection, to refresh the list.'),
    h('div', { class: 'card warn' }, h('strong', {}, 'Before you choose Gemini: '), GOOGLE_DATA_NOTE),
  ];
  const showBackendFields = () => {
    const agy = chosenBackend() === 'antigravity';
    claudeOnly.forEach((el) => { el.hidden = agy; });
    agyOnly.forEach((el) => { el.hidden = !agy; });
  };
  backendSel.addEventListener('change', showBackendFields);
  showBackendFields();
  const aiCard = h('div', { class: 'card stack' },
    h('h2', {}, 'Claude or Gemini'),
    field('Backend', backendSel, 'Claude Code runs the official claude program signed in with your claude.ai plan; Gemini runs Google\'s official Antigravity CLI (agy) signed in with your Google account. Both are for your own use only and count against that plan\'s limits, with no per-call charge. The Claude API is billed per call.'),
    ...claudeOnly, ...agyOnly,
    check('scene_illustrations', 'Pictures for Speaking Tasks 3, 4 and 8', 'With Gemini, Gemini makes a photo-style picture of the scene (about 45 seconds each, from your Google plan\'s quota). With Claude, or with this off, the scene is described in words.'));

  const usageRow = (label, u) => h('tr', {}, h('td', {}, label), h('td', {}, u.calls), h('td', { class: 'mono' }, `${u.input_tokens.toLocaleString()} / ${u.output_tokens.toLocaleString()}`),
    h('td', { class: 'mono' }, u.cache_read_tokens.toLocaleString()), h('td', { class: 'mono' }, `$${u.cost_usd.toFixed(3)}`));

  root.append(h('div', { class: 'stack' },
    h('h1', {}, 'Settings'),
    h('small', { class: 'muted' }, 'These settings belong to this profile.'),
    profileCard(health),
    h('div', { class: 'card stack' },
      h('h2', {}, 'Status'),
      statusBox,
      h('small', { class: 'muted' }, health.profile.computer_login
        ? 'The app uses the Claude or Google account signed in on this computer, and only this computer can open it: it refuses connections from other computers and from other websites.'
        : 'The app uses this profile\'s own Claude or Google account, and only this computer can open it: it refuses connections from other computers and from other websites.'),
      h('p', {}, `Whisper (${health.whisper_model}): ${health.whisper_ready ? 'downloaded ✓' : 'not downloaded'} · Kokoro voices: ${health.kokoro_ready ? 'downloaded ✓' : 'not downloaded'}`),
      !health.whisper_ready || !health.kokoro_ready ? h('small', { class: 'muted' }, 'Run python scripts/download_models.py once to fetch the local models.') : null),
    h('div', { class: 'grid two' },
      aiCard,
      h('div', { class: 'card stack' },
        h('h2', {}, 'Grading precision'),
        check('precise_mode', 'Precise mode', 'Grades each answer several times independently and takes the median per dimension. Flags low confidence when passes disagree. Costs about N× more.'),
        field('Passes in precise mode', number('precise_passes', { min: 2, max: 5 })),
        check('apply_length_caps', 'Apply Task Fulfillment caps', 'Caps the score for answers far under length, missing requirements, or using little of the speaking time.'),
        field('Target level (CLB)', number('target_level', { min: 4, max: 12, id: 'target-level' }), 'The level you\'re aiming for in every skill. Your study plan, dashboard and score reports measure you against it.'),
        h('h2', {}, 'Local models'),
        field('Whisper model (speech-to-text)', select('whisper_model', WHISPER_MODELS)),
        field('Listening voices', select('tts_engine', [['kokoro', 'Kokoro (local, natural)'], ['browser', 'Browser voice']])),
        field('Voice speed', number('tts_speed', { min: 0.7, max: 1.3, step: 0.05 })))),
    h('div', { class: 'row' }, h('button', { class: 'primary', onclick: save }, 'Save settings')),
    audioCard(),
    h('div', { class: 'card stack' },
      h('h2', {}, 'AI usage & cost'),
      h('table', { class: 'list' },
        h('thead', {}, h('tr', {}, h('th', {}, ''), h('th', {}, 'Calls'), h('th', {}, 'Tokens in / out'), h('th', {}, 'Cached reads'), h('th', {}, 'Est. cost'))),
        h('tbody', {}, usageRow('Today (UTC)', usage.today), usageRow('All time', usage.all_time))),
      usage.by_purpose.length ? h('small', { class: 'muted' }, usage.by_purpose.map((p) => `${p.purpose}: ${p.calls} calls, $${p.cost_usd}`).join(' · ')) : null,
      usage.all_time.subscription_calls ? h('small', { class: 'muted' }, `${usage.all_time.subscription_calls} of these calls ran on a subscription (Claude Code or Antigravity): no per-call cost, but they count against that plan's usage limits.`) : null,
      h('small', { class: 'muted' }, 'API costs are estimated from list prices; your Anthropic Console shows the exact bill.')),
    await calibrationCard(s)));
  const scrollTo = sessionStorage.getItem('celpip-scroll');
  if (scrollTo) {
    sessionStorage.removeItem('celpip-scroll');
    setTimeout(() => {
      const el = document.getElementById(scrollTo);
      el?.scrollIntoView({ block: scrollTo === 'target-level' ? 'center' : 'start' });
      if (el?.tagName === 'INPUT') el.focus();
    }, 50);
  }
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
