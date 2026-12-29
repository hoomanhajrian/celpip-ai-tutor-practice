import { fmtTime, h } from './dom.js';
import { icon } from './icons.js';
import { Countdown } from './timer.js';

function timerButton(name, label, onclick) {
  return h('button', { class: 'small timer-btn', type: 'button', title: label, onclick }, icon(name), h('span', {}, label));
}

/**
 * A countdown with Start, Pause and Reset buttons.
 *
 * - cover: the exam content (an element with the "pausable" class, or a list of them). While the timer
 *   is paused, or reset and not started again, the content is blurred and can't be used, so pausing
 *   can't add extra time.
 * - release() stops the timer for good and unlocks the cover, for content that stays on the page
 *   after this timer's part ends.
 * - onStart(resumed), onPause(), onReset(): run when the timer is started or resumed, paused or reset
 *   (for example to pause a recording too).
 * - Reset puts the full time back and waits for Start.
 */
export function timedControls(seconds, {
  onDone, lowAt = 60, big = false, autostart = true, cover = null, onStart, onPause, onReset,
} = {}) {
  const display = h(big ? 'div' : 'span', { class: big ? 'big' : 'timer', role: 'timer', 'aria-label': 'Time left' }, fmtTime(seconds));
  let everStarted = false;
  let override = null; // text shown instead of the time (e.g. "untimed")
  const covers = [cover].flat().filter(Boolean);

  const countdown = new Countdown(seconds, {
    onTick: (left) => {
      display.textContent = override ?? fmtTime(left);
      display.classList.toggle('low', override == null && left <= lowAt);
    },
    onDone,
  });

  function start() {
    if (countdown.running || countdown.finished) return;
    const resumed = countdown.state === 'paused';
    everStarted = true;
    countdown.start();
    onStart?.(resumed);
  }
  function pause() {
    if (!countdown.running) return;
    countdown.pause();
    onPause?.();
  }
  function reset() {
    override = null;
    countdown.reset();
    onReset?.();
  }

  const startBtn = timerButton('play', 'Start', start);
  const pauseBtn = timerButton('pause', 'Pause', pause);
  const resetBtn = timerButton('reset', 'Reset', reset);
  const buttons = h('div', { class: 'timer-btns', role: 'group', 'aria-label': 'Timer' }, startBtn, pauseBtn, resetBtn);

  function update(state) {
    startBtn.disabled = state === 'running' || state === 'done';
    startBtn.lastChild.textContent = state === 'paused' ? 'Resume' : 'Start';
    pauseBtn.disabled = state !== 'running';
    resetBtn.disabled = state === 'ready';
    display.classList.toggle('paused', state === 'paused' || (state === 'ready' && everStarted));
    lock(state === 'paused' || (state === 'ready' && everStarted),
      state === 'paused' ? 'Paused. Press Resume to continue.' : 'Timer reset. Press Start to begin.');
  }
  function lock(locked, message = '') {
    for (const el of covers) {
      el.classList.toggle('is-paused', locked);
      el.inert = locked;
      el.dataset.pausedMsg = message;
    }
  }
  const unsubscribe = countdown.onChange(update);
  update(countdown.state);
  if (autostart) start();

  return {
    countdown,
    display,
    buttons,
    el: big ? h('div', { class: 'stack' }, display, buttons) : h('div', { class: 'timer-box' }, display, buttons),
    start,
    pause,
    reset,
    release() { unsubscribe(); countdown.stop(); lock(false); },
    setText(text) { override = text; display.textContent = text; display.classList.remove('low'); },
  };
}
