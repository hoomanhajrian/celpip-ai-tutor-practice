// Audio settings: which microphone and speakers to use, how loud, and whether the browser cleans up the
// microphone sound. Kept in this browser for each profile (localStorage), because device IDs belong to the
// browser, not to the app.
import { currentProfile } from './api.js';

const DEFAULTS = { input: '', output: '', volume: 1, processing: true };
const key = () => `audio_${currentProfile()?.id || 'none'}`;

export function audioSettings() {
  try {
    return { ...DEFAULTS, ...JSON.parse(localStorage.getItem(key()) || '{}') };
  } catch {
    return { ...DEFAULTS };
  }
}

export function saveAudioSettings(changes) {
  const next = { ...audioSettings(), ...changes };
  localStorage.setItem(key(), JSON.stringify(next));
  window.dispatchEvent(new CustomEvent('celpip:audio', { detail: next })); // pages apply it to what's playing
  return next;
}

// Choosing the output device works in Chrome and Edge (and Firefox 116+); elsewhere the system default is used.
export const canChooseOutput = typeof HTMLMediaElement !== 'undefined' && 'setSinkId' in HTMLMediaElement.prototype;

// getUserMedia constraints for the chosen microphone. "ideal" falls back to the default microphone when the
// chosen one isn't connected, instead of failing.
export function micConstraints(s = audioSettings()) {
  return {
    ...(s.input ? { deviceId: { ideal: s.input } } : {}),
    echoCancellation: s.processing,
    noiseSuppression: s.processing,
    autoGainControl: s.processing,
  };
}

// Send an <audio> element (or a new Audio()) to the chosen speakers, at the chosen volume.
export function applyOutput(el, s = audioSettings()) {
  if (!el) return el;
  el.volume = Math.max(0, Math.min(1, Number(s.volume)));
  if (s.output && canChooseOutput) el.setSinkId(s.output).catch(() => { /* not connected: the default plays it */ });
  return el;
}

// The same for a Web Audio context (the beeps). AudioContext.setSinkId is newer; without it, the default plays.
export function applyOutputToContext(ac, s = audioSettings()) {
  if (s.output && typeof ac.setSinkId === 'function') ac.setSinkId(s.output).catch(() => {});
}

export async function listDevices() {
  if (!navigator.mediaDevices?.enumerateDevices) return { inputs: [], outputs: [], labelled: false };
  const all = await navigator.mediaDevices.enumerateDevices();
  const inputs = all.filter((d) => d.kind === 'audioinput' && d.deviceId !== 'communications');
  const outputs = all.filter((d) => d.kind === 'audiooutput' && d.deviceId !== 'communications');
  return { inputs, outputs, labelled: inputs.some((d) => d.label) };
}
