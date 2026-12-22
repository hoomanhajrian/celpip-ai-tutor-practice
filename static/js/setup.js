// "Download the speech models" from the app: Whisper (speech-to-text) and Kokoro (Listening voices).
import { api, pollJob } from './api.js';
import { h, toast } from './dom.js';

export function modelsDownload() {
  const status = h('small', { class: 'muted' });
  const btn = h('button', { class: 'primary small', onclick: start }, 'Download the speech models (about 580 MB)');
  async function start() {
    btn.disabled = true;
    status.textContent = 'Starting…';
    try {
      const { job_id: jobId } = await api.post('/api/setup/models');
      await pollJob(jobId, (job) => {
        status.textContent = `${job.message || 'Downloading…'} ${Math.round((job.progress || 0) * 100)}%`;
      }, () => btn.isConnected); // leaving the page doesn't stop the download
      if (btn.isConnected) {
        toast('The speech models are ready ✓', 'ok');
        window.dispatchEvent(new HashChangeEvent('hashchange'));
      }
    } catch (e) {
      btn.disabled = false;
      status.textContent = '';
      toast(`The download didn't finish: ${e.message}`, 'error');
    }
  }
  return h('div', { class: 'row' }, btn, status);
}
