// Microphone recording with a live level meter. Audio never leaves the machine except to the local server.
import { applyOutputToContext, audioSettings, micConstraints } from './audio.js';

const MIME_TYPES = ['audio/webm;codecs=opus', 'audio/webm', 'audio/ogg;codecs=opus', 'audio/mp4'];

let audioCtx = null;
function ctx() {
  if (!audioCtx) {
    audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    applyOutputToContext(audioCtx);
  }
  if (audioCtx.state === 'suspended') audioCtx.resume();
  return audioCtx;
}

export function beep(freq = 880, duration = 0.25) {
  const ac = ctx();
  const osc = ac.createOscillator();
  const gain = ac.createGain();
  osc.frequency.value = freq;
  gain.gain.setValueAtTime(0.0001, ac.currentTime);
  const loud = Math.max(0.0002, 0.25 * Math.max(0, Math.min(1, Number(audioSettings().volume))));
  gain.gain.exponentialRampToValueAtTime(loud, ac.currentTime + 0.02);
  gain.gain.exponentialRampToValueAtTime(0.0001, ac.currentTime + duration);
  osc.connect(gain).connect(ac.destination);
  osc.start();
  osc.stop(ac.currentTime + duration + 0.05);
}

export async function openMic() {
  if (!navigator.mediaDevices?.getUserMedia) {
    throw new Error('This browser cannot record audio. Use a recent Chrome, Edge or Firefox at http://127.0.0.1.');
  }
  try {
    return await navigator.mediaDevices.getUserMedia({ audio: micConstraints() });
  } catch (e) {
    throw new Error(`Microphone not available: ${e.message || e.name}. Allow microphone access for this page, and check the microphone in Settings → Audio.`);
  }
}

// After a change in Settings → Audio, the beeps use the new speakers.
export function resetAudioOutput() {
  if (audioCtx) applyOutputToContext(audioCtx);
}

export class Recorder {
  constructor(stream) {
    this.stream = stream;
    this.chunks = [];
    this.mimeType = MIME_TYPES.find((t) => window.MediaRecorder?.isTypeSupported?.(t)) || '';
    const ac = ctx();
    this.source = ac.createMediaStreamSource(stream);
    this.analyser = ac.createAnalyser();
    this.analyser.fftSize = 1024;
    this.source.connect(this.analyser);
    this.buf = new Float32Array(this.analyser.fftSize);
  }

  level() {
    this.analyser.getFloatTimeDomainData(this.buf);
    let sum = 0;
    for (const v of this.buf) sum += v * v;
    return Math.min(1, Math.sqrt(sum / this.buf.length) * 4);
  }

  start() {
    this.chunks = [];
    this.rec = new MediaRecorder(this.stream, this.mimeType ? { mimeType: this.mimeType } : undefined);
    this.rec.ondataavailable = (e) => { if (e.data.size) this.chunks.push(e.data); };
    this.rec.start(250);
  }

  get state() { return this.rec?.state || 'inactive'; }

  pause() { if (this.rec?.state === 'recording') this.rec.pause(); }

  resume() { if (this.rec?.state === 'paused') this.rec.resume(); }

  // Throw away what was recorded so far (used when the speaking timer is reset).
  discard() {
    if (this.rec && this.rec.state !== 'inactive') {
      this.rec.ondataavailable = null;
      this.rec.onstop = null;
      this.rec.stop();
    }
    this.rec = null;
    this.chunks = [];
  }

  stop() {
    return new Promise((resolve) => {
      if (!this.rec || this.rec.state === 'inactive') return resolve(new Blob(this.chunks, { type: this.mimeType || 'audio/webm' }));
      this.rec.onstop = () => resolve(new Blob(this.chunks, { type: (this.mimeType || 'audio/webm').split(';')[0] }));
      this.rec.stop();
    });
  }

  close() {
    try { this.source.disconnect(); } catch { /* already closed */ }
    this.stream.getTracks().forEach((t) => t.stop());
  }
}
