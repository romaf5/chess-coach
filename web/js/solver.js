// Runs one puzzle on a board: plays the opponent's moves and checks yours.
import { other, wait, sound, shake } from './util.js';

export class Solver {
  // `pause` is how long you see the position before the opponent's move.
  constructor(board, { onRight, onWrong, onSolved, pause = 320 }) {
    Object.assign(this, { board, onRight, onWrong, onSolved, pause });
    board.onMove = m => this.#moved(m);
  }

  async load(puzzle) {
    this.puzzle = puzzle;
    this.at = 1;
    this.busy = true;
    const id = (this.run = (this.run || 0) + 1);
    const opponent = puzzle.fen.split(' ')[1] === 'w' ? 'white' : 'black';
    this.color = other(opponent);
    this.board.set(puzzle.fen, { orientation: this.color });
    await wait(this.pause);
    if (id !== this.run) return;
    this.board.play(puzzle.moves[0]);
    this.board.allow(this.color);
    this.began = performance.now();
    this.busy = false;
  }

  get next() { return this.puzzle.moves[this.at]; }
  get ms() { return Math.round(performance.now() - this.began); }

  async #moved(move) {
    if (this.busy) return;
    const id = this.run;
    const right = move.lan === this.next || this.board.chess.isCheckmate();
    this.board.arrows(); this.board.mark();
    if (!right) {
      this.busy = true;
      sound.play('bad');
      this.board.mark({ wrong: [move.to] });
      this.board.glyph(move.to, 'wrong', '✕');
      shake(this.board.el);
      this.onWrong?.(move);
      return;
    }
    this.at++;
    if (this.at >= this.puzzle.moves.length || this.board.chess.isCheckmate()) {
      this.board.allow(null);
      this.board.mark({ right: [move.to] });
      this.board.glyph(move.to, 'right', '✓');
      sound.play('good');
      this.busy = true;
      return this.onSolved?.();
    }
    this.board.glyph(move.to, 'right', '✓');
    this.onRight?.(move);
    this.busy = true;
    await wait(260);
    if (id !== this.run) return;
    this.board.play(this.next);
    this.at++;
    this.busy = false;
  }

  // Take the wrong move back and let the player try again.
  async retry() {
    const id = this.run;
    await wait(550);
    if (id !== this.run) return;
    this.board.undo();
    this.board.mark();
    this.busy = false;
  }

  hint(level) {
    const uci = this.next;
    if (level > 1) this.board.arrows([[uci.slice(0, 2), uci.slice(2, 4)]]);
    else this.board.mark({ hint: [uci.slice(0, 2)] });
  }

  async reveal() {
    const id = ++this.run;
    this.busy = true;
    while (this.board.ucis.length > this.at) this.board.undo();
    this.board.allow(null);
    for (; this.at < this.puzzle.moves.length; this.at++) {
      await wait(650);
      if (id !== this.run) return;
      this.board.play(this.next);
    }
  }

  stop() { this.run = (this.run || 0) + 1; this.busy = true; this.board.allow(null); }
}
