import { api, h, fill, coach, badge, cap, other, clockText, toast, wait, LABELS, keys, celebrate } from '../util.js';
import { Board, stage, START } from '../board.js';
import { punish } from '../drill.js';

const BOTS = [[400, 'Just learned the rules. Hangs pieces often.'], [600, 'Attacks, but forgets to look back.'], [800, 'Develops well and misses simple tactics.'],
  [1000, 'A solid club beginner. Punishes free pieces.'], [1200, 'Sees most short tactics.'], [1400, 'Makes few obvious mistakes.'], [1600, 'You will need a plan.'], [1800, 'Strong. Every slip costs.'], [2000, 'Very strong.']];
const about = elo => [...BOTS].reverse().find(b => b[0] <= elo)[1];

export default async function play(root, _parts, query) {
  const settings = await api('settings');
  const start = query.get('fen') || START, finishing = query.get('from') === 'finish';
  const board = new Board();
  const say = h('div.coach'), moves = h('div.moves'), buttons = h('div.row.tools'), clocks = { white: h('div.clock'), black: h('div.clock') };
  let elo = Number(query.get('elo')) || Math.min(2000, Math.max(400, Math.round(settings.level / 50) * 50));
  let wish = query.get('color') || 'white', color = wish, guard = 'stop', tc = '', live = false, notes = [], pending = 0, time, inc, ticker, hintLevel = 0, hints = [];

  board.set(start, { orientation: color });
  const radio = (name, options, value, set) => h('fieldset', h('legend', name), h('div.seg', options.map(([v, label]) =>
    h('label', h('input', { type: 'radio', name, value: v, checked: v === value, onchange: () => set(v) }), h('span', label)))));

  const blurb = h('p.muted.small', about(elo)), eloOut = h('output', elo);
  const setup = h('form.setup', { onsubmit: e => { e.preventDefault(); begin(); } },
    h('label', h('span', 'Opponent strength, about ', eloOut), h('input', { type: 'range', min: 400, max: 2000, step: 50, value: elo, oninput: e => { elo = Number(e.target.value); eloOut.textContent = elo; blurb.textContent = about(elo); } })), blurb,
    !query.get('color') && radio('You play', [['white', 'White'], ['black', 'Black'], ['random', 'Random']], wish, v => { wish = v; if (v !== 'random') board.set(start, { orientation: v }); }),
    radio('Coach', [['stop', 'Warn me'], ['notes', 'Comment'], ['off', 'Silent']], guard, v => { guard = v; }),
    h('p.muted.small', 'Warn me: the coach interrupts before a serious mistake and lets you take it back.'),
    radio('Clock', [['', 'None'], ['900+10', '15+10'], ['600+5', '10+5'], ['300+3', '5+3']], tc, v => { tc = v; }),
    h('button.primary', 'Start game'));
  const panel = stage(root, board, h('h1', finishing ? 'Finish the win' : start === START ? 'Play against a bot' : 'Play from this position'), setup);

  function begin() {
    color = wish === 'random' ? (Math.random() < .5 ? 'white' : 'black') : wish;
    board.set(start, { orientation: color, who: color });
    live = true; notes = [];
    if (tc) {
      const [base, add] = tc.split('+').map(Number);
      time = { white: base, black: base }; inc = add;
      let last = performance.now();
      ticker = setInterval(() => {
        const now = performance.now();
        if (live) { time[board.turn] -= (now - last) / 1000; drawClocks(); if (time[board.turn] <= 0) end(board.turn === 'white' ? '0-1' : '1-0', `${cap(board.turn)} ran out of time.`); }
        last = now;
      }, 100);
    }
    fill(panel, h('div.head', h('h1', `Bot, about ${elo}`), tc && h('div.row', clocks[other(color)], clocks[color])), say, buttons, moves);
    coach(say, color === 'white' ? 'Your move' : 'You play Black', finishing ? 'You are winning. Trade pieces, keep everything protected, and bring it home.' : 'Control the center, develop, castle. I will speak up when it matters.');
    tools(); drawMoves(); drawClocks();
    if (board.turn !== color) botMove();
  }

  function drawClocks() {
    if (!tc) return;
    for (const c of ['white', 'black']) { clocks[c].textContent = clockText(time[c]); clocks[c].classList.toggle('on', live && board.turn === c); clocks[c].classList.toggle('low', time[c] < 30); }
  }

  function tools() {
    fill(buttons, live ? [
      h('button', { onclick: hint, title: 'Shortcut: H' }, 'Hint'), h('button', { onclick: threat, title: 'Shortcut: T' }, 'What do they threaten?'),
      h('button', { onclick: takeback }, 'Take back'), h('button', { onclick: () => board.flip() }, 'Flip'),
      h('button.quiet', { onclick: () => { if (confirm('Resign this game?')) end(color === 'white' ? '0-1' : '1-0', 'You resigned.'); } }, 'Resign')] : []);
  }

  function drawMoves() {
    const list = board.chess.history(), first = board.start.split(' ')[1] === 'b' ? 1 : 0, rows = [];
    for (let i = -first; i < list.length; i += 2) rows.push(h('li', h('span.num', `${(i + first) / 2 + 1}.`), cell(list, i), cell(list, i + 1)));
    fill(moves, h('ol', rows));
    moves.scrollTop = moves.scrollHeight;
  }
  const cell = (list, i) => h('span', i < 0 ? '…' : list[i] || '', notes[i] && ['inaccuracy', 'mistake', 'blunder'].includes(notes[i]) && guard !== 'off' ? badge(notes[i]) : '');

  board.onMove = async move => {
    if (!live) return;
    if (tc) time[color] += inc;
    hintLevel = 0; board.arrows(); drawMoves();
    board.allow(null);
    if (checkOver()) return;
    const id = ++pending, ply = board.ucis.length - 1, began = performance.now();
    const reply = ask(); // thinks while the coach looks at your move
    const verdict = guard === 'off' ? null : api('play/judge', board.position()).catch(() => null);
    if (guard === 'stop') {
      const v = await verdict;
      if (id !== pending || !live) return;
      if (v) {
        notes[ply] = v.label;
        if (v.label === 'blunder' || v.label === 'mistake') return warn(v, ply, reply);
        comment(v);
      }
    } else if (verdict) verdict.then(v => { if (v && live && board.ucis.length > ply) { notes[ply] = v.label; comment(v); drawMoves(); } });
    botMove(reply, began);
  };

  function comment(v) {
    const [name] = LABELS[v.label];
    coach(say, v.label === 'inaccuracy' ? `${v.san} is a bit loose` : `${v.san}: ${name.toLowerCase()}`, v.label === 'inaccuracy' ? `${v.why} Better was ${v.better}` : v.why, v.label === 'inaccuracy' ? 'warn' : '');
  }

  function warn(v, ply, reply) {
    board.glyph(board.ucis.at(-1).slice(2, 4), v.label, LABELS[v.label][1]);
    const id = pending, row = h('div.row');
    const back = () => { notes.length = ply; drawMoves(); tools(); board.allow(color); coach(say, 'Try again', 'Check your opponent\'s checks and captures before you move.'); };
    coach(say, v.label === 'blunder' ? `Stop: ${v.san} is a blunder` : `Careful with ${v.san}`, v.why, 'bad', fill(row,
      h('button.primary', { onclick: () => { board.undo(); back(); } }, 'Take it back'),
      v.punishment && h('button', { onclick: () => punish(board, say, buttons, v, { live: () => live && id === pending, retry: before => { board.show(start, before); back(); }, retryText: 'Take it back' }) }, 'Show me'),
      h('button', { onclick: () => { coach(say, 'Better was', v.better); botMove(reply); } }, 'Play it anyway')));
  }

  function ask() {
    const reply = api('play/reply', { ...board.position(), elo });
    reply.catch(() => {}); // reported by botMove, or not needed after a takeback
    return reply;
  }

  async function botMove(reply = ask(), began = performance.now()) {
    const id = ++pending;
    drawMoves();
    try {
      const r = await reply;
      await wait(Math.max(0, 350 + Math.random() * 300 - (performance.now() - began)));
      if (id !== pending || !live || !r.move) return;
      const mover = board.turn;
      board.play(r.move);
      if (tc) time[mover] += inc;
      notes[board.ucis.length - 1] = '';
      drawMoves();
      if (!checkOver()) board.allow(color);
    } catch (e) { if (id === pending) { toast(e.message); board.allow(color); } }
  }

  function checkOver() {
    const c = board.chess;
    if (c.isCheckmate()) return end(board.turn === 'white' ? '0-1' : '1-0', board.turn === color ? 'Checkmate. The bot got you.' : 'Checkmate. You won!'), true;
    if (c.isStalemate()) return end('1/2-1/2', 'Stalemate: no legal move, no check. A draw.'), true;
    if (c.isInsufficientMaterial()) return end('1/2-1/2', 'Draw: nobody has enough pieces to give mate.'), true;
    if (c.isThreefoldRepetition()) return end('1/2-1/2', 'Draw by repetition.'), true;
    if (c.isDraw()) return end('1/2-1/2', 'Draw by the 50-move rule.'), true;
    return false;
  }

  async function end(result, text) {
    live = false; pending++;
    clearInterval(ticker); board.allow(null); tools(); drawMoves();
    const won = result === (color === 'white' ? '1-0' : '0-1');
    if (finishing) api('trainers/finish/result', { ok: won });
    const links = h('div.row');
    coach(say, text, won ? 'Well played. A quick review still shows what you could do faster.' : 'Look at the moment it turned. That is where the learning is.', won ? 'good' : '', links);
    if (won) celebrate(board.el);
    const r = await api('play/finish', { ...board.position(), color, elo, result }).catch(() => ({}));
    fill(links, r.id && h('a.button.primary', { href: '#/games/' + r.id }, 'Review this game'),
      finishing ? h('a.button', { href: '#/trainers/finish' }, 'Next position') : h('button', { onclick: () => { fill(panel, h('h1', 'Play against a bot'), setup); board.set(start, { orientation: color }); } }, 'New game'));
  }

  function takeback() {
    if (!live || !board.ucis.length) return;
    pending++;
    if (board.turn === color && board.ucis.length > 1) board.undo();
    board.undo();
    if (board.turn !== color) { botMove(); return; }
    notes.length = board.ucis.length; hintLevel = 0;
    board.arrows(); drawMoves(); board.allow(color);
    coach(say, 'Taken back', 'Have another look.');
  }

  async function hint() {
    if (!live || board.turn !== color) return;
    if (!hintLevel) { const r = await api('play/hint', board.position()); hints = r.hints; hints.best = r.best; }
    const text = hints[Math.min(hintLevel, 2)];
    if (hintLevel >= 2) board.arrows([[hints.best.slice(0, 2), hints.best.slice(2, 4)]]);
    hintLevel++;
    coach(say, `Hint ${Math.min(hintLevel, 3)} of 3`, text, 'warn');
  }

  async function threat() {
    if (!live || board.turn !== color) return;
    const r = await api('play/threat', board.position());
    board.arrows(r.move ? [[r.move.slice(0, 2), r.move.slice(2, 4), 'red']] : []);
    coach(say, 'Their idea', r.text, r.move ? 'bad' : '');
  }

  const off = keys({ h: hint, t: threat, f: () => board.flip() });
  return () => { live = false; pending++; clearInterval(ticker); off(); board.destroy(); };
}
