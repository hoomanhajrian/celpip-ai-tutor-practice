import { currentProfile } from './api.js';
import { h, toast } from './dom.js';

// Notes on the test pages, like the paper and pen you get at the test centre. CELPIP's Listening study
// pack says notes don't count towards your score, so these are never sent to the server or graded: they
// stay in this browser, for this profile and task, and are deleted once the answer is submitted.
// Like paper, the notes get no spell check, corrections or suggestions, so they can't be used to check
// how to spell a word before typing it into the essay.

const HIDDEN_KEY = 'notes_hidden'; // whether the notes are folded away, for every test page

function load(key) {
  try { return localStorage.getItem(key) || ''; } catch { return ''; }
}

function save(key, value) {
  try {
    if (value) localStorage.setItem(key, value);
    else localStorage.removeItem(key);
  } catch { /* private mode or storage full: the notes still work, they just aren't kept */ }
}

/**
 * A notes card for an exam page. Returns { el, discard }: put el inside the page's pausable cover, so
 * pausing the timer hides the notes too, and call discard() once the answer has been submitted.
 */
export function notesPanel(task, { placeholder = 'Your notes', rows = 7 } = {}) {
  const key = `notes_${currentProfile()?.id}_task_${task.id}`; // task numbers are per profile
  const pad = h('textarea', {
    class: 'notes-pad', rows, placeholder, spellcheck: 'false', autocomplete: 'off', autocorrect: 'off',
    autocapitalize: 'off', writingsuggestions: 'false', 'data-gramm': 'false', 'data-gramm_editor': 'false',
    'data-enable-grammarly': 'false', 'data-lt-active': 'false', 'aria-label': 'Notes',
  });
  pad.value = load(key);
  pad.addEventListener('input', () => save(key, pad.value));

  const clearBtn = h('button', { class: 'ghost small', type: 'button', onclick: clear }, 'Clear');
  const body = h('div', { class: 'notes-body' }, pad,
    h('small', { class: 'muted' }, 'Like the paper at the test centre: only for you, never graded. Deleted after you submit.'));
  const toggle = h('button', { class: 'ghost small', type: 'button', onclick: () => show(body.hidden) });

  function show(open) {
    draw(open);
    try { localStorage.setItem(HIDDEN_KEY, open ? '0' : '1'); } catch { /* not kept */ }
    if (open) pad.focus();
  }

  function clear() {
    if (!pad.value) return;
    pad.focus();
    pad.select();
    // Deleting through the editor keeps Undo working; the input event it sends saves the empty notes.
    if (!document.execCommand('delete')) { pad.value = ''; save(key, ''); }
    toast('Notes cleared. Undo (Ctrl+Z) brings them back.');
  }

  function draw(open) {
    body.hidden = !open;
    clearBtn.hidden = !open;
    toggle.textContent = open ? 'Hide' : 'Show';
    toggle.setAttribute('aria-expanded', String(open));
  }

  let hidden = false;
  try { hidden = localStorage.getItem(HIDDEN_KEY) === '1'; } catch { /* shown */ }
  draw(!hidden);

  const el = h('section', { class: 'card notes', 'aria-label': 'Notes' },
    h('div', { class: 'row spread notes-head' }, h('h3', {}, 'Notes'), h('div', { class: 'row' }, clearBtn, toggle)),
    body);
  return { el, discard: () => save(key, '') };
}
