import { add, api, h, fill, coach, wait, sound, keys, shake, celebrate } from '../util.js';
import { Board, stage } from '../board.js';

export default async function openings(root, [cid, lid]) {
  const courses = await api('openings');
  const course = courses.find(c => c.id === cid);
  if (course && lid) return line(root, courses, course, course.lines.find(l => l.id === lid) || course.lines[0]);
  const status = l => (l.due ? 'Review now' : l.step ? `Known, level ${l.step}` : l.step === 0 ? 'Learning' : 'New');
  const due = courses.flatMap(c => c.lines).filter(l => l.due);
  add(root, h('h1', 'Openings'),
    h('p.lead', 'A few sound lines with the reason for every move. Pick one course as White and one for each first move as Black, and leave the rest for later.'),
    due.length > 0 && h('a.button.primary', { href: '#/openings/' + due[0].ref }, `Review ${due.length} due line${due.length > 1 ? 's' : ''}`),
    courses.map(c => h('section.course',
      h('div.head', h('h2', c.name), h('span.side', { class: c.side }, c.side === 'both' ? 'Both sides' : `You play ${c.side === 'white' ? 'White' : 'Black'}`)),
      h('p', c.pitch), h('ul.plans', c.plans.map(p => h('li', p))),
      h('div.linelist', c.lines.map(l => h('a', { href: '#/openings/' + l.ref, class: l.due ? 'due' : l.step ? 'known' : '' }, h('span', l.name), h('small', status(l))))))));
}

async function line(root, courses, course, l) {
  const board = new Board(), say = h('div.coach'), buttons = h('div.row'), list = h('div.moves');
  let i = 0, drill = l.step !== null && l.step !== undefined, errors = 0, run = 0;
  const mine = k => (k % 2 === 0) === (l.side === 'white');

  function moves() {
    const rows = [];
    for (let k = 0; k < i; k += 2) rows.push(h('li', h('span.num', `${k / 2 + 1}.`), h('span', l.moves[k].san), h('span', k + 1 < i ? l.moves[k + 1].san : '')));
    fill(list, h('ol', rows)); list.scrollTop = list.scrollHeight;
  }
  async function start(asDrill) {
    drill = asDrill; i = 0; errors = 0;
    const id = ++run;
    board.set(undefined, { orientation: l.side });
    fill(buttons); moves();
    coach(say, drill ? 'From memory' : 'Learn the line', drill ? 'Play your moves. I play the other side.' : 'Read why, then play the move on the board.');
    await wait(drill ? 300 : 600);
    if (id === run) next();
  }
  async function next() {
    const id = run;
    if (i >= l.moves.length) return finish();
    const m = l.moves[i];
    if (mine(i)) {
      board.allow(l.side);
      if (!drill) { board.arrows([[m.uci.slice(0, 2), m.uci.slice(2, 4)]]); coach(say, `Play ${m.san}`, m.note); }
      return;
    }
    board.allow(null);
    await wait(380);
    if (id !== run) return;
    board.play(m.uci); i++; moves();
    if (!drill && m.note) {
      coach(say, `They play ${m.san}`, m.note);
      return fill(buttons, h('button.primary', { onclick: () => { fill(buttons); next(); } }, 'Continue'));
    }
    if (drill) coach(say, `They play ${m.san}`, 'Your move.');
    next();
  }
  board.onMove = async move => {
    const m = l.moves[i], id = run;
    board.arrows();
    if (move.lan === m.uci) {
      i++; moves(); board.allow(null);
      board.glyph(move.to, 'right', '✓');
      if (drill) { coach(say, m.san, m.note, 'good'); }
      await wait(drill && m.note ? 750 : 250);
      if (id === run) next();
      return;
    }
    board.allow(null);
    const v = drill ? await api('play/judge', board.position()).catch(() => null) : null;
    if (id !== run) return;
    shake(board.el);
    await wait(300); board.undo();
    if (v && ['best', 'excellent'].includes(v.label)) coach(say, `${move.san} is playable`, 'This line uses a different move. Try to remember it.', 'warn');
    else { errors++; if (drill) board.arrows([[m.uci.slice(0, 2), m.uci.slice(2, 4)]]); const why = ['inaccuracy', 'mistake', 'blunder'].includes(v?.label) ? v.why : ''; coach(say, `The move is ${m.san}`, `${why} ${m.note}`.trim(), 'bad'); }
    if (!drill) board.arrows([[m.uci.slice(0, 2), m.uci.slice(2, 4)]]);
    board.allow(l.side);
  };
  async function finish() {
    board.allow(null);
    const bot = h('a.button', { href: `#/play?color=${l.side}&fen=${encodeURIComponent(board.fen)}` }, 'Play on against a bot');
    if (!drill) {
      coach(say, 'That is the line', 'Now play it once without help.', 'good');
      return fill(buttons, h('button.primary', { onclick: () => start(true) }, 'Try from memory'), bot);
    }
    const r = await api('openings/result', { ref: l.ref, ok: errors === 0 });
    const all = course.lines, nextLine = courses.flatMap(c => c.lines).find(x => x.due && x.ref !== l.ref) || all[all.indexOf(l) + 1];
    coach(say, errors ? `Done, with ${errors} slip${errors > 1 ? 's' : ''}` : 'Perfect', errors ? 'This line comes back in ten minutes.' : `You will see it again on ${r.due}. ${course.plans[0]}`, errors ? 'warn' : 'good');
    if (!errors) celebrate(board.el);
    fill(buttons, errors ? h('button.primary', { onclick: () => start(true) }, 'Again') : nextLine ? h('a.button.primary', { href: '#/openings/' + nextLine.ref }, 'Next line') : h('a.button.primary', { href: '#/openings' }, 'All openings'), bot, h('button', { onclick: () => start(false) }, 'Show the explanations'));
  }
  stage(root, board, h('div.head', h('h1', l.name), h('a', { href: '#/openings' }, course.name)), say, buttons, list);
  start(drill);
  const off = keys({ f: () => board.flip() });
  return () => { run++; off(); board.destroy(); };
}
