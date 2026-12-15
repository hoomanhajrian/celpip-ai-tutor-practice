// Countdown: start, pause, resume, reset and finishing, with a fake clock. Run by tests/test_frontend.py.
import assert from 'node:assert/strict';
import { Countdown } from '../../static/js/timer.js';

let now = 1_000_000;
Date.now = () => now;
const advance = (s) => { now += s * 1000; };

const ticks = [];
let done = 0;
const states = [];
const c = new Countdown(60, { onTick: (l) => ticks.push(l), onDone: () => { done += 1; } });
c.onChange((s) => states.push(s));
assert.equal(c.state, 'ready');
assert.equal(c.remaining(), 60);

c.start();
assert.equal(c.state, 'running');
advance(10);
assert.equal(c.remaining(), 50);

c.pause();
assert.equal(c.state, 'paused');
advance(100); // time passes while paused: not counted
assert.equal(c.remaining(), 50);
assert.equal(c.elapsed(), 10);

c.start(); // resume
advance(5);
assert.equal(c.remaining(), 45);
assert.equal(c.totalActive(), 15);

c.reset();
assert.equal(c.state, 'ready');
assert.equal(c.remaining(), 60);
assert.equal(ticks.at(-1), 60, 'reset shows the full time');
assert.equal(c.elapsed(), 0);
assert.equal(c.totalActive(), 15, 'time before the reset still counts as time spent');
advance(30); // not running after a reset
assert.equal(c.remaining(), 60);

c.start();
advance(61);
c.tick();
assert.equal(c.state, 'done');
assert.equal(done, 1);
assert.equal(c.remaining(), 0);
c.tick();
assert.equal(done, 1, 'onDone runs once');
c.start();
assert.equal(c.state, 'done', 'a finished timer only restarts after a reset');

c.reset();
c.start();
advance(60);
c.tick();
assert.equal(done, 2, 'after a reset the timer can finish again');
assert.deepEqual(states.slice(0, 4), ['running', 'paused', 'running', 'ready']);
c.stop();
console.log('timer tests passed');
