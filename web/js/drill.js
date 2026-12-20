// Shared by the openings, traps and bot pages: playing lines out on the board with the story beside them.
import { coach, fill, h, move as animate, wait } from './util.js';

export const ends = uci => [uci.slice(0, 2), uci.slice(2, 4)];
export const plural = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`;
export const numbered = (sans, i) => `${Math.floor(i / 2) + 1}${i % 2 ? '...' : '.'}${sans[i]}`;
export const written = sans => sans.map((san, i) => (i % 2 ? san : `${i / 2 + 1}.${san}`)).join(' ');
const NAMES = { p: 'pawn', n: 'knight', b: 'bishop', r: 'rook', q: 'queen', k: 'king' };

// A small still board for lists. Much lighter than a real one.
export function mini(fen, view = 'white') {
  const pieces = fen.split(' ')[0].split('/').flatMap((row, y) => {
    let x = 0;
    return [...row].flatMap(c => {
      if (c > '0' && c < '9') { x += Number(c); return []; }
      const at = view === 'white' ? [x, y] : [7 - x, 7 - y];
      x++;
      return h(`piece.${NAMES[c.toLowerCase()]}.${c < 'a' ? 'white' : 'black'}`, { style: `transform:translate(${at[0] * 100}%, ${at[1] * 100}%)` });
    });
  });
  return h('div.mini', { 'aria-hidden': 'true' }, h('div.cg-wrap', pieces));
}

// The steps of a lesson. A tick marks the ones you know.
export function tabs(items, pick) {
  const el = h('div.steps', { role: 'group', 'aria-label': 'Steps' }, items.map(([key, label]) => h('button', { onclick: () => pick(key), 'data-key': key }, label)));
  el.select = key => { for (const b of el.children) b.setAttribute('aria-pressed', String(b.dataset.key === key)); };
  el.known = key => { el.querySelector(`[data-key="${key}"]`)?.classList.add('known'); };
  return el;
}

// The moves so far, two per row.
export function moveList(el, sans) {
  const rows = [];
  for (let k = 0; k < sans.length; k += 2) rows.push(h('li', h('span.num', `${k / 2 + 1}.`), h('span', sans[k]), h('span', sans[k + 1] || '')));
  fill(el, h('ol', rows));
  el.scrollTop = el.scrollHeight;
}

// "Qg5 threatens the knight" reads as a sentence; a written note gets a colon.
const told = s => (!s.text ? h('strong', s.san) : /^[A-Z]/.test(s.text) ? [h('strong', `${s.san}: `), s.text] : [h('strong', s.san), ` ${s.text}`]);

// Plays out what happens after the wrong move that is on the board now.
// `v` is the server's verdict, `live()` says whether this page is still the current one.
export function punish(board, say, buttons, v, { live, retry, retryText = 'Try again', loser = 'You', extra = [] }) {
  const start = board.start, moves = [...board.ucis], { steps, cost, mate } = v.punishment;
  const damage = mate ? 'Checkmate.' : cost ? `${loser} ${loser === 'You' ? 'lose' : 'loses'} ${cost}.` : 'Nothing falls at once, but the position gets worse.';
  let run = 0, hurry = false;

  async function show() {
    const id = ++run, on = () => live() && id === run, list = h('ol.story');
    const rest = async ms => { for (const until = performance.now() + ms; !hurry && on() && performance.now() < until;) await wait(40); };
    hurry = false;
    board.show(start, moves);
    board.glyph(moves.at(-1).slice(2, 4), 'wrong', '✕');
    coach(say, mate || cost ? `${v.san} gets punished` : `${v.san} is a weak move`, v.why, 'bad', list);
    fill(buttons, h('button', { onclick: () => { hurry = true; } }, 'Skip to the end'));
    await rest(1000 + v.why.length * 14);
    for (const [i, s] of steps.entries()) {
      if (!on()) return;
      board.play(s.uci, hurry);
      board.arrows([[...ends(s.uci), i % 2 ? 'paleGrey' : 'red']]);
      const li = h('li', { class: i % 2 ? 'reply' : '' }, told(s));
      list.append(li);
      animate(li, [{ opacity: 0, transform: 'translateY(4px)' }, { opacity: 1, transform: 'none' }], 170);
      await rest(700 + s.text.length * 26);
    }
    if (!on()) return;
    list.after(h('p.damage', damage));
    fill(buttons, h('button.primary', { onclick: () => { run++; retry(moves.slice(0, -1)); } }, retryText), h('button', { onclick: show }, 'Show it again'),
      v.trap && h('a.button', { href: '#/traps/' + v.trap.id }, 'Learn this trap'), extra);
    buttons.firstChild.focus({ preventScroll: true });
  }
  show();
}
