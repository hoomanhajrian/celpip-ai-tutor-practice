// Taking a full practice test from the study plan: each part opens straight after the one before,
// like the real test, and scores wait on the test's page. The test being taken is kept in
// sessionStorage, so it ends when the tab closes.
import { api, currentProfile, pollJob } from './api.js';
import { h, overlay, toast } from './dom.js';

const KEY = () => `celpip-test-run-${currentProfile()?.id}`; // test numbers are per profile
export const SECTION_NAMES = { listening: 'Listening', reading: 'Reading', writing: 'Writing', speaking: 'Speaking' };

export const testRun = {
  get() { const n = Number(sessionStorage.getItem(KEY())); return n > 0 ? n : null; },
  set(n) { sessionStorage.setItem(KEY(), String(n)); },
  clear() { sessionStorage.removeItem(KEY()); },
};

async function waitForTask(taskId, ov, ctx) {
  ov.update('The background preparation is writing this part right now…', 0.5);
  while (ctx.active) {
    const t = await api.get(`/api/tasks/${taskId}`);
    if (t.status === 'ready') return;
    if (t.status === 'failed') throw new Error(`This part couldn't be written: ${t.error}`);
    await new Promise((r) => setTimeout(r, 2000));
  }
}

// Open one part of the plan, writing it first if it isn't ready yet.
export async function openPlanItem(item, ctx) {
  if (item.task_status === 'ready') { location.hash = `#/task/${item.task_id}`; return; }
  let out;
  try {
    out = await api.post(`/api/plan/items/${item.id}/prepare`);
  } catch (e) { toast(e.message, 'error'); return; }
  if (!out.job_id && !out.busy) { location.hash = `#/task/${out.task_id}`; return; }
  const ov = overlay(`Preparing ${SECTION_NAMES[item.section]}`, 'Starting…', item.name);
  try {
    if (out.job_id) await pollJob(out.job_id, (j) => ov.update(j.message, j.progress), () => ctx.active);
    else await waitForTask(out.task_id, ov, ctx);
    ov.close();
    if (ctx.active) location.hash = `#/task/${out.task_id}`;
  } catch (e) {
    ov.close();
    toast(e.message, 'error');
  }
}

// Start or continue test n at its first part not taken yet. A test that hasn't started is written in full
// first (on the test's page, with its progress), so it then runs without waiting, like the real one;
// { now: true } starts anyway, and the rest is written ahead of you.
export async function startTest(n, ctx, { now = false } = {}) {
  try {
    const test = await api.get(`/api/plan/tests/${n}`);
    const next = test.items.find((i) => !i.submitted);
    if (!next) { location.hash = `#/plan/test/${n}`; return; }
    if (test.ready < test.parts) {
      await api.post(`/api/plan/tests/${n}/prepare`); // keeps writing the remaining parts in the background
      if (!now && test.submitted === 0) {
        if (location.hash !== `#/plan/test/${n}`) location.hash = `#/plan/test/${n}`;
        else window.dispatchEvent(new HashChangeEvent('hashchange'));
        return;
      }
    }
    testRun.set(n);
    await openPlanItem(next, ctx);
  } catch (e) { toast(e.message, 'error'); }
}

// If this task is a part of the test being taken, returns { n, index, test }.
export async function partOfRun(taskId) {
  const n = testRun.get();
  if (!n) return null;
  try {
    const test = await api.get(`/api/plan/tests/${n}`);
    const index = test.items.findIndex((i) => i.task_id === taskId);
    return index < 0 ? null : { n, index, test };
  } catch { return null; }
}

// After a part is submitted during a test: open the next part, or the test's page when all are done.
export async function nextPart(run, ctx) {
  try {
    const test = await api.get(`/api/plan/tests/${run.n}`);
    const next = test.items.find((i) => !i.submitted);
    if (!next) {
      testRun.clear();
      toast(`Test ${run.n} finished! Your score report appears as soon as your Writing and Speaking are graded.`, 'ok');
      location.hash = `#/plan/test/${run.n}`;
      return;
    }
    const prev = test.items[run.index];
    if (prev && prev.section !== next.section) toast(`${SECTION_NAMES[prev.section]} done. Next: ${SECTION_NAMES[next.section]}.`, 'ok');
    await openPlanItem(next, ctx);
  } catch (e) {
    toast(e.message, 'error');
    location.hash = `#/plan/test/${run.n}`;
  }
}

// A strip above a part taken in test mode: where you are in the test, and a way out.
export function runBanner(run) {
  const item = run.test.items[run.index];
  const el = h('div', { class: `run-banner sec-${item.section}` },
    h('span', { class: 'sec-label' }, SECTION_NAMES[item.section]),
    h('span', {}, h('strong', {}, `Full test ${run.n}`), ` · part ${run.index + 1} of ${run.test.items.length}`),
    h('small', { class: 'muted' }, 'The next part opens when you submit. Scores wait until the end.'),
    h('button', {
      class: 'ghost small',
      onclick: () => {
        testRun.clear();
        el.remove();
        toast('Test mode is off. This part shows its own results when you submit. Continue the test any time from the plan.');
      },
    }, 'Leave test mode'));
  return el;
}
