import { add, api, h, fill, coach, sound, wait, keys, shake, celebrate } from '../util.js';
import { Board, stage } from '../board.js';

export default async function learn(root, [id]) {
  const { lessons, themes } = await api('lessons');
  const index = lessons.findIndex(l => l.id === id);
  if (index < 0) {
    const next = lessons.find(l => !l.done);
    add(root, h('h1', 'Lessons'), h('p.lead', 'Short and in order. Each one takes about five minutes and ends with matching puzzles.'),
      h('ol.plan.numbered', lessons.map((l, i) => h('li', { class: l.done ? 'done' : l === next ? 'next' : '' }, h('a', { href: '#/learn/' + l.id }, h('span.tick', l.done ? '✓' : i + 1), h('span.what', h('strong', l.name), h('small', l.why)))))),
      h('h2', 'Learn from the masters'), h('div.cards', h('a.card', { href: '#/trainers/classics' }, h('strong', 'Guess the move'), h('span', 'Five famous attacking games, played from the winner\'s side.'))));
    return;
  }
  const lesson = lessons[index], board = new Board(), say = h('div.coach'), buttons = h('div.row'), dots = h('div.dots', lesson.pages.map(() => h('i')));
  let at = 0;

  function show() {
    const p = lesson.pages[at];
    [...dots.children].forEach((dot, i) => { dot.className = i === at ? 'on' : i < at ? 'past' : ''; });
    if (p.fen) {
      const color = p.fen.split(' ')[1] === 'w' ? 'white' : 'black';
      board.set(p.fen, { orientation: color, who: p.find ? color : null });
      board.arrows(p.arrows || []);
    } else if (!at || !lesson.pages[at - 1].fen) board.set(lesson.pages.find(x => x.fen)?.fen);
    coach(say, '', p.text || `**${p.ask}**`);
    fill(buttons);
    if (p.find) fill(buttons, h('button', { onclick: () => coach(say, 'Hint', p.hint, 'warn') }, 'Hint'));
    else if (p.ask) fill(buttons, h('div.answers', p.options.map((o, i) => h('button', { onclick: () => answer(p, i) }, o))));
    else advance();
  }
  function answer(p, i) {
    const ok = i === p.answer;
    sound.play(ok ? 'good' : 'bad');
    coach(say, ok ? 'Right' : 'Not quite', p.good, ok ? 'good' : 'bad');
    advance();
  }
  function advance() {
    const last = at === lesson.pages.length - 1;
    fill(buttons, at > 0 && h('button', { onclick: () => { at--; show(); } }, 'Back'), h('button.primary', { onclick: last ? done : () => { at++; show(); } }, last ? 'Finish lesson' : 'Continue'));
    buttons.lastChild.focus({ preventScroll: true });
  }
  board.onMove = async move => {
    const p = lesson.pages[at];
    board.arrows();
    if (p.find.includes(move.lan) || board.chess.isCheckmate()) { board.allow(null); sound.play('good'); board.glyph(move.to, 'right', '✓'); coach(say, move.san, p.good, 'good'); return advance(); }
    sound.play('bad'); board.glyph(move.to, 'wrong', '✕'); shake(board.el);
    coach(say, `Not ${move.san}`, p.hint, 'bad');
    await wait(500); board.undo();
  };
  async function done() {
    await api(`lessons/${lesson.id}/done`, {});
    const next = lessons[index + 1];
    coach(say, 'Lesson done', 'Lock it in with a few puzzles on the same idea.', 'good');
    celebrate(say);
    fill(buttons, h('div.answers', lesson.practice.map((t, i) => h('a.button', { class: i ? '' : 'primary', href: '#/puzzles/theme/' + t }, 'Practice: ' + themes[t])), next && h('a.button', { href: '#/learn/' + next.id }, 'Next lesson: ' + next.name)));
  }
  stage(root, board, h('h1', lesson.name), dots, say, buttons);
  show();
  const off = keys({ f: () => board.flip() });
  return () => { off(); board.destroy(); };
}
