// Wall-clock countdown (accurate even if the tab is throttled) that can be paused, resumed and reset.
export class Countdown {
  constructor(seconds, { onTick, onDone } = {}) {
    this.total = seconds;
    this.onTick = onTick;
    this.onDone = onDone;
    this.used = 0; // seconds counted before the current run (since the last reset)
    this.runStart = null; // Date.now() when the current run began; null while stopped
    this.activeBefore = 0; // running time from before the last reset
    this.handle = null;
    this.finished = false;
    this.listeners = new Set();
  }

  get running() { return this.runStart != null; }

  // 'ready' (full time, not started), 'running', 'paused' or 'done'.
  get state() {
    if (this.finished) return 'done';
    if (this.running) return 'running';
    return this.used > 0 ? 'paused' : 'ready';
  }

  onChange(fn) { this.listeners.add(fn); return () => this.listeners.delete(fn); }

  start() {
    if (this.running || this.finished) return this;
    this.runStart = Date.now();
    this.handle = setInterval(() => this.tick(), 250);
    this.changed();
    this.tick();
    return this;
  }

  pause() {
    if (!this.running) return this;
    this.used = Math.min(this.total, this.used + this.runSeconds());
    this.runStart = null;
    this.clear();
    this.tick();
    this.changed();
    return this;
  }

  // Back to the full time, stopped. Press start() to count again.
  reset() {
    this.activeBefore += this.used + this.runSeconds();
    this.used = 0;
    this.runStart = null;
    this.finished = false;
    this.clear();
    this.onTick?.(this.total);
    this.changed();
    return this;
  }

  // Halts the countdown (e.g. before moving on); same as pause.
  stop() { return this.pause(); }

  remaining() { return Math.max(0, this.total - this.used - this.runSeconds()); }

  // Seconds counted since the last reset.
  elapsed() { return Math.round(Math.min(this.total, this.used + this.runSeconds())); }

  // All running time, including time before any reset.
  totalActive() { return Math.round(this.activeBefore + this.used + this.runSeconds()); }

  tick() {
    const left = this.remaining();
    this.onTick?.(left);
    if (left <= 0 && !this.finished) {
      this.used = this.total;
      this.runStart = null;
      this.clear();
      this.finished = true;
      this.changed();
      this.onDone?.();
    }
  }

  runSeconds() { return this.running ? (Date.now() - this.runStart) / 1000 : 0; }

  clear() {
    if (this.handle) clearInterval(this.handle);
    this.handle = null;
  }

  changed() { this.listeners.forEach((fn) => fn(this.state)); }
}

// Counts up (used after the writing timer expires, if the user keeps going untimed).
export class Stopwatch {
  constructor() { this.startedAt = Date.now(); }
  elapsed() { return Math.round((Date.now() - this.startedAt) / 1000); }
}
