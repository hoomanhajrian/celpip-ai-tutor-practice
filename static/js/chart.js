import { svg } from './dom.js';

// Small dependency-free line chart of levels (1-12) with a dashed target line.
const day = (iso) => new Date(iso).toLocaleDateString(undefined, { month: 'short', day: 'numeric' });

export function levelChart(series, { target = 9, height = 160 } = {}) {
  const W = 520, H = height, padL = 28, padR = 10, padT = 10, padB = 22;
  const yMin = 3, yMax = 12;
  const n = series.length;
  const x = (i) => padL + (n <= 1 ? (W - padL - padR) / 2 : (i * (W - padL - padR)) / (n - 1));
  const y = (v) => padT + ((yMax - Math.max(yMin, Math.min(yMax, v))) * (H - padT - padB)) / (yMax - yMin);

  const root = svg('svg', { viewBox: `0 0 ${W} ${H}`, class: 'chart', role: 'img', 'aria-label': 'Level history' });
  for (const v of [4, 6, 8, 10, 12]) {
    root.append(svg('line', { x1: padL, x2: W - padR, y1: y(v), y2: y(v), class: 'axis' }));
    root.append(svg('text', { x: 4, y: y(v) + 4 }, String(v)));
  }
  root.append(svg('line', { x1: padL, x2: W - padR, y1: y(target), y2: y(target), class: 'target' }));
  root.append(svg('text', { x: W - padR - 54, y: y(target) - 4 }, `target ${target}`));
  if (!n) return root;
  const d = series.map((p, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(p.level).toFixed(1)}`).join(' ');
  root.append(svg('path', { d, class: 'line' }));
  series.forEach((p, i) => {
    const dot = svg('circle', { cx: x(i), cy: y(p.level), r: 3.5, class: 'dot' });
    dot.append(svg('title', {}, `${day(p.date)}: level ${p.level}`));
    root.append(dot);
  });
  root.append(svg('text', { x: padL, y: H - 4 }, day(series[0].date)));
  if (n > 1) root.append(svg('text', { x: W - padR - 40, y: H - 4 }, day(series[n - 1].date)));
  return root;
}
