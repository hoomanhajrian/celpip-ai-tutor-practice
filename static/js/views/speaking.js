import { api, pollJob } from '../api.js';
import { h, overlay, paragraphs, toast } from '../dom.js';
import { beep, openMic, Recorder } from '../recorder.js';
import { nextPart, partOfRun } from '../testrun.js';
import { timedControls } from '../timercontrols.js';
import { applyOutput } from '../audio.js';
import { notesPanel } from '../notes.js';

function optionCard(opt, { selected = false, onclick = null, tag = null } = {}) {
  const el = h(onclick ? 'button' : 'div', { class: `option-card${selected ? ' selected' : ''}`, onclick, type: onclick ? 'button' : null },
    tag ? h('span', { class: 'badge brand' }, tag) : null,
    h('strong', { style: { display: 'block', marginTop: tag ? '.3rem' : 0 } }, opt.name),
    h('ul', {}, (opt.details || []).map((d) => h('li', {}, d))));
  return el;
}

export function speakingPicture(task) {
  const p = task.payload;
  if (p.image) {
    return h('figure', { class: 'scene-figure' },
      h('img', { class: 'scene-img', src: `/media/images/${encodeURIComponent(p.image)}`, alt: p.scene_description || 'Task picture' }),
      p.image_by ? h('figcaption', { class: 'muted' }, `Picture made by ${p.image_by}`) : null);
  }
  if (p.scene_description) {
    return h('div', { class: 'card soft stack' },
      h('small', { class: 'muted' }, p.image_error ? `No picture this time (${p.image_error}). Imagine this scene:` : 'The picture, described in words. Imagine this scene:'),
      h('p', {}, p.scene_description));
  }
  return null;
}

export async function speakingExam(root, ctx, task, spec) {
  const p = task.payload;
  let choice = '';
  let mic = null;
  let recorder = null;
  let timer = null;
  let meterRaf = null;
  const stage = h('div', { class: 'card stage stack' });
  const promptCard = h('div');
  const notes = notesPanel(task, { rows: 6, placeholder: 'Jot keywords while you prepare: your main points and an example for each. Not full sentences.' });
  const promptBox = h('div', { class: 'stack pausable' }, promptCard, notes.el); // locked while a timer is paused

  ctx.onCleanup(() => {
    timer?.stop();
    if (meterRaf) cancelAnimationFrame(meterRaf);
    recorder?.close();
    mic?.getTracks().forEach((t) => t.stop());
  });

  function renderPrompt(persuade = false) {
    const items = [h('h2', {}, task.title)];
    if (persuade && p.third_option) {
      const mine = p.options.find((o) => o.name === choice) || p.options[0];
      items.push(h('p', {}, `Persuade your family member that ${mine.name} is a better choice than ${p.third_option.name}. Explain the reasons for your choice.`));
      items.push(h('div', { class: 'option-cards' }, optionCard(mine, { tag: 'Your choice', selected: true }), optionCard(p.third_option, { tag: 'Their choice' })));
    } else {
      items.push(...paragraphs(p.instructions));
      const pic = speakingPicture(task);
      if (pic) items.push(pic);
      if (task.kind === 's6' && p.options?.length) {
        items.push(h('small', { class: 'muted' }, 'Choose one (optional; tells the grader which option you picked):'));
        items.push(h('div', { class: 'option-cards' }, p.options.map((o) => optionCard(o, {
          selected: choice === o.name, onclick: () => { choice = choice === o.name ? '' : o.name; renderPrompt(); },
        }))));
      }
    }
    promptCard.replaceChildren(h('div', { class: 'card stack' }, items));
  }

  function meter() {
    const fill = h('i', { style: { width: '0%' } });
    const el = h('div', { class: 'bar meter' }, fill);
    const loop = () => {
      if (recorder) fill.style.width = `${Math.round(recorder.level() * 100)}%`;
      meterRaf = requestAnimationFrame(loop);
    };
    loop();
    return el;
  }

  function intro() {
    const times = `${spec.choose ? `Choose: ${spec.choose} s · ` : ''}Preparation: ${spec.prep} s · Speaking: ${spec.speak} s`;
    stage.replaceChildren(
      h('h2', {}, spec.name), h('p', { class: 'muted' }, times),
      h('p', {}, 'When you press Start, the preparation timer begins. Recording starts automatically after the beep and stops when the speaking time ends.'),
      h('small', { class: 'muted' }, 'Wrong microphone or too quiet? Use Microphone & sound (top right) to choose and test it.'),
      h('div', { class: 'row', style: { justifyContent: 'center' } },
        h('button', { class: 'primary', onclick: begin }, 'Start')));
  }

  async function begin() {
    try {
      mic = await openMic();
      recorder = new Recorder(mic);
    } catch (e) {
      toast(e.message, 'error');
      return;
    }
    window.onbeforeunload = () => true;
    if (spec.choose && p.options?.length === 2) chooseStage();
    else prepStage();
  }

  function chooseStage() {
    const clock = timedControls(spec.choose, {
      big: true,
      cover: promptBox,
      onDone: () => { if (!choice) choice = p.options[0].name; renderPrompt(true); prepStage(); },
    });
    timer = clock.countdown;
    const cont = h('button', { class: 'primary', disabled: true, onclick: () => { timer.stop(); renderPrompt(true); prepStage(); } }, 'Continue');
    const cards = h('div', { class: 'option-cards' });
    const draw = () => cards.replaceChildren(...p.options.map((o) => optionCard(o, {
      selected: choice === o.name, onclick: () => { choice = o.name; cont.disabled = false; draw(); },
    })));
    draw();
    stage.replaceChildren(h('h2', {}, 'Choose an option'), clock.display, clock.buttons, cards,
      h('div', { class: 'row', style: { justifyContent: 'center' } }, cont));
  }

  function prepStage() {
    const clock = timedControls(spec.prep, { big: true, cover: promptBox, onDone: recordStage });
    timer = clock.countdown;
    stage.replaceChildren(
      h('h2', {}, 'Preparation time'), clock.display, clock.buttons,
      h('p', { class: 'muted' }, 'Plan your answer. Jot a few keywords, not full sentences.'),
      h('button', { class: 'ghost', onclick: () => { timer.stop(); recordStage(); } }, 'Skip to speaking'));
  }

  function recordStage() {
    beep();
    const dot = h('span', { class: 'rec-dot' });
    const label = h('span', {}, ' Recording');
    const show = (text, on) => { label.textContent = ` ${text}`; dot.classList.toggle('off', !on); };
    let recordedBefore = false;
    const clock = timedControls(spec.speak, {
      big: true,
      autostart: false,
      cover: promptBox,
      onStart: (resumed) => {
        if (resumed) recorder.resume();
        else {
          if (recordedBefore) beep(); // starting again after a reset
          recorder.start();
          recordedBefore = true;
        }
        show('Recording', true);
      },
      onPause: () => { recorder.pause(); show('Paused', false); },
      onReset: () => { recorder.discard(); show('Recording cleared. Press Start to record again.', false); },
      onDone: finish,
    });
    timer = clock.countdown;
    stage.replaceChildren(
      h('h2', {}, dot, label), clock.display, clock.buttons, meter(),
      h('p', { class: 'muted' }, 'Speak until the timer ends. Using the full time helps Task Fulfillment. Pause also pauses the recording; Reset deletes it and starts over.'),
      h('button', { onclick: () => { timer.stop(); finish(); } }, 'Stop early'));
    setTimeout(() => clock.start(), 300);
  }

  async function finish() {
    beep(660, 0.3);
    promptBox.classList.remove('is-paused'); // in case the timer was paused when the recording ended
    promptBox.inert = false;
    if (meterRaf) cancelAnimationFrame(meterRaf);
    const blob = await recorder.stop();
    recorder.close();
    recorder = null;
    mic = null;
    stage.replaceChildren(h('h2', {}, 'Recording finished'), applyOutput(h('audio', { controls: true, src: URL.createObjectURL(blob) })));
    if (blob.size < 2000) {
      toast('Nothing was recorded. Check your microphone, then try again.', 'error');
      window.onbeforeunload = null;
      stage.append(h('button', { class: 'primary', onclick: () => location.reload() }, 'Try again'));
      return;
    }
    const ov = overlay('Grading your speaking', 'Uploading…');
    try {
      const form = new FormData();
      form.append('task_id', String(task.id));
      form.append('choice', choice);
      form.append('audio', blob, `answer.${blob.type.includes('ogg') ? 'ogg' : blob.type.includes('mp4') ? 'm4a' : 'webm'}`);
      const { attempt_id: attemptId, job_id: jobId } = await api.upload('/api/speaking/submit', form);
      window.onbeforeunload = null;
      notes.discard();
      const run = await partOfRun(task.id);
      if (run) { // full test: grading runs in the background while the next part opens
        ov.close();
        await nextPart(run, ctx);
        return;
      }
      const done = await pollJob(jobId, (j) => ov.update(j.message, j.progress), () => ctx.active);
      if (!done) return; // user left the page; the grade still lands in History
      ov.close();
      location.hash = `#/attempt/${attemptId}`;
    } catch (e) {
      ov.close();
      toast(e.message, 'error');
      stage.append(h('p', {}, 'Grading failed. Your recording was saved; you can re-grade it from History.'));
    }
  }

  renderPrompt();
  intro();
  root.append(h('div', { class: 'stack' },
    h('div', {}, h('a', { href: '#/speaking' }, '← Speaking'), h('h1', {}, spec.name)),
    h('div', { class: 'split' }, promptBox, h('div', { class: 'sticky' }, stage))));
}
