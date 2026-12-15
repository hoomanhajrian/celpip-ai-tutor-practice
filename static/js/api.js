async function request(method, url, body, isForm = false) {
  const opts = { method, headers: {} };
  if (body !== undefined) {
    if (isForm) opts.body = body;
    else { opts.headers['Content-Type'] = 'application/json'; opts.body = JSON.stringify(body); }
  }
  let res;
  try {
    res = await fetch(url, opts);
  } catch {
    throw new Error('Cannot reach the local server. Is it still running?');
  }
  if (!res.ok) {
    let detail = '';
    try { detail = (await res.json()).detail; } catch { /* not JSON */ }
    if (Array.isArray(detail)) detail = detail.map((d) => d.msg).join('; ');
    throw new Error(detail || `Request failed (${res.status})`);
  }
  return res.json();
}

export const api = {
  get: (url) => request('GET', url),
  post: (url, body = {}) => request('POST', url, body),
  put: (url, body) => request('PUT', url, body),
  patch: (url, body) => request('PATCH', url, body),
  del: (url) => request('DELETE', url),
  upload: (url, form) => request('POST', url, form, true),
};

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// Poll a background job until done. isActive() lets a view stop polling when the user navigates away.
export async function pollJob(jobId, onProgress, isActive = () => true) {
  for (;;) {
    const job = await api.get(`/api/jobs/${jobId}`);
    onProgress?.(job);
    if (job.status === 'done') return job.result;
    if (job.status === 'failed') throw new Error(job.error || 'The job failed.');
    if (!isActive()) return null;
    await sleep(1200);
  }
}

let specsCache = null;
export async function specs() {
  if (!specsCache) specsCache = await api.get('/api/specs');
  return specsCache;
}
