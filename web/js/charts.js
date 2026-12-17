// Small SVG charts: one hue, thin marks, a crosshair with a tooltip.
import { h } from './util.js';

const NS = 'http://www.w3.org/2000/svg';
function s(tag, attrs, ...kids) {
  const el = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs || {})) el.setAttribute(k, v);
  el.append(...kids);
  return el;
}

function niceTicks(lo, hi) {
  const step = [10, 20, 25, 50, 100, 200, 250, 500].find(x => (hi - lo) / x <= 4) || 1000;
  const out = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi; v += step) out.push(v);
  return out;
}

// points: [{y, title, detail}]. The x axis is the order of the points.
export function lineChart(points, { label, height = 200, unit = '' }) {
  const W = 640, H = height, L = 44, R = 46, T = 14, B = 24;
  const ys = points.map(p => p.y);
  let lo = Math.min(...ys), hi = Math.max(...ys);
  const pad = Math.max(10, (hi - lo) * .15);
  lo -= pad; hi += pad;
  const x = i => (points.length === 1 ? (L + W - R) / 2 : L + i * (W - L - R) / (points.length - 1));
  const y = v => T + (hi - v) * (H - T - B) / (hi - lo);
  const path = points.map((p, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)} ${y(p.y).toFixed(1)}`).join('');
  const last = points.length - 1;
  const cross = s('line', { class: 'cross', y1: T, y2: H - B, visibility: 'hidden' });
  const dot = s('circle', { class: 'dot', r: 5, visibility: 'hidden' });
  const tip = h('div.tip', { hidden: true });
  const svg = s('svg', { viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': `${label}: from ${ys[0]} to ${ys[last]}${unit}` },
    ...niceTicks(lo, hi).flatMap(v => [s('line', { class: 'grid', x1: L, x2: W - R, y1: y(v), y2: y(v) }), s('text', { x: L - 8, y: y(v) + 4, 'text-anchor': 'end' }, String(v))]),
    s('text', { x: x(0), y: H - 6, 'text-anchor': points.length > 1 ? 'start' : 'middle' }, points[0].title),
    ...(points.length > 1 ? [s('text', { x: x(last), y: H - 6, 'text-anchor': 'end' }, points[last].title)] : []),
    s('path', { class: 'line', d: path, pathLength: 1 }), cross,
    s('circle', { class: 'dot', r: 5, cx: x(last), cy: y(ys[last]) }),
    s('text', { class: 'end', x: x(last) + 10, y: y(ys[last]) + 4 }, ys[last] + unit), dot);
  const box = h('div.chart', svg, tip);
  box.addEventListener('pointermove', e => {
    const r = svg.getBoundingClientRect(), px = (e.clientX - r.left) / r.width * W;
    const i = Math.max(0, Math.min(last, Math.round((px - L) / ((W - L - R) / Math.max(1, last)))));
    for (const [k, v] of [['x1', x(i)], ['x2', x(i)], ['visibility', 'visible']]) cross.setAttribute(k, v);
    for (const [k, v] of [['cx', x(i)], ['cy', y(ys[i])], ['visibility', 'visible']]) dot.setAttribute(k, v);
    tip.hidden = false;
    tip.replaceChildren(h('strong', ys[i] + unit), h('span', points[i].title + (points[i].detail ? ' · ' + points[i].detail : '')));
    tip.style.left = Math.min(82, Math.max(18, x(i) / W * 100)) + '%';
  });
  box.addEventListener('pointerleave', () => { tip.hidden = true; cross.setAttribute('visibility', 'hidden'); dot.setAttribute('visibility', 'hidden'); });
  return box;
}

// White's winning chances over the game. Click to jump to a move.
// `first` is 1 when the game starts with Black to move; `mine(i)` says whose move i is.
export function evalGraph(plies, first, mine, onPick) {
  const W = 640, H = 110, n = plies.length;
  const x = i => (i + .5) * W / n, y = w => H - w / 100 * H;
  const top = plies.map((p, i) => `L${x(i).toFixed(1)} ${y(p.win).toFixed(1)}`).join('');
  const cursor = s('line', { class: 'cross', x1: 0, x2: 0, y1: 0, y2: H });
  const tip = h('div.tip', { hidden: true });
  const svg = s('svg', { viewBox: `0 0 ${W} ${H}`, preserveAspectRatio: 'none', role: 'img', 'aria-label': 'Who was winning, move by move. Light is White.' },
    s('rect', { class: 'black-area', width: W, height: H }),
    s('path', { class: 'white-area', d: `M0 ${H}L0 ${y(50)}${top}L${W} ${y(plies[n - 1].win).toFixed(1)}L${W} ${H}Z` }),
    s('line', { class: 'mid', x1: 0, x2: W, y1: H / 2, y2: H / 2 }), cursor);
  const marks = plies.map((p, i) => ['mistake', 'blunder'].includes(p.label) && mine(i)
    ? h('i.' + p.label, { style: `left:${x(i) / W * 100}%;top:${y(p.win) / H * 100}%` }) : null);
  const box = h('div.evalgraph', svg, marks, tip);
  const at = e => { const r = svg.getBoundingClientRect(); return Math.max(0, Math.min(n - 1, Math.floor((e.clientX - r.left) / r.width * n))); };
  box.addEventListener('click', e => onPick(at(e)));
  box.addEventListener('pointermove', e => {
    const i = at(e);
    tip.hidden = false;
    tip.replaceChildren(h('strong', `${Math.floor((i + first) / 2) + 1}${(i + first) % 2 ? '…' : '.'} ${plies[i].san}`), h('span', `White's chances ${Math.round(plies[i].win)}%`));
    tip.style.left = Math.min(84, Math.max(16, x(i) / W * 100)) + '%';
  });
  box.addEventListener('pointerleave', () => (tip.hidden = true));
  return { el: box, select: i => { cursor.style.transform = `translateX(${i < 0 ? 0 : x(i)}px)`; } };
}

// rows: [{name, value, text, title, href}] with value 0-100
export const bars = rows => h('div.bars', rows.map(r => h(r.href ? 'a' : 'div', { class: 'bar', href: r.href, title: r.title },
  h('span', r.name), h('i', h('b', { style: `width:${Math.max(r.value, 1)}%` })), h('em', r.text))));

export function heatmap(days) {
  const top = Math.max(8, ...days.map(d => d.n));
  const step = n => (n === 0 ? 0 : Math.min(4, 1 + Math.floor(n / top * 3.99)));
  return h('div.heat', { role: 'img', 'aria-label': `Training on ${days.filter(d => d.n).length} of the last ${days.length} days` },
    days.map(d => h('i', { class: 'h' + step(d.n), title: `${d.day}: ${d.n} exercise${d.n === 1 ? '' : 's'}` })));
}
