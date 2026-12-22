// The Writing test's spell checker, as on the real CELPIP test: no stronger, no weaker.
// A misspelled word gets a red underline once you've finished typing it, and clicking it (or
// right-clicking) shows up to four spellings to choose from. Nothing is corrected automatically, and
// grammar, punctuation, capital letters and real words used wrongly ("their" for "there") aren't
// checked. The words come from the local server (app/services/spelling.py); the underlines are drawn on
// a layer behind the textarea, so typing, selecting, undo and redo stay the browser's own.
import { api } from './api.js';
import { h } from './dom.js';

const CHECK_DELAY = 250; // ms after the last keystroke
const wordChar = (ch) => !!ch && /[\p{L}\p{N}_'’]/u.test(ch);
const letters = (s) => !!s && /^[\p{L}'’]+$/u.test(s);

// After an edit, keeps the underlines of the words it didn't touch (moved to their new places), so
// they don't blink off and on while you type elsewhere. A word the edit touched waits for the next check.
export function shiftSpans(spans, oldText, newText) {
  const max = Math.min(oldText.length, newText.length);
  let p = 0;
  while (p < max && oldText[p] === newText[p]) p += 1;
  let same = 0;
  while (same < max - p && oldText[oldText.length - 1 - same] === newText[newText.length - 1 - same]) same += 1;
  const oldEnd = oldText.length - same;
  const delta = newText.length - oldText.length;
  const out = [];
  for (const s of spans) {
    if (s.end <= p && !wordChar(newText[s.end])) out.push(s);
    else if (s.start >= oldEnd && !wordChar(newText[s.start + delta - 1])) out.push({ ...s, start: s.start + delta, end: s.end + delta });
  }
  return out;
}

const COPIED = ['fontFamily', 'fontSize', 'fontWeight', 'fontStyle', 'fontStretch', 'fontKerning', 'fontFeatureSettings',
  'fontVariantLigatures', 'letterSpacing', 'wordSpacing', 'lineHeight', 'textIndent', 'textTransform', 'tabSize',
  'paddingTop', 'paddingBottom', 'paddingLeft', 'borderTopWidth', 'borderRightWidth', 'borderBottomWidth', 'borderLeftWidth'];

// Wraps a textarea with the checker. Returns the element to put on the page in its place.
export function spellChecked(textarea) {
  const backdrop = h('div', { class: 'spell-backdrop', 'aria-hidden': 'true' });
  const menu = h('div', { class: 'menu-pop spell-menu', role: 'menu', 'aria-label': 'Spelling suggestions', hidden: true });
  const box = h('div', { class: 'spell-box' }, backdrop, textarea, menu);
  let spans = []; // the misspelled words: { start, end, word }
  let lastText = textarea.value;
  let typingAt = -1; // the caret just after a letter you typed: that word isn't finished, so it isn't marked yet
  let timer = null;
  let checks = 0;
  let menus = 0;

  function fitLayer() {
    const cs = getComputedStyle(textarea);
    for (const k of COPIED) backdrop.style[k] = cs[k];
    // A scrollbar in the textarea narrows its text: narrow the layer's text the same way.
    const bar = textarea.offsetWidth - textarea.clientWidth - parseFloat(cs.borderLeftWidth) - parseFloat(cs.borderRightWidth);
    backdrop.style.paddingRight = `${parseFloat(cs.paddingRight) + Math.max(0, bar)}px`;
    backdrop.scrollTop = textarea.scrollTop;
  }

  function render() {
    const text = textarea.value;
    const caret = document.activeElement === textarea && textarea.selectionStart === textarea.selectionEnd ? textarea.selectionStart : -2;
    const parts = [];
    let at = 0;
    for (const s of spans) {
      if (s.end === typingAt && caret === typingAt) continue;
      parts.push(text.slice(at, s.start), h('mark', { class: 'misspelt', dataset: { start: s.start, end: s.end } }, text.slice(s.start, s.end)));
      at = s.end;
    }
    parts.push(text.slice(at), ' '); // the space gives a last empty line its height, as in the textarea
    backdrop.replaceChildren(...parts);
    fitLayer();
  }

  async function check() {
    const text = textarea.value;
    const mine = ++checks;
    let found;
    try {
      ({ misspelled: found } = await api.post('/api/spelling/check', { text }));
    } catch {
      return; // the text just stays unmarked; the next keystroke tries again
    }
    if (mine !== checks || text !== textarea.value) return;
    spans = found;
    render();
  }
  const schedule = () => { clearTimeout(timer); timer = setTimeout(check, CHECK_DELAY); };

  function closeMenu() {
    menus += 1;
    menu.hidden = true;
  }

  function replace(start, end, word, spelling) {
    closeMenu();
    if (textarea.value.slice(start, end) !== word) return;
    textarea.focus();
    textarea.setSelectionRange(start, end);
    // insertText puts the change on the browser's undo list (Ctrl+Z), as typing it would.
    if (!document.execCommand('insertText', false, spelling)) {
      textarea.setRangeText(spelling, start, end, 'end');
      textarea.dispatchEvent(new Event('input', { bubbles: true }));
    }
    typingAt = -1;
    render();
  }

  async function openMenu(mark, x, y) {
    const start = Number(mark.dataset.start);
    const end = Number(mark.dataset.end);
    const word = textarea.value.slice(start, end);
    const rects = [...mark.getClientRects()];
    const rect = rects.find((r) => x >= r.left && x <= r.right && y >= r.top && y <= r.bottom) || rects[0];
    const boxRect = box.getBoundingClientRect();
    const mine = ++menus;
    menu.replaceChildren(h('div', { class: 'menu-label' }, 'Spelling'), h('div', { class: 'spell-note' }, '…'));
    menu.style.left = `${rect.left - boxRect.left}px`;
    menu.style.top = `${rect.bottom - boxRect.top + 4}px`;
    menu.hidden = false;
    let suggestions = [];
    try {
      ({ suggestions } = await api.get(`/api/spelling/suggest?word=${encodeURIComponent(word)}`));
    } catch { /* shown as no suggestions */ }
    if (mine !== menus) return;
    if (textarea.value.slice(start, end) !== word) { closeMenu(); return; }
    menu.replaceChildren(h('div', { class: 'menu-label' }, 'Spelling'),
      ...(suggestions.length
        ? suggestions.map((s) => h('button', {
          type: 'button', class: 'menu-item', role: 'menuitem',
          onmousedown: (e) => e.preventDefault(), // keep the caret in the textarea
          onclick: () => replace(start, end, word, s),
        }, s))
        : [h('div', { class: 'spell-note' }, 'No suggestions')]));
    const room = box.clientWidth - menu.offsetWidth;
    if (menu.offsetLeft > room) menu.style.left = `${Math.max(0, room)}px`;
  }

  const markAt = (x, y) => document.elementsFromPoint(x, y).find((el) => el.classList?.contains('misspelt') && backdrop.contains(el));

  textarea.addEventListener('input', (e) => {
    spans = shiftSpans(spans, lastText, textarea.value);
    lastText = textarea.value;
    typingAt = (e.inputType === 'insertText' || e.inputType === 'insertCompositionText') && letters(e.data) ? textarea.selectionStart : -1;
    closeMenu();
    render();
    schedule();
  });
  const caretMoved = () => {
    if (typingAt !== -1 && textarea.selectionStart !== typingAt) { typingAt = -1; render(); }
  };
  textarea.addEventListener('keyup', caretMoved);
  textarea.addEventListener('mouseup', caretMoved);
  textarea.addEventListener('blur', (e) => {
    if (!menu.contains(e.relatedTarget)) closeMenu();
    typingAt = -1;
    render();
  });
  textarea.addEventListener('scroll', () => { backdrop.scrollTop = textarea.scrollTop; closeMenu(); });
  textarea.addEventListener('click', (e) => {
    const mark = textarea.selectionStart === textarea.selectionEnd && markAt(e.clientX, e.clientY);
    if (mark) openMenu(mark, e.clientX, e.clientY);
    else closeMenu();
  });
  textarea.addEventListener('contextmenu', (e) => {
    const mark = markAt(e.clientX, e.clientY);
    if (!mark) { closeMenu(); return; } // elsewhere: the browser's own menu (cut, copy, paste, undo)
    e.preventDefault();
    openMenu(mark, e.clientX, e.clientY);
  });
  textarea.addEventListener('keydown', (e) => {
    if (menu.hidden) return;
    if (e.key === 'ArrowDown' && menu.querySelector('button')) { e.preventDefault(); menu.querySelector('button').focus(); } else closeMenu();
  });
  menu.addEventListener('keydown', (e) => {
    const items = [...menu.querySelectorAll('button')];
    const i = items.indexOf(document.activeElement);
    if (e.key === 'Escape') { e.preventDefault(); closeMenu(); textarea.focus(); } else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      items[(i + (e.key === 'ArrowDown' ? 1 : items.length - 1)) % items.length]?.focus();
    }
  });
  menu.addEventListener('focusout', (e) => {
    if (!menu.contains(e.relatedTarget) && e.relatedTarget !== textarea) closeMenu();
  });
  new ResizeObserver(() => fitLayer()).observe(textarea);

  render();
  if (textarea.value) check(); // a saved draft
  return box;
}
