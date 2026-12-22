// The spell checker keeps the underlines of words an edit didn't touch. Run by tests/test_frontend.py.
import assert from 'node:assert/strict';
import { shiftSpans } from '../../static/js/spellcheck.js';

const span = (text, word, from = 0) => { const start = text.indexOf(word, from); return { start, end: start + word.length, word }; };

let text = 'I recieve teh mail';
const spans = [span(text, 'recieve'), span(text, 'teh')];

// Typing at the start moves both underlines along.
let next = `Yes, ${text}`;
assert.deepEqual(shiftSpans(spans, text, next), [span(next, 'recieve'), span(next, 'teh')]);

// Typing at the end keeps both where they are.
next = `${text} today`;
assert.deepEqual(shiftSpans(spans, text, next), spans);

// Changing a misspelled word drops its underline until the next check; the other one stays.
next = 'I receive teh mail';
assert.deepEqual(shiftSpans(spans, text, next), [span(next, 'teh')]);

// A letter typed onto the end of a word changes the word: its underline goes.
next = 'I recieves teh mail';
assert.deepEqual(shiftSpans(spans, text, next), [span(next, 'teh')]);

// A space or comma typed after a word doesn't.
next = 'I recieve, teh mail';
assert.deepEqual(shiftSpans(spans, text, next), [span(next, 'recieve'), span(next, 'teh')]);

// Deleting text between the words moves the second one back.
text = 'I recieve very teh mail';
const two = [span(text, 'recieve'), span(text, 'teh')];
next = 'I recieve teh mail';
assert.deepEqual(shiftSpans(two, text, next), [span(next, 'recieve'), span(next, 'teh')]);

// Joining two words (deleting the space between them) drops both.
next = 'I recieveteh';
assert.deepEqual(shiftSpans([span('I recieve teh', 'recieve'), span('I recieve teh', 'teh')], 'I recieve teh', next), []);

console.log('spellcheck ok');
