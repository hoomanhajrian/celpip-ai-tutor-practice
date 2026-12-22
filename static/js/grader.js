// Which model graded a result (or wrote a task), in words, and how much each mistake matters.
import { fmtDate, h } from './dom.js';

const VIA = { claude: 'the Claude API', claude_code: 'Claude Code', antigravity: 'Google Antigravity' };
const EFFORT = { low: 'Low', medium: 'Medium', high: 'High', xhigh: 'Extra high', max: 'Max' };
const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);

// "claude-sonnet-5-5" → "Claude Sonnet 5.5"; "gemini-4-hydrogen-high" → "Gemini 4 Hydrogen (High)".
export function modelName(id) {
  if (!id) return 'an unknown model';
  if (id.startsWith('antigravity')) return 'Gemini (your account\'s default model)';
  let m = /^claude-([a-z]+)-(\d+)(?:-(\d+))?$/.exec(id);
  if (m) return `Claude ${cap(m[1])} ${m[2]}${m[3] ? `.${m[3]}` : ''}`;
  m = /^gemini-(?:(\d+(?:\.\d+)?)-)?([a-z][a-z-]*?)-(low|medium|high|xhigh|max)$/.exec(id);
  if (m) return `Gemini ${m[1] ? `${m[1]} ` : ''}${m[2].split('-').map(cap).join(' ')} (${EFFORT[m[3]]})`;
  return id;
}

// A model ID worth showing next to its name (not the placeholder for "the account's default model").
const realId = (id) => !!id && !id.startsWith('antigravity');

export const gradedBy = (r) => `${modelName(r.model)}${VIA[r.provider] ? ` through ${VIA[r.provider]}` : ''}`;

// Under a Writing or Speaking result.
export function graderNote(r, attempt) {
  const passes = r.passes > 1 ? ` It graded your answer ${r.passes} times independently and the app took the median of each score.` : '';
  const others = (r.models || []).filter((m) => m !== r.model);
  return h('p', { class: 'grader-note muted' },
    h('strong', {}, 'Graded by '), `${gradedBy(r)}`, realId(r.model) ? h('span', { class: 'mono' }, ` (${r.model})`) : null,
    others.length ? `, with ${others.map(modelName).join(', ')} on some passes` : '',
    `, on ${fmtDate(attempt.created_at)}.${passes} Levels are estimates, not official CELPIP scores.`);
}

// Under a Reading or Listening result: scored by the answer key, not by a model.
export function scoredNote(attempt) {
  const by = attempt.task?.payload?.generated_by;
  return h('p', { class: 'grader-note muted' },
    h('strong', {}, 'Scored automatically '), 'against the answer key: no AI grading is involved.',
    by ? ` The questions were written by ${gradedBy(by)}` : ' ',
    by && realId(by.model) ? h('span', { class: 'mono' }, ` (${by.model})`) : null,
    by ? ', and every answer was checked by a second, independent pass before you saw them.' : '');
}

// How much fixing a mistake would raise the score.
export const IMPACT = {
  high: { label: 'Big effect', cls: 'bad', group: 'Fix these first: they cost you the most' },
  medium: { label: 'Some effect', cls: 'warn', group: 'Worth fixing' },
  low: { label: 'Minor', cls: '', group: 'Minor slips: fix them, but they rarely change a level' },
  null: { label: 'Not rated', cls: '', group: 'Not rated (graded before the app rated mistakes)' },
};
export const impactOf = (m) => IMPACT[m.impact] || IMPACT.null;
export const impactBadge = (m) => h('span', { class: `badge impact ${impactOf(m).cls}`, title: 'How much fixing it would raise your score' }, impactOf(m).label);
