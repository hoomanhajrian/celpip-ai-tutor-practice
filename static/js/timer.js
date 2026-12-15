// Wall-clock countdown (accurate even if the tab is throttled).
export class Countdown {
  constructor(seconds, { onTick, onDone } = {}) {
    this.total = seconds;
    this.onTick = onTick;
    this.onDone = onDone;
    this.startedAt = null;
    this.handle = null;
    this.finished = false;
  }

  start() {
    this.startedAt = Date.now();
    this.tick();
    this.handle = setInterval(() => this.tick(), 250);
    return this;
  }

  remaining() {
    if (this.startedAt == null) return this.total;
    return Math.max(0, this.total - (Date.now() - this.startedAt) / 1000);
  }

  elapsed() {
    if (this.startedAt == null) return 0;
    return Math.round((Date.now() - this.startedAt) / 1000);
  }

  tick() {
    const left = this.remaining();
    this.onTick?.(left);
    if (left <= 0 && !this.finished) {
      this.finished = true;
      this.stop();
      this.onDone?.();
    }
  }

  stop() {
    if (this.handle) clearInterval(this.handle);
    this.handle = null;
  }
}

// Counts up (used after the writing timer expires, if the user keeps going untimed).
export class Stopwatch {
  constructor() { this.startedAt = Date.now(); }
  elapsed() { return Math.round((Date.now() - this.startedAt) / 1000); }
}
