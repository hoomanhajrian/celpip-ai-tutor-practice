// Settings → Audio: microphone, speakers, volume and a sound check. Saved in this browser, for this profile.
// The same controls open from an "Audio" button on the Listening and Speaking test pages.
import { applyOutput, audioSettings, canChooseOutput, listDevices, micConstraints, saveAudioSettings } from '../audio.js';
import { h, setChildren, toast } from '../dom.js';
import { icon } from '../icons.js';
import { beep, Recorder, resetAudioOutput } from '../recorder.js';

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// compact: the quick panel on a test page (input: show the microphone; output: show speakers and volume).
export function audioCard({ compact = false, input = true, output = true } = {}) {
  let s = audioSettings();
  const inputSel = h('select', { id: 'audio-input', onchange: (e) => save({ input: e.target.value }) });
  const outputSel = h('select', { id: 'audio-output', onchange: (e) => save({ output: e.target.value }), disabled: !canChooseOutput });
  const volume = h('input', { type: 'range', id: 'audio-volume', min: '0', max: '100', step: '5', value: String(Math.round(s.volume * 100)),
    oninput: (e) => { volumeLabel.textContent = `${e.target.value}%`; }, onchange: (e) => save({ volume: Number(e.target.value) / 100 }) });
  const volumeLabel = h('span', { class: 'mono' }, `${Math.round(s.volume * 100)}%`);
  const processing = h('input', { type: 'checkbox', id: 'audio-processing', checked: s.processing, onchange: (e) => save({ processing: e.target.checked }) });
  const allowBox = h('div');
  const meter = h('div', { class: 'bar meter audio-meter' }, h('i', { style: { width: '0%', transition: 'width .08s linear' } }));
  const testStatus = h('small', { class: 'muted' });
  const testBtn = h('button', { class: 'small', type: 'button', onclick: testMic }, 'Test the microphone');
  const soundBtn = h('button', { class: 'small', type: 'button', onclick: testSound }, 'Play a test sound');

  function save(changes) {
    s = saveAudioSettings(changes);
    resetAudioOutput();
    toast('Audio settings saved in this browser.', 'ok');
  }

  const option = (d, i, kind) => h('option', { value: d.deviceId }, d.label || `${kind} ${i + 1}`);

  async function fill() {
    const { inputs, outputs, labelled } = await listDevices();
    setChildren(inputSel, h('option', { value: '' }, 'The computer\'s default microphone'), inputs.filter((d) => d.deviceId !== 'default').map((d, i) => option(d, i, 'Microphone')));
    setChildren(outputSel, h('option', { value: '' }, canChooseOutput ? 'The computer\'s default speakers' : 'The computer\'s default (this browser can\'t choose)'),
      outputs.filter((d) => d.deviceId !== 'default').map((d, i) => option(d, i, 'Speakers')));
    for (const [sel, id] of [[inputSel, s.input], [outputSel, s.output]]) {
      if (id && ![...sel.options].some((o) => o.value === id)) sel.append(h('option', { value: id }, 'Your chosen device (not connected now)'));
      sel.value = id || '';
    }
    // Browsers only show device names after the page may use the microphone.
    setChildren(allowBox, labelled || !inputs.length ? null : h('small', { class: 'muted' },
      'To see the names of your devices, allow the microphone: ', h('button', { class: 'ghost small', type: 'button', onclick: allow }, 'Allow and show names')));
  }

  async function allow() {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      stream.getTracks().forEach((t) => t.stop());
      await fill();
    } catch (e) { toast(`Microphone not allowed: ${e.message || e.name}`, 'error'); }
  }

  async function testMic() {
    testBtn.disabled = true;
    let rec;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: micConstraints(s) });
      await fill(); // names are visible now
      rec = new Recorder(stream);
      rec.start();
      const end = Date.now() + 5000;
      let loudest = 0;
      while (Date.now() < end) {
        const lvl = rec.level();
        loudest = Math.max(loudest, lvl);
        meter.firstChild.style.width = `${Math.round(lvl * 100)}%`;
        testStatus.textContent = `Recording… say a sentence (${Math.ceil((end - Date.now()) / 1000)} s)`;
        await sleep(80);
      }
      meter.firstChild.style.width = '0%';
      const blob = await rec.stop();
      rec.close();
      rec = null;
      testStatus.textContent = loudest < 0.08
        ? 'That was very quiet. Check that the right microphone is chosen and not muted. Playing it back…'
        : 'Playing it back through your chosen speakers…';
      const player = applyOutput(new Audio(URL.createObjectURL(blob)), s);
      await player.play();
      await new Promise((r) => { player.onended = r; player.onerror = r; });
      testStatus.textContent = loudest < 0.08 ? 'Very quiet: check the microphone.' : 'Done. If your voice sounded clear, you\'re set.';
    } catch (e) {
      testStatus.textContent = '';
      toast(`Microphone test failed: ${e.message || e.name}`, 'error');
    } finally {
      rec?.close();
      testBtn.disabled = false;
    }
  }

  async function testSound() {
    resetAudioOutput();
    beep(660, 0.2);
    await sleep(300);
    beep(880, 0.3);
    if ('speechSynthesis' in window) {
      const u = new SpeechSynthesisUtterance('This is how loud Listening will be.');
      u.volume = s.volume;
      speechSynthesis.speak(u);
    }
  }

  const field = (label, control, note) => h('label', { class: 'field' }, label, control, note ? h('small', { class: 'muted' }, note) : null);
  fill().catch(() => {});
  if (navigator.mediaDevices?.addEventListener) {
    const onChange = () => {
      if (!inputSel.isConnected && !outputSel.isConnected) navigator.mediaDevices.removeEventListener('devicechange', onChange);
      else fill().catch(() => {});
    };
    navigator.mediaDevices.addEventListener('devicechange', onChange);
  }

  const micPart = h('div', { class: 'stack' },
    field('Microphone (Speaking)', inputSel),
    allowBox,
    h('label', { class: 'check', for: 'audio-processing' }, processing,
      h('span', {}, 'Clean up the sound', h('br'), h('small', { class: 'muted' },
        'Echo cancellation, noise suppression and automatic level. Turn it off if your voice sounds cut off or muffled in the test.'))),
    h('div', { class: 'row' }, testBtn, testStatus),
    meter,
    compact ? h('small', { class: 'muted' }, 'A different microphone is used from the next recording.') : null);
  const outPart = h('div', { class: 'stack' },
    field('Speakers or headphones (Listening, beeps, playback)', outputSel,
      canChooseOutput ? null : 'This browser always uses the computer\'s default output; change it in your computer\'s sound settings, or use Chrome or Edge.'),
    field('Volume', h('div', { class: 'row' }, volume, volumeLabel), 'For Listening, the beeps and playing back your answers. Your computer\'s volume still applies.'),
    h('div', { class: 'row' }, soundBtn));
  const parts = h('div', { class: input && output ? 'grid two' : 'stack' }, input ? micPart : null, output ? outPart : null);

  if (compact) {
    return h('div', { class: 'stack' }, parts,
      h('small', { class: 'muted' }, 'Saved in this browser, for this profile; changes apply straight away. ',
        h('a', { href: '#/settings', onclick: () => sessionStorage.setItem('celpip-scroll', 'audio-settings') }, 'All settings')));
  }
  return h('div', { class: 'card stack', id: 'audio-settings' },
    h('h2', {}, 'Audio'),
    h('small', { class: 'muted' }, 'Saved in this browser, for this profile. Your recordings stay on this computer.'),
    parts);
}

// "Audio" on a Listening or Speaking test page: the settings that matter there, without leaving the test.
export function audioQuickButton(section) {
  const speaking = section === 'speaking';
  const wrap = h('div', { class: 'audio-quick' });
  let panel = null;
  const btn = h('button', {
    class: 'small', type: 'button', 'aria-expanded': 'false',
    title: speaking ? 'Microphone, speakers and volume' : 'Speakers and volume',
    onclick: () => {
      if (panel) {
        panel.remove();
        panel = null;
      } else {
        panel = h('div', { class: 'card stack audio-quick-card' },
          h('div', { class: 'row spread' }, h('h3', {}, 'Audio'),
            h('button', { class: 'ghost small', type: 'button', onclick: () => btn.click() }, 'Close')),
          audioCard({ compact: true, input: speaking, output: true }));
        wrap.append(panel);
      }
      btn.setAttribute('aria-expanded', String(!!panel));
    },
  }, icon('speaker'), speaking ? 'Microphone & sound' : 'Sound');
  wrap.prepend(btn);
  return wrap;
}
