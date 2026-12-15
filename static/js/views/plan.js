import { api, pollJob } from '../api.js';
import { bar, confirmDialog, h, levelClass, overlay, setChildren, toast } from '../dom.js';
import { pageHead } from '../icons.js';

const SECTION = { listening: 'Listening', reading: 'Reading', writing: 'Writing', speaking: 'Speaking' };
const fmtClock = (iso) => new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

async function openItem(item, ctx, refresh) {
  if (item.task_status === 'ready') { location.hash = `#/task/${item.task_id}`; return; }
  const out = await api.post(`/api/plan/items/${item.id}/prepare`);
  if (!out.job_id) {
    if (out.busy) toast('This task is already being prepared. It will be ready in a minute or two.');
    else location.hash = `#/task/${out.task_id}`;
    refresh();
    return;
  }
  const ov = overlay(`Preparing ${item.name}`, 'Starting…');
  try {
    await pollJob(out.job_id, (j) => ov.update(j.message, j.progress), () => ctx.active);
    ov.close();
    if (ctx.active) location.hash = `#/task/${out.task_id}`;
  } catch (e) {
    ov.close();
    toast(e.message, 'error');
    refresh();
  }
}

function itemRow(item, ctx, refresh) {
  let status;
  let actions;
  if (item.done) {
    status = h('span', { class: `badge ${levelClass(item.level)}` }, item.level != null ? `Done · ${item.level}` : 'Done');
    actions = [h('a', { class: 'btn small', href: `#/attempt/${item.attempt_id}` }, 'Review'),
      h('a', { class: 'btn small ghost', href: `#/task/${item.task_id}` }, 'Redo')];
  } else if (item.task_status === 'ready') {
    status = h('span', { class: 'badge brand' }, 'Ready');
    actions = [h('button', { class: 'small primary', onclick: () => openItem(item, ctx, refresh) }, 'Start')];
  } else if (item.task_status === 'generating') {
    status = h('span', { class: 'badge' }, 'Preparing…');
    actions = [];
  } else {
    status = h('span', { class: 'badge' }, 'Not prepared');
    actions = [h('button', { class: 'small', onclick: () => openItem(item, ctx, refresh) }, 'Prepare now')];
  }
  return h('div', { class: `plan-item sec-${item.section}` },
    h('div', { class: 'meta' }, h('small', { class: 'sec-label' }, SECTION[item.section]), h('span', {}, item.name),
      item.title && item.task_status === 'ready' ? h('small', { class: 'muted' }, item.title) : null),
    h('div', { class: 'row' }, status, ...actions));
}

function bankCard(data, refresh) {
  const b = data.bank;
  let state;
  if (!b.autofill) state = 'Background preparation is off. Tasks are prepared when you click them (takes 10 seconds to 2 minutes).';
  else if (b.ready === b.total) state = 'Everything is ready ✓';
  else if (b.current) state = `Preparing ${b.current}${b.message ? ` — ${b.message}` : ''}`;
  else if (b.paused_until) state = `Paused until about ${fmtClock(b.paused_until)}: ${b.pause_reason}`;
  else if (b.pause_reason) state = `Waiting: ${b.pause_reason}`;
  else state = 'Waiting for the next task…';

  async function toggle() {
    try {
      await api.post('/api/plan/autofill', { on: !b.autofill });
      refresh();
    } catch (e) { toast(e.message, 'error'); }
  }
  return h('div', { class: 'card stack' },
    h('div', { class: 'row spread' },
      h('h2', {}, 'Practice bank'),
      h('button', { class: b.autofill ? 'small' : 'small primary', onclick: toggle },
        b.autofill ? 'Pause background preparation' : 'Prepare the whole month in the background')),
    h('div', { class: 'row spread' },
      h('span', {}, `${b.ready} of ${b.total} practice tasks ready`),
      h('small', { class: 'muted' }, b.days_ready_ahead ? `${b.days_ready_ahead} day${b.days_ready_ahead === 1 ? '' : 's'} fully ready from your next day` : '')),
    bar(b.ready, b.total, b.ready === b.total ? 'good' : ''),
    h('small', { class: 'muted' }, state),
    b.last_error && !b.paused_until ? h('small', { class: 'muted' }, `Last problem: ${b.last_error}`) : null,
    h('small', { class: 'muted' }, 'Preparation runs only while the app is open, one task at a time, in day order. With the Claude Code backend it uses your Claude plan\'s allowance and pauses automatically when you reach a usage limit.'));
}

function dayCard(day, data, ctx, refresh) {
  const isNext = day.day === data.next_day;
  const doneCount = day.items.filter((i) => i.done).length;
  return h('div', { class: `card stack plan-day${isNext ? ' next' : ''}${day.done ? ' done' : ''}`, id: `day-${day.day}` },
    h('div', { class: 'row spread' },
      h('h2', {}, `Day ${day.day}`),
      h('div', { class: 'row' },
        h('span', { class: 'day-dots', title: `${doneCount} of 5 done` }, day.items.map((i) => h('i', { class: i.done ? 'on' : '' }))),
        isNext ? h('span', { class: 'badge brand' }, 'Up next') : day.done ? h('span', { class: 'badge good' }, 'Complete ✓')
          : h('small', { class: 'muted' }, `${doneCount}/5 done`))),
    day.items.map((it) => itemRow(it, ctx, refresh)));
}

export async function planView(root, ctx) {
  const box = h('div', { class: 'stack' });
  root.append(box);
  let data;
  let showAll = false;
  let firstRender = true;

  async function refresh() {
    if (!ctx.active) return;
    data = await api.get('/api/plan');
    render();
  }

  function render() {
    const next = data.next_day;
    const days = data.days.filter((d) => showAll || !d.done || d.day >= (next || 31) - 1);
    const hidden = data.days.length - days.length;
    setChildren(box,
      pageHead('30-day plan', 'Each day: one Listening part, one Reading part, one Writing task and two Speaking tasks, in official test order (about 75 minutes). Over the month you practise every part and task type several times.', 'plan'),
      h('div', { class: 'card hero stack' },
        h('div', { class: 'row spread' },
          h('h2', {}, next ? `Next: Day ${next}` : 'Plan complete 🎉'),
          h('small', { class: 'muted' }, `${data.days_done} of 30 days complete`)),
        bar(data.days_done, 30, 'good'),
        next ? h('a', { class: 'btn primary', href: `#/plan`, onclick: (e) => { e.preventDefault(); document.getElementById(`day-${next}`)?.scrollIntoView({ behavior: 'smooth' }); } }, `Go to Day ${next}`) : null),
      bankCard(data, refresh),
      hidden ? h('button', { class: 'ghost small', onclick: () => { showAll = true; render(); } }, `Show ${hidden} completed day${hidden === 1 ? '' : 's'}`) : null,
      h('div', { class: 'grid two' }, days.map((d) => dayCard(d, data, ctx, refresh))),
      h('div', { class: 'row' }, h('button', {
        class: 'ghost small',
        onclick: async () => {
          const ok = await confirmDialog('Start a new 30-day plan?', 'Your current plan\'s progress is cleared. Your attempts and scores stay in History.',
            [{ label: 'Cancel', value: false }, { label: 'Start new plan', value: true, class: 'danger' }]);
          if (ok) { data = await api.post('/api/plan/reset'); render(); }
        },
      }, 'Start a new 30-day plan')));
    if (firstRender && next && next > 2) {
      firstRender = false;
      document.getElementById(`day-${next}`)?.scrollIntoView();
    }
  }

  await refresh();
  const timer = setInterval(() => { refresh().catch(() => {}); }, 15000);
  ctx.onCleanup(() => clearInterval(timer));
}
