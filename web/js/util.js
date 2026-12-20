// Small helpers shared by every page.

export async function api(path, body, method) {
  const res = await fetch('/api/' + path, body === undefined && !method ? {} : {
    method: method || 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = Array.isArray(data.detail) ? 'Please check what you entered.' : data.detail;
    throw new Error(detail || 'The server did not answer. Is it still running?');
  }
  return data;
}

// h('button.primary', {onclick}, 'Start') builds a DOM node. Text is always escaped.
export function h(tag, props, ...kids) {
  if (props instanceof Node || typeof props !== 'object' || props === null || Array.isArray(props)) {
    kids.unshift(props);
    props = {};
  }
  const [name, ...classes] = tag.split('.');
  const el = document.createElement(name || 'div');
  if (classes.length) el.className = classes.join(' ');
  for (const [k, v] of Object.entries(props)) {
    if (v === undefined || v === null || v === false) continue;
    if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else if (k === 'class') el.className += ' ' + v;
    else if (k === 'style') el.style.cssText = v;
    else if (k in el && k !== 'list' && typeof v !== 'string') el[k] = v;
    else el.setAttribute(k, v === true ? '' : v);
  }
  el.append(...kids.flat(3).filter(k => k !== null && k !== undefined && k !== false));
  return el;
}

export const rich = text => text.split(/\*\*(.+?)\*\*/).map((t, i) => (i % 2 ? h('strong', t) : t));

// Like Node.append / replaceChildren, but lists are flattened and "condition && node" works.
export function add(el, ...kids) {
  el.append(...kids.flat(3).filter(k => k !== null && k !== undefined && k !== false));
  return el;
}
export const fill = (el, ...kids) => add(el.replaceChildren() || el, ...kids);

const winter = () => 'festive' in document.documentElement.dataset;

// Set when the system asks for less motion.
export const still = matchMedia('(prefers-reduced-motion: reduce)');

let toastTimer;
export function toast(text) {
  const el = document.getElementById('toast');
  el.textContent = text;
  el.className = 'show';
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (el.className = ''), 4200);
}

export const wait = ms => new Promise(r => setTimeout(r, ms));
export const go = hash => { location.hash = hash; };
export const clockText = s => `${Math.floor(Math.max(0, s) / 60)}:${String(Math.floor(Math.max(0, s) % 60)).padStart(2, '0')}`;
export const evalText = (cp, mate) => (mate !== null && mate !== undefined ? (mate === 0 ? '#' : `M${Math.abs(mate)}`) : (cp > 0 ? '+' : cp < 0 ? '−' : '') + (Math.abs(cp) / 100).toFixed(1));
export const other = c => (c === 'white' ? 'black' : 'white');
export const cap = s => s[0].toUpperCase() + s.slice(1);

// Keyboard shortcuts for the current page; returns a cleanup function.
export function keys(map) {
  const handler = e => {
    if (e.target.matches('input, textarea, select') || e.ctrlKey || e.metaKey || e.altKey) return;
    const fn = map[e.key];
    if (fn && !(e.target.matches('button, a') && (e.key === 'Enter' || e.key === ' '))) { e.preventDefault(); fn(); }
  };
  document.addEventListener('keydown', handler);
  return () => document.removeEventListener('keydown', handler);
}

// Short synthesized sounds, so there are no audio files to load.
export const sound = {
  on: true,
  ctx: null,
  play(kind) {
    if (!this.on) return;
    if (kind === 'good' && winter()) return this.bells([[1175, 0, .5], [1568, .1, .8]]);
    try {
      this.ctx ||= new AudioContext();
      const notes = { move: [[180, 0, .05]], capture: [[130, 0, .07], [90, .02, .07]], good: [[520, 0, .09], [780, .09, .13]], bad: [[200, 0, .12], [150, .1, .16]] }[kind];
      for (const [freq, at, len] of notes) {
        const t = this.ctx.currentTime + at, osc = this.ctx.createOscillator(), gain = this.ctx.createGain();
        osc.type = kind === 'move' || kind === 'capture' ? 'triangle' : 'sine';
        osc.frequency.value = freq;
        gain.gain.setValueAtTime(.18, t);
        gain.gain.exponentialRampToValueAtTime(.001, t + len);
        osc.connect(gain).connect(this.ctx.destination);
        osc.start(t); osc.stop(t + len);
      }
    } catch { /* audio is optional */ }
  },
  // Small bells for the winter look: a tone and two overtones that ring out. Notes are [pitch, start, length].
  bells(notes, loud = .09) {
    if (!this.on || !navigator.userActivation?.hasBeenActive) return;
    try {
      this.ctx ||= new AudioContext();
      for (const [freq, at, len] of notes) for (const [times, share] of [[1, 1], [2.76, .3], [5.4, .1]]) {
        const t = this.ctx.currentTime + at, osc = this.ctx.createOscillator(), gain = this.ctx.createGain();
        osc.frequency.value = freq * times;
        gain.gain.setValueAtTime(loud * share, t);
        gain.gain.exponentialRampToValueAtTime(.0004, t + len / Math.sqrt(times));
        osc.connect(gain).connect(this.ctx.destination);
        osc.start(t); osc.stop(t + len);
      }
    } catch { /* audio is optional */ }
  },
  // The opening of "Shchedryk" by Mykola Leontovych, known in English as "Carol of the Bells".
  carol() {
    if (this.singing > performance.now()) return;
    this.singing = performance.now() + 4600;
    const beat = .36, notes = [];
    for (let bar = 0; bar < 4; bar++) {
      for (const [freq, at] of [[932, 0], [880, 1], [932, 1.5], [784, 2]]) notes.push([freq, (bar * 3 + at) * beat, .9]);
      notes.push([[392, 349, 311, 294][bar], bar * 3 * beat, 1.6]);
    }
    this.bells(notes, .07);
  },
};

export const LABELS = {
  book: ['Book', '≡'], best: ['Best', '★'], excellent: ['Excellent', '✓'], good: ['Good', '·'],
  inaccuracy: ['Inaccuracy', '?!'], mistake: ['Mistake', '?'], blunder: ['Blunder', '??'],
};
export const badge = kind => h(`span.badge.${kind}`, { title: LABELS[kind][0] }, LABELS[kind][1]);

// The coach's speech box used on every training page. A new message eases in.
export function coach(el, title, text, tone = '', ...extra) {
  const same = el.said === title + text;
  el.said = title + text;
  el.className = 'coach ' + tone;
  fill(el, title && h('h2', title), text && h('p', rich(text)), extra);
  if (!same) for (const part of el.children) move(part, [{ opacity: .2, transform: 'translateY(4px)' }, { opacity: 1, transform: 'none' }], 170);
}

// --- Motion. Everything here does nothing when the system asks for less of it.

const EASE = 'cubic-bezier(.2, .7, .2, 1)';
export const move = (el, frames, duration = 200, easing = EASE) => (still.matches ? null : el.animate(frames, { duration, easing }));
export const bump = el => move(el, [{ transform: 'scale(1)' }, { transform: 'scale(1.22)' }, { transform: 'scale(1)' }], 260);
export const shake = el => move(el, [0, -6, 5, -3, 2, 0].map(x => ({ transform: `translateX(${x}px)` })), 280, 'ease-out');

// Count a number up or down to its new value.
export function countTo(el, from, to, ms = 600) {
  if (still.matches || from === to) { el.textContent = to; return; }
  const began = performance.now();
  const tick = now => {
    const t = Math.min(1, (now - began) / ms);
    el.textContent = Math.round(from + (to - from) * (1 - (1 - t) ** 3));
    if (t < 1 && el.isConnected) requestAnimationFrame(tick); else el.textContent = to;
  };
  el.textContent = from;
  requestAnimationFrame(tick);
}

// A burst of confetti, kept for real wins: a record, a won game, a finished plan. In winter it is fireworks and bells.
export function celebrate(el) {
  if (winter()) sound.carol();
  if (still.matches) return;
  const r = el.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + Math.min(r.height / 2, 160);
  if (!winter()) return burst(x, y, ['var(--accent)', 'var(--brass)', 'var(--good)', 'var(--heat2)']);
  const shots = [[0, 0, ['#ffc94d', '#ffe39a']], [-.28, -50, ['#ff5a5f', '#ffb3b5']], [.28, -20, ['#6fb7ff', '#5fd38d']], [.05, -80, ['#ffc94d', '#ff5a5f', '#e9f1ff']]];
  shots.forEach(([dx, dy, colors], i) => setTimeout(() => burst(x + dx * r.width, Math.max(90, y + dy), colors, '.spark'), i * 380));
}

function burst(left, top, colors, kind = '') {
  for (let i = 0; i < 32; i++) {
    const bit = h('i.confetti' + kind, { style: `left:${left}px;top:${top}px;background:${colors[i % colors.length]}`, 'aria-hidden': 'true' });
    const angle = Math.random() * 2 * Math.PI, far = 70 + Math.random() * 170, x = Math.cos(angle) * far, y = Math.sin(angle) * far - 50, turn = Math.random() * 3 - 1.5;
    document.body.append(bit);
    move(bit, [{ transform: 'none', opacity: 1 }, { transform: `translate(${x}px, ${y}px) rotate(${turn}turn)`, opacity: 1, offset: .55 },
      { transform: `translate(${x * 1.1}px, ${y + 120}px) rotate(${turn * 1.6}turn)`, opacity: 0 }], 950 + Math.random() * 500).onfinish = () => bit.remove();
  }
}
