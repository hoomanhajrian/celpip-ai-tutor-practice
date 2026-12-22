import { api, currentProfile, setProfile, specs } from './api.js';
import { confirmDialog, h, toast } from './dom.js';
import { dashboardView } from './views/dashboard.js';
import { historyView } from './views/history.js';
import { listeningExam, listeningResult } from './views/listening.js';
import { mistakesView } from './views/mistakes.js';
import { planTestView, planView } from './views/plan.js';
import { manageProfilesView, profileMenu, profilesView } from './views/profiles.js';
import { readingExam, readingResult } from './views/reading.js';
import { guideView } from './views/guide.js';
import { gradedResult } from './views/result.js';
import { sectionView } from './views/section.js';
import { settingsView } from './views/settings.js';
import { speakingExam } from './views/speaking.js';
import { writingExam } from './views/writing.js';
import { partOfRun, runBanner } from './testrun.js';
import { audioQuickButton } from './views/audiosettings.js';

async function taskView(root, ctx, id) {
  const [task, s] = await Promise.all([api.get(`/api/tasks/${id}`), specs()]);
  if (task.status !== 'ready') throw new Error(task.status === 'failed' ? `This task failed to generate: ${task.error}` : 'This task is still being generated.');
  const spec = s[task.section][task.kind];
  ctx.setNav(task.section);
  const run = await partOfRun(task.id);
  if (run) root.append(runBanner(run));
  // Quick audio settings where audio matters: speakers and volume for Listening, the microphone too for Speaking.
  if (task.section === 'listening' || task.section === 'speaking') root.append(h('div', { class: 'task-tools' }, audioQuickButton(task.section)));
  const views = { writing: writingExam, speaking: speakingExam, reading: readingExam, listening: listeningExam };
  return views[task.section](root, ctx, task, spec);
}

async function attemptView(root, ctx, id) {
  const [attempt, s] = await Promise.all([api.get(`/api/attempts/${id}`), specs()]);
  ctx.setNav(attempt.section);
  const spec = s[attempt.section][attempt.kind];
  if (attempt.section === 'reading') return readingResult(root, ctx, attempt, spec);
  if (attempt.section === 'listening') return listeningResult(root, ctx, attempt, spec);
  return gradedResult(root, ctx, attempt, spec);
}

const ROUTES = [
  [/^\/profiles$/, null, (root, ctx) => { setNav(null); return profilesView(root, ctx, showProfile); }],
  [/^\/profiles\/(manage|new)$/, null, (root, ctx, which) => { setNav(null); return manageProfilesView(root, ctx, showProfile, which === 'new'); }],
  [/^\/?$/, 'dashboard', (root, ctx) => dashboardView(root, ctx)],
  [/^\/(writing|speaking|reading|listening)$/, null, (root, ctx, section) => { ctx.setNav(section); return sectionView(root, ctx, section); }],
  [/^\/task\/(\d+)$/, null, taskView],
  [/^\/attempt\/(\d+)$/, null, attemptView],
  [/^\/plan$/, 'plan', (root, ctx) => planView(root, ctx)],
  [/^\/plan\/test\/(\d+)$/, 'plan', (root, ctx, n) => planTestView(root, ctx, Number(n))],
  [/^\/guide(?:\/(\w+))?(?:\/(\d+|template))?$/, 'guide', (root, ctx, kind, extra) =>
    guideView(root, ctx, kind || 'w1', /^\d+$/.test(extra || '') ? extra : null, extra === 'template' ? 'template' : null)],
  [/^\/mistakes$/, 'mistakes', (root, ctx) => mistakesView(root, ctx)],
  [/^\/history$/, 'history', (root, ctx) => historyView(root, ctx)],
  [/^\/settings$/, 'settings', (root, ctx) => settingsView(root, ctx)],
];

let cleanups = [];

const SECTIONS = ['listening', 'reading', 'writing', 'speaking'];

function setNav(route) {
  document.querySelectorAll('#nav a').forEach((a) => a.classList.toggle('active', a.dataset.route === route));
  // Section pages, exams and results take the section's accent colour.
  document.getElementById('view').className = SECTIONS.includes(route) ? `sec-${route}` : '';
}

// The top bar's profile menu, and the page layout without one (only the profile pages).
function showProfile(p) {
  document.getElementById('profile-slot').replaceChildren(...(p ? [profileMenu(p, showProfile)] : []));
  document.body.classList.toggle('no-profile', !p);
}

async function render() {
  const wanted = (location.hash || '#/').slice(1);
  if (!currentProfile() && !/^\/profiles(\/(manage|new))?$/.test(wanted)) {
    location.replace('#/profiles'); // the first page: choose or create a profile
    return;
  }
  cleanups.forEach((fn) => { try { fn(); } catch { /* ignore */ } });
  cleanups = [];
  window.onbeforeunload = null;
  document.querySelectorAll('.overlay').forEach((el) => el.remove());
  const root = document.getElementById('view');
  root.replaceChildren();
  root.className = '';
  const path = (location.hash || '#/').slice(1);
  const ctx = { active: true, onCleanup: (fn) => cleanups.push(fn), setNav };
  cleanups.push(() => { ctx.active = false; });
  for (const [re, nav, fn] of ROUTES) {
    const m = path.match(re);
    if (!m) continue;
    if (nav) setNav(nav);
    try {
      await fn(root, ctx, ...m.slice(1));
    } catch (e) {
      console.error(e);
      root.replaceChildren(h('div', { class: 'card bad stack' }, h('h2', {}, 'Something went wrong'), h('p', {}, e.message),
        h('a', { class: 'btn', href: '#/' }, 'Back to dashboard')));
    }
    window.scrollTo(0, 0);
    return;
  }
  root.replaceChildren(h('div', { class: 'empty' }, 'Page not found. ', h('a', { href: '#/' }, 'Go to the dashboard')));
}

let switchedNotice = false;
window.addEventListener('celpip:profile', async (e) => {
  if (e.detail === 'no_profile') { // the profile was deleted, or none chosen yet
    setProfile(null);
    showProfile(null);
    location.hash = '#/profiles';
  } else if (e.detail === 'profile_changed' && !switchedNotice) {
    switchedNotice = true;
    await confirmDialog('Profile switched', 'Someone switched to another profile in a different tab or window. Reload to continue as that profile.',
      [{ label: 'Reload', value: true, class: 'primary' }]);
    location.reload();
  }
});

async function boot() {
  try {
    const { profiles, current } = await api.get('/api/profiles');
    const p = profiles.find((x) => x.id === current) || null;
    setProfile(p);
    showProfile(p);
  } catch (e) { toast(e.message, 'error'); }
  window.addEventListener('hashchange', render);
  window.addEventListener('unhandledrejection', (e) => toast(e.reason?.message || String(e.reason), 'error'));
  render();
}
boot();
