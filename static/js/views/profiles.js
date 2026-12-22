// Profiles: "Who's practising?" (choose or add a profile), Manage profiles (add, edit, delete),
// and the profile menu in the top bar.
import { api, currentProfile, setProfile } from '../api.js';
import { confirmDialog, h, setChildren, toast } from '../dom.js';
import { icon, pageHead } from '../icons.js';

const COLOR_NAMES = { violet: 'Violet', teal: 'Teal', orange: 'Orange', pink: 'Pink', blue: 'Blue', green: 'Green', amber: 'Amber', slate: 'Slate' };

export function avatar(p, cls = '') {
  return h('span', { class: `avatar av-${p.color || 'slate'} ${cls}`, 'aria-hidden': 'true' }, (p.name || '?').trim()[0]?.toUpperCase() || '?');
}

const fmtDate = (iso) => new Date(iso.length === 10 ? `${iso}T12:00:00` : iso).toLocaleDateString([], { month: 'short', day: 'numeric' });

function profileLine(p) {
  const bits = [];
  if (p.test_date) bits.push(`Test on ${fmtDate(p.test_date)}`);
  bits.push(p.attempts ? `${p.attempts} answer${p.attempts === 1 ? '' : 's'}` : 'New');
  if (p.last_practice) bits.push(`last practised ${fmtDate(p.last_practice)}`);
  return bits.join(' · ');
}

// Choose a profile and remember it in this tab. onChange updates the top bar.
export async function chooseProfile(id, onChange) {
  const { profile } = await api.post(`/api/profiles/${id}/select`);
  setProfile(profile);
  onChange(profile);
  return profile;
}

// Show the dashboard, also when it is already the current page (after switching profiles).
function goHome() {
  if ((location.hash || '#/') === '#/') window.dispatchEvent(new HashChangeEvent('hashchange'));
  else location.hash = '#/';
}

// After the list changed: keep the top bar in step with the profile this tab uses.
function syncCurrent(data, onChange) {
  const me = currentProfile();
  if (!me) return;
  const fresh = data.profiles.find((p) => p.id === me.id);
  if (!fresh) { setProfile(null); onChange(null); return; }
  if (fresh.name !== me.name || fresh.color !== me.color || fresh.computer_login !== me.computer_login) {
    setProfile(fresh);
    onChange(fresh);
  }
}

function addProfileForm(data, onChange, onCancel) {
  const name = h('input', { type: 'text', id: 'new-profile-name', maxlength: '40', required: true, placeholder: 'Your name', autocomplete: 'off' });
  const first = !data.profiles.length;
  const computer = h('input', { type: 'checkbox', id: 'new-profile-computer', checked: first });
  setTimeout(() => name.focus(), 0);
  return h('form', {
    class: 'card stack add-profile',
    onsubmit: async (e) => {
      e.preventDefault();
      try {
        const useComputer = !data.computer_login_taken && computer.checked;
        const { profile } = await api.post('/api/profiles', { name: name.value, computer_login: useComputer });
        setProfile(profile);
        onChange(profile);
        if (profile.computer_login) {
          toast(`Welcome, ${profile.name}!`, 'ok');
          goHome();
        } else {
          toast(`Welcome, ${profile.name}! Connect your own Claude account here before you start.`, 'ok');
          location.hash = '#/settings';
        }
      } catch (err) { toast(err.message, 'error'); }
    },
  },
  h('h2', {}, first ? 'Create your profile' : 'Add a profile'),
  h('label', { class: 'field', for: 'new-profile-name' }, 'Name', name),
  data.computer_login_taken ? h('small', { class: 'muted' },
    'The new profile connects its own Claude or Google account (in Settings, after you create it). It never uses another profile\'s account.')
    : h('label', { class: 'check', for: 'new-profile-computer' }, computer,
      h('span', {}, h('strong', {}, 'Use the Claude and Google sign-ins already set up on this computer'), h('br'),
        h('small', { class: 'muted' }, 'Only for the person who set it up. Everyone else leaves this off and connects their own Claude or Google account in Settings.'))),
  h('div', { class: 'row' },
    h('button', { class: 'primary', type: 'submit' }, 'Create profile'),
    onCancel ? h('button', { class: 'ghost', type: 'button', onclick: onCancel }, 'Cancel') : null));
}

const privacyNote = () => h('small', { class: 'muted' },
  'Profiles keep practice apart, but they aren\'t locked: anyone who uses this computer can open any profile. For private data, give each person their own account on the computer.');

// The first page: choose who is practising, or add a profile.
export async function profilesView(root, ctx, onChange) {
  const box = h('div', { class: 'stack profiles-page' });
  root.append(box);
  let data;
  let adding = false;

  async function pick(p) {
    try {
      await chooseProfile(p.id, onChange);
      goHome();
    } catch (e) { toast(e.message, 'error'); }
  }

  function tile(p) {
    const isCurrent = data.current === p.id;
    return h('button', { class: `profile-tile${isCurrent ? ' current' : ''}`, onclick: () => pick(p) },
      avatar(p, 'big'), h('strong', {}, p.name), h('small', { class: 'muted' }, profileLine(p)),
      isCurrent ? h('span', { class: 'badge brand' }, 'In use in this browser') : null);
  }

  function render() {
    const has = data.profiles.length > 0;
    const tiles = data.profiles.map(tile);
    if (has) {
      tiles.push(h('button', { class: 'profile-tile add', onclick: () => { adding = true; render(); } },
        h('span', { class: 'avatar big add', 'aria-hidden': 'true' }, '+'), h('strong', {}, 'Add a profile')));
    }
    setChildren(box,
      pageHead(has ? 'Who\'s practising?' : 'Welcome', has
        ? 'Choose your profile. Each person has their own progress, study plan, settings and Claude account.'
        : 'Create a profile to start. Each person who practises on this computer can have their own.', null,
      ...(has ? [h('a', { class: 'btn', href: '#/profiles/manage' }, icon('users'), 'Manage profiles')] : [])),
      adding || !has ? addProfileForm(data, onChange, has ? () => { adding = false; render(); } : null) : null,
      has ? h('div', { class: 'profile-grid' }, tiles) : null,
      privacyNote());
  }

  data = await api.get('/api/profiles');
  syncCurrent(data, onChange);
  render();
}

// Manage profiles: add, edit (name, colour, Claude sign-in) and delete.
export async function manageProfilesView(root, ctx, onChange, startAdding = false) {
  const box = h('div', { class: 'stack profiles-page' });
  root.append(box);
  let data;
  let adding = startAdding;
  let editing = null;

  async function refresh() {
    data = await api.get('/api/profiles');
    syncCurrent(data, onChange);
    render();
  }

  async function remove(p) {
    let antProfile = null;
    try { ({ ant_profile: antProfile } = await api.get(`/api/profiles/${p.id}/removal`)); } catch { /* still offer to delete */ }
    const ok = await confirmDialog(`Delete ${p.name}?`,
      `This deletes all of ${p.name}'s practice: answers, scores, recordings, study plan and settings${p.computer_login ? '' : ', and the Claude Code and Antigravity sign-ins kept for this profile'}. It can't be undone.`
        + (antProfile ? ` Their Claude API sign-in is kept by the ant tool, outside the app. To remove it too, run "ant --profile ${antProfile} auth logout" in a terminal.` : ''),
      [{ label: 'Cancel', value: false }, { label: `Delete ${p.name}`, value: true, class: 'danger' }]);
    if (!ok) return;
    try {
      await api.del(`/api/profiles/${p.id}`);
      toast(`${p.name} was deleted.`);
      if (editing === p.id) editing = null;
      await refresh();
      if (!currentProfile()) location.hash = '#/profiles'; // this tab's profile is gone: choose another
    } catch (e) { toast(e.message, 'error'); }
  }

  async function switchTo(p) {
    try {
      await chooseProfile(p.id, onChange);
      toast(`Now practising as ${p.name}.`, 'ok');
      goHome();
    } catch (e) { toast(e.message, 'error'); }
  }

  function editForm(p) {
    const name = h('input', { type: 'text', value: p.name, maxlength: '40', required: true, id: `edit-name-${p.id}` });
    const swatches = data.colors.map((c) => h('input', {
      type: 'radio', name: `color-${p.id}`, value: c, class: `swatch av-${c}`, checked: c === p.color,
      'aria-label': COLOR_NAMES[c] || c, title: COLOR_NAMES[c] || c,
    }));
    const holder = data.profiles.find((x) => x.computer_login && x.id !== p.id);
    const computer = h('input', { type: 'checkbox', id: `edit-computer-${p.id}`, checked: !!p.computer_login });
    setTimeout(() => name.select(), 0);
    return h('form', {
      class: 'stack edit-profile',
      onsubmit: async (e) => {
        e.preventDefault();
        const body = { name: name.value, color: swatches.find((s) => s.checked)?.value || p.color };
        if (computer.checked !== !!p.computer_login) {
          body.computer_login = computer.checked;
          if (computer.checked && holder) {
            const ok = await confirmDialog(`Move this computer's Claude and Google sign-ins to ${body.name.trim() || p.name}?`,
              `${holder.name} stops using them and needs to connect their own Claude or Google account in Settings. Only do this if the sign-ins are yours.`,
              [{ label: 'Cancel', value: false }, { label: 'Move it', value: true, class: 'primary' }]);
            if (!ok) return;
          }
        }
        try {
          await api.patch(`/api/profiles/${p.id}`, body);
          editing = null;
          toast('Profile saved.', 'ok');
          await refresh();
        } catch (err) { toast(err.message, 'error'); }
      },
    },
    h('label', { class: 'field', for: `edit-name-${p.id}` }, 'Name', name),
    h('fieldset', { class: 'swatches' }, h('legend', {}, 'Colour'), swatches),
    h('label', { class: 'check', for: `edit-computer-${p.id}` }, computer,
      h('span', {}, h('strong', {}, 'Use the Claude and Google sign-ins already set up on this computer'), h('br'),
        h('small', { class: 'muted' }, p.computer_login
          ? 'Only for the person this sign-in belongs to. If you turn it off, this profile connects its own Claude or Google account in Settings.'
          : holder
            ? `${holder.name} uses it now. Turning it on here moves it from ${holder.name}, who then connects their own Claude or Google account.`
            : 'Only for the person this sign-in belongs to. Everyone else connects their own Claude or Google account in Settings.'))),
    h('div', { class: 'row' },
      h('button', { class: 'primary', type: 'submit' }, 'Save'),
      h('button', { class: 'ghost', type: 'button', onclick: () => { editing = null; render(); } }, 'Cancel')));
  }

  function row(p) {
    const isCurrent = currentProfile()?.id === p.id;
    const head = h('div', { class: 'profile-row-head' },
      avatar(p, 'big'),
      h('div', { class: 'profile-row-text' },
        h('div', { class: 'row tight' }, h('strong', {}, p.name),
          isCurrent ? h('span', { class: 'badge brand' }, 'Practising now') : null,
          h('span', { class: 'badge' }, p.computer_login ? 'This computer\'s sign-ins' : 'Own accounts')),
        h('small', { class: 'muted' }, profileLine(p))),
      editing === p.id ? null : h('div', { class: 'row profile-row-actions' },
        isCurrent ? null : h('button', { class: 'small', onclick: () => switchTo(p) }, icon('swap'), 'Switch to'),
        h('button', { class: 'small', onclick: () => { editing = p.id; adding = false; render(); } }, icon('edit'), 'Edit'),
        h('button', { class: 'small danger', onclick: () => remove(p) }, icon('trash'), 'Delete')));
    return h('div', { class: `card stack profile-row${editing === p.id ? ' editing' : ''}` }, head, editing === p.id ? editForm(p) : null);
  }

  function render() {
    setChildren(box,
      pageHead('Manage profiles', 'Add, edit or delete the profiles on this computer. Deleting a profile deletes its practice.', null,
        h('button', { class: 'primary', onclick: () => { adding = true; editing = null; render(); } }, icon('plus'), 'Add a profile'),
        h('a', { class: 'btn ghost', href: currentProfile() ? '#/' : '#/profiles' }, 'Done')),
      adding || !data.profiles.length ? addProfileForm(data, onChange, data.profiles.length ? () => { adding = false; render(); } : null) : null,
      h('div', { class: 'stack' }, data.profiles.map(row)),
      privacyNote());
  }

  await refresh();
}

// The top bar's profile button: switch profiles, add one, or manage them.
export function profileMenu(p, onChange) {
  const pop = h('div', { class: 'menu-pop', role: 'menu', hidden: true });
  const btn = h('button', {
    class: 'profile-chip', type: 'button', 'aria-haspopup': 'menu', 'aria-expanded': 'false',
    title: `${p.name}: switch or manage profiles`, 'aria-label': `Profile: ${p.name}. Switch or manage profiles`,
  }, avatar(p), h('span', { class: 'chip-name' }, p.name), icon('chevron', 'icon chev'));
  const wrap = h('div', { class: 'profile-menu' }, btn, pop);

  function close() {
    pop.hidden = true;
    btn.setAttribute('aria-expanded', 'false');
    document.removeEventListener('click', outside, true);
    document.removeEventListener('keydown', onKey);
    window.removeEventListener('hashchange', close);
  }
  function outside(e) { if (!wrap.contains(e.target)) close(); }
  function onKey(e) {
    if (e.key === 'Escape') { close(); btn.focus(); return; }
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
    const items = [...pop.querySelectorAll('.menu-item')];
    const i = items.indexOf(document.activeElement);
    items[(i + (e.key === 'ArrowDown' ? 1 : -1) + items.length) % items.length]?.focus();
    e.preventDefault();
  }
  const link = (href, iconName, label) => h('a', { class: 'menu-item', role: 'menuitem', href, onclick: close }, icon(iconName), label);

  async function open() {
    let data;
    try { data = await api.get('/api/profiles'); } catch (e) { toast(e.message, 'error'); return; }
    const others = data.profiles.filter((x) => x.id !== p.id);
    setChildren(pop,
      h('div', { class: 'menu-head' }, avatar(p), h('div', {}, h('strong', {}, p.name), h('br'), h('small', { class: 'muted' }, 'Practising now'))),
      others.length ? h('div', { class: 'menu-label' }, 'Switch to') : null,
      others.map((o) => h('button', {
        class: 'menu-item', role: 'menuitem', type: 'button',
        onclick: async () => {
          close();
          try { await chooseProfile(o.id, onChange); goHome(); } catch (e) { toast(e.message, 'error'); }
        },
      }, avatar(o), h('span', {}, o.name))),
      h('div', { class: 'menu-sep', role: 'separator' }),
      link('#/profiles/new', 'plus', 'Add a profile'),
      link('#/profiles/manage', 'users', 'Manage profiles'));
    pop.hidden = false;
    btn.setAttribute('aria-expanded', 'true');
    document.addEventListener('click', outside, true);
    document.addEventListener('keydown', onKey);
    window.addEventListener('hashchange', close);
    pop.querySelector('.menu-item')?.focus();
  }
  btn.addEventListener('click', () => (pop.hidden ? open() : close()));
  return wrap;
}
