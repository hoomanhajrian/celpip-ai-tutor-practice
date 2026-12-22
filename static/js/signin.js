// "Sign in with Claude / Google": the official CLI's own browser sign-in, for this profile, started from the
// app. The sign-in page opens in a new tab; the person signs in there with their own account, and the CLI
// saves the login itself. The app never sees a password, code or token.
import { api } from './api.js';
import { confirmDialog, h, setChildren, toast } from './dom.js';

const LABEL = { claude_code: 'Sign in with Claude', antigravity: 'Sign in with Google' };
const ACCOUNT = { claude_code: 'Claude', antigravity: 'Google' };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const rerender = () => window.dispatchEvent(new HashChangeEvent('hashchange'));

// health: /api/health. Shown where this profile's Claude Code or Antigravity isn't signed in (or is signed
// in with an account another profile uses).
export function signInPanel(kind, health) {
  const box = h('div', { class: 'stack signin' });
  const me = health.profile;
  let tab = null;

  const moveHereButton = () => (!me.computer_login && (health.computer_profile || health.computer_login_free)
    ? h('button', { class: 'ghost small', onclick: moveHere }, 'This is me: use this computer\'s sign-ins here') : null);

  async function moveHere() {
    const ok = await confirmDialog(`Use this computer's sign-ins in ${me.name}?`,
      health.computer_profile
        ? `${health.computer_profile} uses this computer's Claude and Google sign-ins now. Only do this if they're yours: ${me.name} then uses them, and ${health.computer_profile} needs its own sign-in.`
        : `No profile uses this computer's Claude and Google sign-ins (the ones set up with claude and agy in a terminal). Only use them in ${me.name} if they're yours.`,
      [{ label: 'Cancel', value: false }, { label: 'Use them here', value: true, class: 'primary' }]);
    if (!ok) return;
    try {
      await api.patch(`/api/profiles/${me.id}`, { computer_login: true });
      toast(`${me.name} now uses this computer's sign-ins.`, 'ok');
      rerender();
    } catch (e) { toast(e.message, 'error'); }
  }

  function idle(message, shared) {
    setChildren(box,
      message ? h('small', { class: 'muted' }, message) : null,
      h('div', { class: 'row' },
        shared
          ? h('button', { class: 'small', onclick: signOut }, `Sign out of that ${ACCOUNT[kind]} account`)
          : h('button', { class: 'primary small', onclick: begin }, LABEL[kind]),
        moveHereButton()));
  }

  function waiting(s) {
    setChildren(box,
      h('p', {}, h('strong', {}, 'Finish signing in in the new browser tab. '),
        `Sign in with your own ${ACCOUNT[kind]} account. If the page shows someone else's account, choose another account there.`),
      s.url
        ? h('small', { class: 'muted' }, 'No tab opened? ', h('a', { href: s.url, target: '_blank', rel: 'noopener noreferrer' }, 'Open the sign-in page'), '.')
        : h('small', { class: 'muted' }, 'Opening the sign-in page… If nothing opens, run this in a terminal instead: ', h('code', {}, s.terminal_command)),
      h('div', { class: 'row' }, h('button', { class: 'ghost small', onclick: cancel }, 'Cancel')));
  }

  async function begin() {
    // Opened during the click, so the browser allows it; it moves to the sign-in page once the CLI is ready.
    tab = window.open('', '_blank');
    let s;
    try {
      s = await api.post(`/api/signin/${kind}`);
    } catch (e) {
      tab?.close();
      toast(e.message, 'error');
      return;
    }
    waiting(s);
    for (let i = 0; i < 40 && s.state === 'waiting' && !s.url; i++) {
      await sleep(500);
      s = await api.get(`/api/signin/${kind}`);
    }
    if (tab) {
      if (s.state === 'waiting' && s.url) {
        tab.opener = null;
        tab.location.href = s.url;
      } else tab.close();
    }
    follow(s);
  }

  async function follow(s) {
    while (s.state === 'waiting') {
      if (!box.isConnected) return; // left the page; the sign-in goes on and is picked up next time
      waiting(s);
      await sleep(1500);
      try { s = await api.get(`/api/signin/${kind}`); } catch { return; }
    }
    if (s.state === 'done') {
      toast(`Signed in with your ${ACCOUNT[kind]} account ✓`, 'ok');
      rerender();
    } else if (s.state === 'failed') {
      idle(s.message, s.shared_account);
    } else idle();
  }

  async function cancel() {
    try { idle(); await api.del(`/api/signin/${kind}`); } catch (e) { toast(e.message, 'error'); }
  }

  async function signOut() {
    try {
      await api.post(`/api/signin/${kind}/signout`);
      toast(`Signed out. Now sign in with your own ${ACCOUNT[kind]} account.`);
      idle();
    } catch (e) { toast(e.message, 'error'); }
  }

  const status = kind === 'claude_code' ? health.claude_code : health.antigravity;
  idle(null, !!status?.shared_account);
  // A sign-in started earlier (for example before leaving this page) is still going: follow it.
  api.get(`/api/signin/${kind}`).then((s) => { if (s.state === 'waiting') follow(s); }).catch(() => {});
  return box;
}

// Whether this profile needs the sign-in panel for its chosen backend.
export function needsSignIn(health) {
  if (health.claude_backend === 'claude_code') {
    const cc = health.claude_code;
    return cc && cc.found && cc.version_ok && (!cc.logged_in || cc.shared_account) ? 'claude_code' : null;
  }
  if (health.claude_backend === 'antigravity') {
    const ag = health.antigravity;
    return ag && ag.allowed !== false && ag.found && (!ag.logged_in || ag.shared_account) ? 'antigravity' : null;
  }
  return null;
}
