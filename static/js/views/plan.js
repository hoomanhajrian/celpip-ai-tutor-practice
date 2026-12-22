import { api } from '../api.js';
import { bar, confirmDialog, h, levelClass, setChildren, toast } from '../dom.js';
import { iconChip, pageHead } from '../icons.js';
import { openPlanItem, SECTION_NAMES as SECTION, startTest } from '../testrun.js';
import { generateButton } from './section.js';

const ORDER = ['listening', 'reading', 'writing', 'speaking'];
const SHOW_AHEAD = 6;
const fmtClock = (iso) => new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
const asDate = (iso) => new Date(`${iso}T12:00:00`);
const isoDay = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
const addDays = (iso, n) => { const d = asDate(iso); d.setDate(d.getDate() + n); return isoDay(d); };
export const fmtDay = (iso) => asDate(iso).toLocaleDateString([], { weekday: 'short', month: 'short', day: 'numeric' });
export const fmtLongDay = (iso) => asDate(iso).toLocaleDateString([], { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' });

export function daysLeftText(days) {
  if (days > 1) return `${days} days to your test`;
  if (days === 1) return 'Your test is tomorrow';
  if (days === 0) return 'Your test is today. Good luck!';
  return 'Your test date has passed';
}

// "Start Test 3" / "Continue Test 3": takes the test part after part (see testrun.js).
function startButton(t, ctx, cls = 'primary') {
  const btn = h('button', {
    class: cls,
    onclick: async () => { btn.disabled = true; try { await startTest(t.n, ctx); } finally { btn.disabled = false; } },
  }, `${t.status === 'in_progress' ? 'Continue' : 'Start'} Test ${t.n}`);
  return btn;
}

// ---------------- set-up form ----------------

function setupCard(data, { onDone, onCancel }) {
  const st = { date: data.configured && data.days_left > 0 ? data.test_date : '', perWeek: data.per_week || 3 };
  const preview = h('div', { class: 'plan-preview' });
  const hours = h('small', { class: 'muted' });
  const createBtn = h('button', { class: 'primary', type: 'submit', disabled: true }, data.configured ? 'Replace my plan' : 'Create my plan');
  const dateIn = h('input', {
    type: 'date', id: 'plan-date', required: true, min: addDays(data.today, 1), max: addDays(data.today, 366),
    oninput: () => { st.date = dateIn.value; update(); },
  });
  dateIn.value = st.date;
  const weekBtns = [1, 2, 3, 4, 5, 6, 7].map((n) => h('button', {
    type: 'button', class: 'seg', 'aria-pressed': String(n === st.perWeek), 'aria-label': `${n} a week`,
    onclick: () => {
      st.perWeek = n;
      weekBtns.forEach((b, i) => b.setAttribute('aria-pressed', String(i + 1 === n)));
      update();
    },
  }, String(n)));

  let seq = 0;
  async function update() {
    hours.textContent = `About ${st.perWeek * 3} hours of practice a week. Each full test takes about 3 hours.`;
    createBtn.disabled = true;
    if (!st.date) {
      setChildren(preview, h('span', { class: 'muted' }, 'Choose your test date to see your schedule.'));
      return;
    }
    const mine = ++seq;
    try {
      const p = await api.post('/api/plan/preview', { test_date: st.date, per_week: st.perWeek });
      if (mine !== seq) return;
      const extra = p.dates.length - 12;
      setChildren(preview,
        h('p', {},
          h('strong', {}, `${p.count} full practice test${p.count === 1 ? '' : 's'}`),
          p.count === 1 ? ` on ${fmtDay(p.dates[0])}.` : `, from ${fmtDay(p.dates[0])} to ${fmtDay(p.dates.at(-1))}.`,
          p.rest_day ? ' The day before your test is left free.' : ''),
        h('div', { class: 'preview-dates' }, p.dates.slice(0, 12).map((d, i) => h('span', { class: 'chip' }, `${i + 1} · ${fmtDay(d)}`)),
          extra > 0 ? h('span', { class: 'muted' }, `and ${extra} more`) : null));
      createBtn.disabled = false;
    } catch (e) {
      if (mine === seq) setChildren(preview, h('span', { class: 'error-text' }, e.message));
    }
  }

  async function submit(e) {
    e.preventDefault();
    if (data.configured) {
      const ok = await confirmDialog('Replace your plan?',
        'Your new schedule replaces the current one. Parts you have taken stay in History. Parts already prepared but not taken are reused in the new plan.',
        [{ label: 'Cancel', value: false }, { label: 'Replace my plan', value: true, class: 'primary' }]);
      if (!ok) return;
    }
    createBtn.disabled = true;
    try {
      onDone(await api.post('/api/plan/setup', { test_date: st.date, per_week: st.perWeek }));
      toast('Your study plan is ready.', 'ok');
    } catch (err) {
      toast(err.message, 'error');
      createBtn.disabled = false;
    }
  }

  update();
  return h('form', { class: 'card stack setup-card', onsubmit: submit },
    h('h2', {}, data.configured ? 'Change your plan' : 'Set up your study plan'),
    h('p', { class: 'muted' }, 'Tell the app when your CELPIP test is and how often you want to practise. It schedules full practice tests from today until then: Listening, Reading, Writing and Speaking in official order, like the real test.'),
    data.old_plan ? h('div', { class: 'card warn' }, 'Plans are now built around your test date, with full practice tests. Parts your 30-day plan already prepared are reused, so no work is lost.') : null,
    h('div', { class: 'setup-field' },
      h('label', { for: 'plan-date' }, 'When is your CELPIP test?'),
      dateIn),
    h('div', { class: 'setup-field' },
      h('span', { class: 'field-label', id: 'per-week-label' }, 'How many full practice tests a week?'),
      h('div', { class: 'seg-group', role: 'group', 'aria-labelledby': 'per-week-label' }, weekBtns),
      hours),
    preview,
    h('small', { class: 'muted' }, `Claude writes the 20 parts of each test ahead of time and grades your Writing and Speaking. With background preparation on, the app keeps the next ${data.bank.ahead} tests ready.`),
    h('div', { class: 'row' }, createBtn, onCancel ? h('button', { type: 'button', class: 'ghost', onclick: onCancel }, 'Cancel') : null));
}

// ---------------- the plan ----------------

function sectionProgress(t) {
  return h('div', { class: 'row sec-progress' }, ORDER.map((s) => {
    const r = t.sections[s];
    return h('span', { class: `badge brand sec-${s}` },
      r.level != null ? `${SECTION[s]} · level ${r.label}` : `${SECTION[s]} ${r.submitted}/${r.parts}`);
  }));
}

function heroCard(data, ctx, setMode) {
  const next = data.tests.find((t) => t.n === data.next_test);
  const passed = data.days_left < 0;
  return h('div', { class: 'card hero stack' },
    h('div', { class: 'row spread' },
      h('h2', {}, next && !passed ? `Next: Test ${next.n} of ${data.total_tests}` : passed ? 'Your test date has passed' : 'All practice tests taken 🎉'),
      h('span', { class: `badge ${data.days_left <= 7 ? 'warn' : 'brand'}` }, daysLeftText(data.days_left))),
    bar(data.tests_done, data.total_tests, 'good'),
    h('small', { class: 'muted' }, `${data.tests_done} of ${data.total_tests} tests taken · your test is on ${fmtLongDay(data.test_date)}`),
    next && !passed ? [
      h('div', {}, h('strong', {}, `Planned for ${fmtDay(next.date)}`),
        next.overdue ? h('span', { class: 'muted' }, ' · behind schedule, but taking it now is fine') : null),
      sectionProgress(next),
      h('div', { class: 'row' }, startButton(next, ctx), h('a', { class: 'btn', href: `#/plan/test/${next.n}` }, 'See its parts')),
      h('small', { class: 'muted' }, 'Each part opens as soon as you submit the one before, like the real test (about 3 hours). You can stop between parts and continue later.'),
    ] : null,
    passed ? h('div', { class: 'row' }, h('button', { class: 'primary', onclick: () => setMode('setup') }, 'Plan for your next test')) : null);
}

function bankCard(data, refresh) {
  const b = data.bank;
  let state;
  if (!b.total) state = 'Nothing left to prepare.';
  else if (!b.autofill) state = 'Background preparation is off. Parts are written when you open them (10 seconds to 2 minutes each).';
  else if (b.ready === b.total) state = 'Everything is ready ✓';
  else if (b.current) state = `Preparing ${b.current}${b.message ? ` — ${b.message}` : ''}`;
  else if (b.paused_until) state = `Paused until about ${fmtClock(b.paused_until)}: ${b.pause_reason}`;
  else if (b.pause_reason) state = `Waiting: ${b.pause_reason}`;
  else state = 'Waiting for the next part…';

  async function toggle() {
    try {
      await api.post('/api/plan/autofill', { on: !b.autofill });
      refresh();
    } catch (e) { toast(e.message, 'error'); }
  }
  const which = b.tests.map((t) => `Test ${t.n}`).join(' and ');
  return h('div', { class: 'card stack' },
    h('div', { class: 'row spread' },
      h('h2', {}, 'Practice bank'),
      h('button', { class: b.autofill ? 'small' : 'small primary', onclick: toggle },
        b.autofill ? 'Pause background preparation' : `Keep the next ${b.ahead} tests ready`)),
    b.total ? h('div', { class: 'row spread' },
      h('span', {}, `${b.ready} of ${b.total} parts ready for ${which}`),
      h('small', { class: 'muted' }, b.tests.map((t) => `Test ${t.n}: ${t.ready}/${t.parts}`).join(' · '))) : null,
    b.total ? bar(b.ready, b.total, b.ready === b.total ? 'good' : '') : null,
    h('small', { class: 'muted' }, state),
    b.last_error && !b.paused_until ? h('small', { class: 'muted' }, `Last problem: ${b.last_error}`) : null,
    h('small', { class: 'muted' }, 'Preparation runs only while the app is open, one part at a time, in test order. With the Claude Code backend it uses your Claude plan\'s allowance and pauses automatically when you reach a usage limit.'));
}

function testCard(t, data, ctx) {
  const isNext = t.n === data.next_test;
  const badge = t.status === 'done' ? h('span', { class: 'badge good' }, 'Done ✓')
    : t.status === 'grading' ? h('span', { class: 'badge warn' }, 'Grading…')
      : isNext ? h('span', { class: 'badge brand' }, t.status === 'in_progress' ? 'In progress' : 'Up next')
        : t.overdue ? h('span', { class: 'badge' }, 'Date passed')
          : t.status === 'in_progress' ? h('span', { class: 'badge' }, 'In progress') : null;
  return h('div', { class: `card stack test-card${isNext ? ' next' : ''}${t.status === 'done' ? ' done' : ''}`, id: `test-${t.n}` },
    h('div', { class: 'row spread' },
      h('div', {}, h('h2', {}, `Test ${t.n}`), h('small', { class: 'muted' }, fmtDay(t.date))),
      badge),
    h('div', { class: 'test-secs' }, ORDER.map((s) => {
      const r = t.sections[s];
      const parts = r.parts;
      return h('div', { class: `test-sec sec-${s}` },
        h('span', { class: 'sec-label' }, SECTION[s]),
        h('span', { class: 'day-dots', title: `${r.submitted} of ${parts} taken` },
          Array.from({ length: parts }, (_, i) => h('i', { class: i < r.submitted ? 'on' : '' }))),
        r.level != null ? h('span', { class: `badge ${levelClass(r.level, data.target)}` }, `Level ${r.label}`)
          : h('small', { class: 'muted' }, r.submitted > r.graded ? 'grading…' : `${r.submitted}/${parts}`));
    })),
    h('div', { class: 'row' },
      isNext && t.status !== 'grading' ? startButton(t, ctx, 'small primary') : null,
      h('a', { class: 'btn small', href: `#/plan/test/${t.n}` }, t.submitted ? 'Results and parts' : 'See its parts')));
}

export async function planView(root, ctx) {
  const box = h('div', { class: 'stack' });
  root.append(box);
  let data;
  let mode = 'plan'; // or 'setup'
  let showAll = false;
  // Built once so a refresh doesn't re-enable a button whose request is still on its way.
  const extraCard = h('div', { class: 'card stack' },
    h('div', { class: 'row spread' }, h('h2', {}, 'Extra practice'),
      h('small', { class: 'muted' }, 'Outside the plan: your tests don\'t change')),
    h('div', { class: 'gen-grid' }, ORDER.map((s) => generateButton(s, ctx, { tile: true }))),
    h('small', { class: 'muted' }, 'Each button has Claude write one new task in that section, of the type you\'ve practised least, then opens it. You\'ll also find it on that section\'s page.'));

  async function refresh() {
    if (!ctx.active) return;
    data = await api.get('/api/plan');
    if (mode === 'plan' || !data.configured) render();
  }
  const setMode = (m) => { mode = m; render(); window.scrollTo(0, 0); };

  function render() {
    if (!data.configured || mode === 'setup') {
      setChildren(box,
        pageHead('Study plan', 'Full practice tests, scheduled from today until your CELPIP test.', 'plan'),
        setupCard(data, {
          onDone: (fresh) => { data = fresh; setMode('plan'); },
          onCancel: data.configured ? () => setMode('plan') : null,
        }));
      return;
    }
    const finished = data.tests.filter((t) => t.status === 'done' || t.status === 'grading');
    const open = data.tests.filter((t) => t.status === 'not_started' || t.status === 'in_progress');
    const shown = showAll ? data.tests : [...finished.slice(-1), ...open.slice(0, SHOW_AHEAD)];
    const hidden = data.tests.length - shown.length;
    setChildren(box,
      pageHead('Study plan', `${data.total_tests} full practice test${data.total_tests === 1 ? '' : 's'} before your CELPIP test on ${fmtLongDay(data.test_date)}, ${data.per_week} a week.`, 'plan'),
      heroCard(data, ctx, setMode),
      extraCard,
      bankCard(data, refresh),
      h('div', { class: 'section-title' }, h('h2', {}, 'Your tests'),
        h('small', { class: 'muted' }, 'Each test: 6 Listening parts, 4 Reading parts, 2 Writing tasks and 8 Speaking tasks')),
      h('div', { class: 'grid two' }, shown.map((t) => testCard(t, data, ctx))),
      h('div', { class: 'row' },
        hidden ? h('button', { class: 'ghost small', onclick: () => { showAll = true; render(); } }, `Show all ${data.tests.length} tests`) : null,
        h('button', { class: 'ghost small', onclick: () => setMode('setup') }, 'Change test date or tests a week')));
  }

  await refresh();
  const timer = setInterval(() => { refresh().catch(() => {}); }, 15000);
  ctx.onCleanup(() => clearInterval(timer));
}

// ---------------- one test ----------------

function resultCard(s, r, target) {
  let main;
  let note;
  if (r.level != null) {
    main = h('div', { class: `big-level ${levelClass(r.level, target)}` }, r.label);
    note = r.total != null ? `${r.correct} of ${r.total} correct · approximate level` : `Average of ${r.parts} tasks`;
  } else {
    main = h('div', { class: 'big-level muted' }, '—');
    note = r.submitted === 0 ? 'Not taken yet' : r.submitted < r.parts ? `${r.submitted} of ${r.parts} taken`
      : `Claude is grading: ${r.graded} of ${r.parts} done`;
  }
  return h('div', { class: `card stack result-card sec-${s}` },
    h('div', { class: 'card-head' }, iconChip(s), h('h3', {}, SECTION[s])), main, h('small', { class: 'muted' }, note));
}

function partRow(item, ctx, target) {
  let status;
  let actions = [];
  if (item.done) {
    status = h('span', { class: `badge ${levelClass(item.level, target)}` },
      item.total != null ? `${item.correct}/${item.total}` : `Level ${item.level}`);
    actions = [h('a', { class: 'btn small', href: `#/attempt/${item.attempt_id}` }, 'Review')];
  } else if (item.submitted) {
    status = h('span', { class: 'badge warn' }, 'Grading…');
    actions = [h('a', { class: 'btn small ghost', href: `#/attempt/${item.attempt_id}` }, 'View')];
  } else if (item.task_status === 'ready') {
    status = h('span', { class: 'badge brand' }, 'Ready');
    actions = [h('button', { class: 'small', onclick: () => openPlanItem(item, ctx) }, 'Do this part only')];
  } else if (item.task_status === 'generating') {
    status = h('span', { class: 'badge' }, 'Preparing…');
  } else {
    status = h('span', { class: 'badge' }, 'Not prepared');
    actions = [h('button', { class: 'small', onclick: () => openPlanItem(item, ctx) }, 'Prepare now')];
  }
  return h('div', { class: `plan-item sec-${item.section}` },
    h('div', { class: 'meta' }, h('span', {}, item.name),
      item.title && item.task_status === 'ready' ? h('small', { class: 'muted' }, item.title) : null),
    h('div', { class: 'row' }, status, ...actions));
}

export async function planTestView(root, ctx, n) {
  const box = h('div', { class: 'stack' });
  root.append(box);

  function render(t) {
    const title = t.status === 'done' ? 'Your results'
      : t.status === 'grading' ? 'Claude is grading your Writing and Speaking…'
        : t.status === 'in_progress' ? `${t.submitted} of ${t.parts} parts taken` : 'Not started yet';
    setChildren(box,
      h('a', { href: '#/plan' }, '← Study plan'),
      pageHead(`Test ${t.n} of ${t.total_tests}`, `Planned for ${fmtLongDay(t.date)}. All four sections in official order: ${t.parts} parts, about 3 hours.`, 'plan'),
      h('div', { class: 'card hero stack' },
        h('div', { class: 'row spread' }, h('h2', {}, title), h('small', { class: 'muted' }, `${t.graded} of ${t.parts} scored`)),
        bar(t.submitted, t.parts, 'good'),
        t.submitted < t.parts ? [
          h('div', { class: 'row' }, startButton(t, ctx)),
          h('small', { class: 'muted' }, 'Each part opens as soon as you submit the one before, like the real test. Scores show here at the end, not between parts. You can stop between parts and continue later.'),
        ] : null),
      h('div', { class: 'grid four' }, ORDER.map((s) => resultCard(s, t.sections[s], t.target))),
      ORDER.map((s) => h('div', { class: `card stack sec-${s}` },
        h('div', { class: 'card-head' }, iconChip(s), h('h2', {}, SECTION[s])),
        t.items.filter((i) => i.section === s).map((i) => partRow(i, ctx, t.target)))));
  }

  render(await api.get(`/api/plan/tests/${n}`));
  const timer = setInterval(async () => {
    if (!ctx.active) return;
    try { render(await api.get(`/api/plan/tests/${n}`)); } catch { /* try again next time */ }
  }, 10000);
  ctx.onCleanup(() => clearInterval(timer));
}
