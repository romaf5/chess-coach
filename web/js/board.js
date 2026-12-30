// A chess board: Chessground for display, chess.js for the rules.
import { Chessground } from '/vendor/chessground.js';
import { Chess } from '/vendor/chess.js';
import { h, sound, still } from './util.js';

export { Chess };
export const START = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1';
const side = c => (c === 'w' ? 'white' : 'black');
const toMove = uci => ({ from: uci.slice(0, 2), to: uci.slice(2, 4), promotion: uci[4] });
const ends = uci => (uci ? [uci.slice(0, 2), uci.slice(2, 4)] : null);
const PIECES = { q: 'queen', r: 'rook', b: 'bishop', n: 'knight' };
// Extra arrow colours. `rim` goes under another arrow, so it stands out on light and dark squares.
const BRUSHES = {
  orange: { key: 'or', color: '#ff8a00', opacity: 1, lineWidth: 11 },
  violet: { key: 'vi', color: '#5b2bd6', opacity: 1, lineWidth: 11 },
  safe: { key: 'sa', color: '#1a7a43', opacity: 1, lineWidth: 11 },
  blunder: { key: 'bl', color: '#c62a20', opacity: 1, lineWidth: 11 },
  rim: { key: 'rim', color: '#fff', opacity: 1, lineWidth: 16 },
};

export class Board {
  constructor({ orientation = 'white', onMove, evalBar = false, coordinates = true } = {}) {
    this.onMove = onMove;
    this.who = null;
    this.chess = new Chess();
    this.start = START;
    this.ucis = [];
    this.inner = h('div.cg');
    this.bar = evalBar ? h('div.evalbar', h('div.fill'), h('span')) : null;
    this.el = h('div.board', this.bar, h('div.square', this.inner));
    this.ground = Chessground(this.inner, {
      orientation, coordinates, animation: { enabled: !still.matches, duration: 200 },
      premovable: { enabled: false },
      movable: { free: false, color: undefined, events: { after: (a, b) => this.#dropped(a, b) } },
      drawable: { enabled: true, defaultSnapToValidMove: true, brushes: BRUSHES },
    });
    this.#turned();
    this.inner.addEventListener('pointerdown', e => this.onSquare && e.button === 0 && this.onSquare(this.squareAt(e)));
  }

  get fen() { return this.chess.fen(); }
  get turn() { return side(this.chess.turn()); }
  get orientation() { return this.ground.state.orientation; }

  squareAt(e) {
    const r = this.inner.getBoundingClientRect();
    let x = Math.min(7, Math.max(0, Math.floor((e.clientX - r.left) / r.width * 8)));
    let y = Math.min(7, Math.max(0, Math.floor((e.clientY - r.top) / r.height * 8)));
    if (this.orientation === 'white') y = 7 - y; else x = 7 - x;
    return 'abcdefgh'[x] + (y + 1);
  }

  // Load a position. `who` is the side the user may move ('white', 'black', 'both' or null).
  // A new position appears at once; pass `slide` if it is one move away from the current one.
  set(fen = START, { orientation, who = null, slide = false } = {}) {
    this.#load(fen, who);
    if (orientation && orientation !== this.orientation) this.flip();
    this.#draw(slide);
  }

  // Show the position after `moves`, played from `fen`. Stepping one move forward or back
  // slides that piece. Any longer jump appears at once, so the whole board never flies around.
  show(fen, moves, who = null) {
    const was = this.ucis, step = fen === this.start && Math.abs(moves.length - was.length) === 1
      && moves.slice(0, was.length).every((uci, i) => uci === was[i]);
    if (step) this.#load(null, who); else this.#load(fen, who);
    if (moves.length < this.ucis.length) this.#back();
    let move = null;
    for (const uci of moves.slice(this.ucis.length)) if (!(move = this.#push(uci))) break;
    if (step && move) sound.play(move.captured ? 'capture' : 'move');
    this.#draw(step);
  }

  #load(fen, who) {
    if (fen) {
      this.chess = new Chess(fen, { skipValidation: true });
      this.start = fen;
      this.ucis = [];
    }
    this.who = who;
    this.only = null;
    this.arrows(); this.mark(); this.glyph();
  }

  #push(uci) {
    let move;
    try { move = this.chess.move(toMove(uci)); } catch { return null; }
    this.ucis.push(move.lan);
    return move;
  }

  #back() { return this.chess.undo() && this.ucis.pop(); }

  // `only` limits the moves to a list like ['e2e4', 'g1f3'].
  allow(who, only = null) { this.who = who; this.only = only; this.#draw(); }

  // Play a move given as "e2e4" / "e7e8q". Returns the chess.js move, or null if illegal.
  play(uci, quiet = false) {
    const move = this.#push(uci);
    if (!move) return null;
    this.glyph();
    if (!quiet) sound.play(move.captured ? 'capture' : 'move');
    this.#draw();
    return move;
  }

  undo() { if (this.#back()) { this.glyph(); this.#draw(); } }

  // The game so far, in the form the server expects.
  position() { return { start: this.start, moves: [...this.ucis] }; }

  arrows(list = []) {
    this.ground.setAutoShapes(list.map(([orig, dest, brush = 'green']) => ({ orig, dest, brush })));
  }

  mark(map = {}) {
    const custom = new Map(Object.entries(map).flatMap(([cls, squares]) => squares.map(s => [s, cls])));
    this.ground.set({ highlight: { custom } });
  }

  flip() { this.ground.toggleOrientation(); this.#rebuilt(); this.#turned(); }

  redrawAll() { this.ground.redrawAll(); this.#rebuilt(); }

  // Chessground rebuilds the board's elements on a flip. A redraw it scheduled just before still
  // draws the arrows into the old elements and then counts them as drawn, so the new board shows
  // none. Drawing once more after that redraw puts them on the board that is on screen.
  #rebuilt() {
    requestAnimationFrame(() => {
      const { state } = this.ground;
      if (state.dom.destroyed) return;
      state.drawable.prevSvgHash = '';
      state.dom.redrawNow();
    });
  }

  #turned() {
    this.bar?.classList.toggle('flipped', this.orientation === 'black');
    if (this.badge) this.#pin();
  }

  // Pin a small symbol to a square: how good the move there was.
  glyph(square, kind, text) {
    this.badge?.remove();
    this.badge = square ? h('i.glyph.' + kind, { 'aria-hidden': 'true' }, text) : null;
    if (!square) return;
    this.badge.square = square;
    this.#pin();
    this.inner.parentNode.append(this.badge);
  }

  #pin() {
    const [file, rank] = this.badge.square, white = this.orientation === 'white';
    this.badge.style.left = ((white ? 'abcdefgh' : 'hgfedcba').indexOf(file) + 1) * 12.5 + '%';
    this.badge.style.top = (white ? 8 - rank : rank - 1) * 12.5 + '%';
  }

  eval(cp, mate, win) {
    if (!this.bar) return;
    this.bar.firstChild.style.height = win + '%';
    this.bar.lastChild.textContent = mate !== null && mate !== undefined ? (mate ? 'M' + Math.abs(mate) : '#') : (Math.abs(cp) / 100).toFixed(1);
    this.bar.classList.toggle('black-ahead', win < 50);
  }

  #draw(slide = true) {
    this.inner.querySelector('.promote')?.remove();
    // Chessground slides every piece whose square changed, so only let it when one move was made.
    const { animation } = this.ground.state;
    if (!slide) { animation.current = undefined; animation.enabled = false; }
    const dests = new Map();
    const mine = this.who === 'both' || this.who === this.turn;
    if (mine) for (const m of this.chess.moves({ verbose: true })) {
      if (this.only && !this.only.some(uci => uci.startsWith(m.from + m.to))) continue;
      dests.set(m.from, [...(dests.get(m.from) || []), m.to]);
    }
    this.ground.set({
      fen: this.chess.fen(), turnColor: this.turn, lastMove: ends(this.ucis.at(-1)) || undefined,
      check: this.chess.inCheck() ? this.turn : false, selected: undefined,
      movable: { color: mine ? this.turn : undefined, dests },
    });
    animation.enabled = !still.matches;
  }

  async #dropped(from, to) {
    const piece = this.chess.get(from);
    let promotion = '';
    if (piece?.type === 'p' && (to[1] === '8' || to[1] === '1')) {
      promotion = await this.#askPromotion(to, side(piece.color));
      if (!promotion) return this.#draw();
    }
    const move = this.play(from + to + promotion);
    if (move) this.onMove?.(move);
  }

  #askPromotion(to, color) {
    return new Promise(done => {
      const file = 'abcdefgh'.indexOf(to[0]), left = (this.orientation === 'white' ? file : 7 - file) * 12.5;
      const top = (to[1] === '8') === (this.orientation === 'white');
      const close = v => { box.remove(); done(v); };
      const box = h('div.promote', { onclick: e => { e.stopPropagation(); close(''); } },
        h('div.choices', { style: `left:${left}%;${top ? 'top:0' : 'bottom:0'}` },
          Object.entries(PIECES).map(([k, n]) => h('button', { 'aria-label': n, onclick: e => { e.stopPropagation(); close(k); } }, h('piece.' + n + '.' + color)))));
      this.inner.append(box);
    });
  }

  destroy() { this.ground.destroy(); }
}

// The names of a list of moves, like "Nf3".
export function sans(fen, ucis) {
  const chess = new Chess(fen, { skipValidation: true });
  return ucis.map(uci => { try { return chess.move(toMove(uci)).san; } catch { return '?'; } });
}

// Standard page layout: board on the left, panel on the right.
export function stage(root, board, ...panel) {
  const side = h('div.panel', panel);
  root.append(h('div.stage', h('div.boardcol', board.el), side));
  board.redrawAll();
  return side;
}
