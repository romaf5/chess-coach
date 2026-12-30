import { add, api, h, fill, coach, keys, other, wait, sound, shake } from '../util.js';
import { Board, stage, Chess } from '../board.js';

export default async function trainers(root, [kind, arg]) {
  if (kind === 'blunder') return blunder(root);
  if (kind === 'visualize') return visualize(root);
  if (kind === 'finish') return finish(root);
  if (kind === 'classics') return arg ? guess(root, arg) : classics(root);
  const card = (href, title, text) => h('a.card', { href }, h('strong', title), h('span', text));
  add(root, h('h1', 'Trainers'), h('p.lead', 'Puzzles tell you there is something to find. These train the skills around that: staying safe, seeing ahead, and winning what is already won.'),
    h('div.cards',
      card('#/trainers/blunder', 'Blunder preventer', 'Two moves from a real game. One of them was a blunder. Pick the safe one.'),
      card('#/trainers/finish', 'Finish the win', 'You are clearly ahead. Bring it home against a bot.'),
      card('#/trainers/visualize', 'See ahead', 'The next moves are only described. Keep the position in your head and find the follow-up.'),
      card('#/puzzles/theme/defensiveMove', 'Defender', 'You are under pressure. Find the move that holds.'),
      card('#/trainers/classics', 'Guess the move', 'Play famous games from the winner\'s seat.')));
}

async function blunder(root) {
  const board = new Board(), say = h('div.coach'), choices = h('div.choices2'), after = h('div'), tally = h('p.muted.small');
  let d, done = false, right = 0, total = 0, run = 0, ahead = null;
  const COLORS = ['orange', 'violet'];
  // Each move as an arrow on a white rim. `brushes` gives each option's colour; null leaves it out.
  const draw = brushes => {
    const shown = d.options.map((o, i) => [o, brushes[i]]).filter(([, b]) => b);
    board.arrows([...shown.map(([o]) => [o.uci.slice(0, 2), o.uci.slice(2, 4), 'rim']), ...shown.map(([o, b]) => [o.uci.slice(0, 2), o.uci.slice(2, 4), b])]);
  };

  async function load() {
    const id = ++run;
    fill(after); fill(choices);
    coach(say, 'Looking for a position…', '');
    d = await ahead || await api('trainers/blunder');
    if (id !== run) return;
    ahead = api('trainers/blunder').catch(() => null); // the engine needs a moment, so start on the next one
    done = false;
    const color = d.fen.split(' ')[1] === 'w' ? 'white' : 'black';
    board.set(d.fen, { orientation: color });
    board.allow(color, d.options.map(o => o.uci));
    draw(COLORS);
    coach(say, `You are ${color === 'white' ? 'White' : 'Black'}. Which move is safe?`, 'One of the two arrows is a real blunder. For each, imagine it played and look at your opponent\'s checks and captures. Then play the safe one, or pick its button.');
    fill(choices, d.options.map((o, i) => h('button', {
      class: 'opt' + i, onclick: () => pick(i),
      onpointerenter: () => !done && draw(COLORS.map((c, k) => k === i ? c : null)),
      onpointerleave: () => !done && draw(COLORS),
    }, h('i', { 'aria-hidden': 'true' }), o.san)));
  }
  board.onMove = move => {
    const i = d.options.findIndex(o => o.uci.startsWith(move.from + move.to));
    if (i >= 0) pick(i);
  };
  async function pick(i) {
    if (done) return;
    done = true; total++;
    board.allow(null);
    const chosen = d.options[i], bad = d.options.find(o => o.blunder), good = d.options.find(o => !o.blunder), ok = !chosen.blunder;
    right += ok;
    sound.play(ok ? 'good' : 'bad');
    if (!ok) shake(board.el);
    api('trainers/blunder/result', { ok, pid: d.pid });
    draw(d.options.map(o => o.blunder ? 'blunder' : 'safe'));
    coach(say, ok ? `Right. ${good.san} is safe.` : `${bad.san} is the blunder`, `After ${bad.san}: ${bad.text}`, ok ? 'good' : 'bad');
    [...choices.children].forEach((b, k) => { b.disabled = true; b.classList.add(d.options[k].blunder ? 'is-bad' : 'is-good'); });
    fill(after, h('dl.lines', h('dt', `How ${bad.san} is punished`), h('dd', bad.line), h('dt', `Why ${good.san} works`), h('dd', good.text)),
      h('div.row', h('button.primary', { onclick: load }, 'Next'), h('button', { onclick: () => show(bad) }, 'Show the punishment')));
    tally.textContent = `${right} of ${total} right`;
    after.querySelector('button').focus({ preventScroll: true });
  }
  async function show(o) {
    const id = ++run;
    board.set(d.fen); board.play(o.uci);
    const c = new Chess(board.fen);
    for (const san of o.line.split(' ').filter(t => !/^\d+\./.test(t))) {
      await wait(750);
      if (id !== run) return;
      const m = c.move(san); board.play(m.lan);
    }
  }
  stage(root, board, h('h1', 'Blunder preventer'), say, choices, after, tally);
  board.el.classList.add('vivid');
  await load();
  const off = keys({ 1: () => pick(0), 2: () => pick(1) });
  return () => { run++; off(); board.destroy(); };
}

async function finish(root) {
  const board = new Board(), say = h('div.coach'), buttons = h('div.row');
  async function load() {
    coach(say, 'Looking for a position…', ''); fill(buttons);
    const d = await api('trainers/finish');
    board.set(d.fen, { orientation: d.color });
    coach(say, `You are ${d.color === 'white' ? 'White' : 'Black'} and winning`, `The engine says you are worth about **${d.pawns} pawns** more. Trade pieces, avoid counterplay, and finish the job.`);
    fill(buttons, h('a.button.primary', { href: `#/play?from=finish&color=${d.color}&fen=${encodeURIComponent(d.fen)}` }, 'Play it out'), h('button', { onclick: load }, 'Another position'));
  }
  stage(root, board, h('h1', 'Finish the win'), say, buttons);
  await load();
  return () => board.destroy();
}

async function visualize(root) {
  const board = new Board(), say = h('div.coach'), told = h('p.told'), after = h('div'), tally = h('p.muted.small');
  let hidden = 1, d, from = null, done = true, right = 0, total = 0;

  async function load() {
    fill(after); told.textContent = '';
    d = await api('trainers/visualize?hidden=' + hidden);
    done = false; from = null;
    board.set(d.fen, { orientation: d.color });
    told.textContent = d.told;
    coach(say, `Then ${d.color === 'white' ? 'White' : 'Black'} plays what?`, 'The board does not show these moves. Play them in your head, then click the square your piece **moves from** and the square it **goes to**.');
  }
  board.onSquare = sq => {
    if (done) return;
    if (!from) { from = sq; board.mark({ hint: [sq] }); return; }
    if (from === sq) { from = null; board.mark(); return; }
    const uci = from + sq, ok = d.answer.startsWith(uci) || d.mates.some(m => m.startsWith(uci));
    done = true; total++; right += ok;
    sound.play(ok ? 'good' : 'bad');
    api('trainers/visualize/result', { ok, pid: d.pid });
    board.set(d.after); board.play(d.answer, true);
    board.glyph(d.answer.slice(2, 4), ok ? 'right' : 'wrong', ok ? '✓' : '✕');
    coach(say, ok ? `Yes, ${d.san}` : `It was ${d.san}`, `${d.san} ${d.text}.`, ok ? 'good' : 'bad');
    fill(after, h('button.primary', { onclick: load }, 'Next'));
    after.firstChild.focus({ preventScroll: true });
    tally.textContent = `${right} of ${total} right`;
  };
  stage(root, board, h('div.head', h('h1', 'See ahead'), h('label.inline', 'Hidden moves', h('select', { onchange: e => { hidden = Number(e.target.value); load(); } }, h('option', { value: '1' }, '1'), h('option', { value: '3' }, '3')))), told, say, after, tally);
  await load();
  return () => board.destroy();
}

async function classics(root) {
  const list = await api('classics');
  add(root, h('h1', 'Guess the move'), h('p.lead', 'You sit in the winner\'s chair. Find each move before you see it. Good alternatives count too.'),
    h('div.cards', list.map(c => h('a.card', { href: '#/trainers/classics/' + c.id }, h('strong', c.name), h('span', c.about), h('small', `${c.players}, ${c.year}`)))));
}

async function guess(root, id) {
  const g = (await api('classics')).find(c => c.id === id);
  const board = new Board(), say = h('div.coach'), buttons = h('div.row'), tally = h('p.muted.small');
  let i = 0, points = 0, asked = 0, alive = true, missed = false, judging = false;
  board.set(undefined, { orientation: g.side });

  async function advance() {
    fill(buttons);
    while (i < g.moves.length && (i < g.from || board.turn !== g.side)) {
      await wait(i < g.from ? 260 : 450);
      if (!alive) return;
      board.play(g.moves[i++].uci);
    }
    if (i >= g.moves.length) {
      coach(say, 'Checkmate', `You found ${points} of ${asked} moves. ${g.about}`, 'good');
      api('trainers/classic/result', { ok: true });
      return fill(buttons, h('a.button.primary', { href: '#/trainers/classics' }, 'More games'), h('a.button', { href: `#/analysis?moves=${g.moves.map(m => m.uci).join(',')}` }, 'Analyze this game'));
    }
    missed = false;
    board.allow(g.side);
    coach(say, 'Your move', `${g.players.split(' vs')[0]} found something strong here.`);
    fill(buttons, h('button', { onclick: reveal }, 'Show the move'));
  }
  async function reveal() { if (judging) return; asked++; missed = true; show(`The game went ${g.moves[i].san}`, ''); }
  async function show(title, text, tone) {
    board.allow(null);
    const m = g.moves[i++];
    if (board.ucis.length < i) board.play(m.uci);
    coach(say, title, text, tone);
    tally.textContent = `${points} of ${asked} found`;
    await wait(1200);
    if (alive) advance();
  }
  board.onMove = async move => {
    const target = g.moves[i];
    if (move.lan === target.uci || board.chess.isCheckmate() && i === g.moves.length - 1) { asked++; points++; sound.play('good'); board.glyph(move.to, 'right', '✓'); return show(`${target.san}, exactly`, '', 'good'); }
    board.allow(null);
    judging = true;
    const v = await api('play/judge', board.position()).finally(() => { judging = false; });
    board.undo();
    if (['best', 'excellent', 'good'].includes(v.label)) { asked++; points++; return show(`${v.san} is good too`, `The game went ${target.san}.`, 'good'); }
    coach(say, `${v.san} is not it`, v.why, 'bad');
    if (missed) { asked++; return show(`The game went ${target.san}`, v.why, 'bad'); }
    missed = true;
    board.allow(g.side);
  };
  stage(root, board, h('h1', g.name), h('p.muted', `${g.players}, ${g.year}`), say, buttons, tally);
  coach(say, 'The opening', 'Watch the first moves, then it is your turn.');
  advance();
  return () => { alive = false; board.destroy(); };
}
