import { add, api, h, fill, coach, wait, sound, keys, shake, celebrate, cap, toast } from '../util.js';
import { Board, START, stage } from '../board.js';
import { ends, mini, moveList, numbered, plural, punish, tabs } from '../drill.js';

export default async function openings(root, [cid, lid, mode]) {
  const courses = await api('openings');
  const course = courses.find(c => c.id === cid);
  if (course && lid) return line(root, courses, course, course.lines.find(l => l.id === lid) || course.lines[0], mode);
  const due = courses.flatMap(c => c.lines).filter(l => l.due || l.punish.due);
  add(root, h('h1', 'Openings'),
    h('p.lead', 'A few sound lines with the reason for every move. Play a wrong move and you see how it gets punished. Pick one course as White and one for each first move as Black, and leave the rest for later.'),
    h('div.row', due.length > 0 && h('a.button.primary', { href: '#/openings/' + due[0].ref }, `Review ${plural(due.length, 'line')}`), h('a.button', { href: '#/traps' }, 'Opening traps')),
    courses.map(c => h('section.course',
      h('div.about', mini(c.lines[0].fen, c.side),
        h('div', h('div.head', h('h2', c.name), h('span.side', { class: c.side }, `You play ${cap(c.side)}`)), h('p', c.pitch), h('ul.plans', c.plans.map(p => h('li', p))))),
      h('div.linelist', c.lines.map(l => h('a', { href: '#/openings/' + l.ref, class: l.due || l.punish.due ? 'due' : l.step ? 'known' : '' }, h('strong', l.name), h('small', status(l))))))));
}

function status(l) {
  const known = l.due || l.punish.due ? 'Review now' : l.step ? `Known, level ${l.step}` : l.step === 0 ? 'Learning' : 'New';
  const todo = l.mistakes.length && !l.punish.step ? `${plural(l.mistakes.length, 'mistake')} to punish` : '';
  return [known, todo, l.games.length && `in ${plural(l.games.length, 'game')} of yours`].filter(Boolean).join(' · ');
}

async function line(root, courses, course, l, wanted) {
  const board = new Board(), say = h('div.coach'), buttons = h('div.row'), list = h('div.moves'), them = l.side === 'white' ? 'Black' : 'White';
  const sans = l.moves.map(m => m.san), ucis = l.moves.map(m => m.uci), arrow = uci => board.arrows([ends(uci)]);
  const mine = k => (k % 2 === 0) === (l.side === 'white');
  let i = 0, mode = '', errors = 0, tries = 0, run = 0, spot = 0;
  const live = id => () => id === run;

  const steps = tabs([['learn', 'Learn'], ['memory', 'From memory'], l.mistakes.length > 0 && ['punish', `Punish ${plural(l.mistakes.length, 'mistake')}`]].filter(Boolean), start);
  if (l.step) steps.known('memory');
  if (l.punish.step) steps.known('punish');

  async function start(which) {
    mode = which; i = 0; errors = 0; tries = 0; spot = 0;
    const id = ++run;
    steps.select(mode); fill(buttons);
    if (mode === 'punish') return mistake();
    board.set(undefined, { orientation: l.side });
    moveList(list, []);
    if (mode === 'learn') coach(say, 'Learn the line', 'Read why, then play the move on the board. Curious about another move? Try it, and see what happens.');
    else coach(say, 'From memory', 'Play your moves. I play the other side.');
    await wait(mode === 'learn' ? 700 : 300);
    if (id === run) next();
  }

  async function next() {
    const id = run;
    tries = 0;
    if (i >= l.moves.length) return finish();
    const m = l.moves[i];
    if (mine(i)) { ask(); return; }
    board.allow(null);
    await wait(380);
    if (id !== run) return;
    board.play(m.uci); i++; moveList(list, sans.slice(0, i));
    if (mode === 'learn' && m.note) {
      coach(say, `They play ${m.san}`, m.note);
      fill(buttons, h('button.primary', { onclick: () => { fill(buttons); next(); } }, 'Continue'));
      return buttons.firstChild.focus({ preventScroll: true });
    }
    if (mode === 'memory') coach(say, `They play ${m.san}`, 'Your move.');
    next();
  }

  function ask() {
    const m = l.moves[i];
    board.allow(l.side);
    if (mode === 'learn') { arrow(m.uci); coach(say, `Play ${m.san}`, m.note); fill(buttons); } else fill(buttons, h('button', { onclick: hint, title: 'Shortcut: H' }, 'Hint'));
  }
  function hint() {
    if (mode === 'memory' && mine(i) && board.who) { errors++; arrow(l.moves[i].uci); coach(say, `The move is ${l.moves[i].san}`, l.moves[i].note, 'warn'); }
    if (mode === 'punish' && board.who) { const [from] = ends(l.mistakes[spot].steps[0].uci); errors++; board.mark({ hint: [from] }); coach(say, 'Hint', 'The marked piece does it.', 'warn'); }
  }

  board.onMove = move => (mode === 'punish' ? answer(move) : played(move));

  async function played(move) {
    const m = l.moves[i], id = run;
    board.arrows();
    board.allow(null);
    if (move.lan === m.uci) {
      i++; moveList(list, sans.slice(0, i)); fill(buttons);
      board.glyph(move.to, 'right', '✓');
      if (mode === 'memory') coach(say, m.san, m.note, 'good');
      await wait(mode === 'memory' && m.note ? 750 : 250);
      if (id === run) next();
      return;
    }
    const v = await api('play/judge', board.position()).catch(e => { toast(e.message); return null; });
    if (id !== run) return;
    if (v?.punishment) {
      errors++; tries++;
      return punish(board, say, buttons, v, { live: live(id), retry: before => {
        board.show(START, before); ask();
        if (mode === 'memory') { coach(say, 'Try again', tries > 1 ? `The line plays ${m.san}. ${m.note}` : 'What does the line play here?', 'warn'); if (tries > 1) arrow(m.uci); }
      } });
    }
    shake(board.el);
    await wait(300);
    if (id !== run) return;
    board.undo(); ask();
    coach(say, `${move.san} is playable`, mode === 'learn' ? `Nothing wrong with it. This line plays ${m.san}. ${m.note}` : 'Nothing wrong with it, but this line plays another move. Try to remember it.', 'warn');
  }

  // Their mistakes: the line starts, they go wrong, you find the answer.
  async function mistake() {
    const x = l.mistakes[spot], id = run, before = ucis.slice(0, x.ply);
    tries = 0; fill(buttons);
    board.set(undefined, { orientation: l.side });
    board.show(START, before.slice(0, -1));
    moveList(list, sans.slice(0, x.ply));
    coach(say, `Mistake ${spot + 1} of ${l.mistakes.length}`, `The line starts as usual. Then ${them} goes wrong.`);
    await wait(700); if (id !== run) return;
    board.show(START, before);
    await wait(700); if (id !== run) return;
    board.play(x.uci);
    moveList(list, [...sans.slice(0, x.ply), x.san]);
    askMistake();
  }
  function askMistake() {
    const x = l.mistakes[spot];
    board.allow(l.side);
    coach(say, `${them} played ${numbered([...sans.slice(0, x.ply), x.san], x.ply)}`, `The line plays ${numbered(sans, x.ply)}. How do you punish this?`);
    fill(buttons, h('button', { onclick: hint, title: 'Shortcut: H' }, 'Hint'));
  }
  async function answer(move) {
    const x = l.mistakes[spot], id = run, first = x.steps[0];
    board.allow(null); board.arrows(); board.mark();
    let also = false;
    if (move.lan !== first.uci) {
      const v = await api('play/judge', board.position()).catch(() => null);
      if (id !== run) return;
      also = ['best', 'excellent'].includes(v?.label);
      if (!also) {
        errors++; tries++;
        if (v?.punishment && v.drop >= 10 && (v.punishment.cost || v.punishment.mate)) return punish(board, say, buttons, v, { live: live(id), retry: before => { board.show(START, before); askMistake(); } });
        sound.play('bad'); board.glyph(move.to, 'wrong', '✕'); shake(board.el);
        await wait(450); if (id !== run) return;
        board.undo(); askMistake();
        coach(say, `${move.san} lets them off`, tries > 1 ? `The answer is ${first.san}.` : 'There is something stronger. Look at every check, capture and threat.', 'bad');
        if (tries > 1) arrow(first.uci);
        return;
      }
    }
    sound.play('good'); board.glyph(move.to, 'right', '✓'); fill(buttons);
    if (also) { await wait(500); if (id !== run) return; board.undo(); board.play(first.uci, true); }
    // Show how it goes on, so the prize is on the board.
    const story = h('ol.story'), won = x.mate ? 'Checkmate.' : `${them} loses ${x.cost}.`;
    coach(say, also ? `${move.san} works too` : 'That is it', '', 'good', story);
    for (const [k, s] of x.steps.entries()) {
      if (k) { await wait(650 + x.steps[k - 1].text.length * 14); if (id !== run) return; board.play(s.uci); board.arrows([[...ends(s.uci), k % 2 ? 'paleGrey' : 'green']]); }
      story.append(h('li', { class: k % 2 ? 'reply' : '' }, h('strong', s.san), s.text && ` ${s.text}`));
    }
    story.after(h('p.damage', won));
    const last = spot === l.mistakes.length - 1;
    fill(buttons, h('button.primary', { onclick: () => { if (last) finish(); else { spot++; mistake(); } } }, last ? 'Finish' : 'Next mistake'));
    buttons.firstChild.focus({ preventScroll: true });
  }

  async function finish() {
    board.allow(null);
    const bot = h('a.button', { href: `#/play?color=${l.side}&fen=${encodeURIComponent(l.fen)}` }, 'Play on against a bot');
    if (mode === 'learn') {
      coach(say, 'That is the line', 'Now play it once without help.', 'good');
      return fill(buttons, h('button.primary', { onclick: () => start('memory') }, 'Try from memory'), bot);
    }
    const id = run, clean = errors === 0;
    const r = await api('openings/result', { ref: l.ref, ok: clean, skill: mode === 'punish' ? 'punish' : 'opening' }).catch(e => { toast(e.message); return {}; });
    if (id !== run) return;
    if (clean) { steps.known(mode); celebrate(board.el); }
    const all = course.lines, more = courses.flatMap(c => c.lines).find(x => (x.due || x.punish.due) && x.ref !== l.ref) || all[all.indexOf(l) + 1];
    coach(say, clean ? 'Perfect' : `Done, with ${plural(errors, 'slip')}`, clean ? `You will see it again on ${r.due}. ${mode === 'memory' ? course.plans[0] : ''}` : 'This comes back in ten minutes.', clean ? 'good' : 'warn');
    fill(buttons, !clean ? h('button.primary', { onclick: () => start(mode) }, 'Again')
      : mode === 'memory' && l.mistakes.length && !l.punish.step ? h('button.primary', { onclick: () => start('punish') }, 'Now punish their mistakes')
        : h('a.button.primary', { href: more ? '#/openings/' + more.ref : '#/openings' }, more ? 'Next line' : 'All openings'), bot);
  }

  stage(root, board, h('div.head', h('h1', l.name), h('a', { href: '#/openings' }, course.name)), steps, say, buttons, list, fromGames(l), l.traps.length > 0 && h('section.aside', h('h2', 'Traps in this opening'), h('div.tags', l.traps.map(t => h('a', { href: '#/traps/' + t.id }, t.name)))));
  start(['learn', 'memory', 'punish'].includes(wanted) && (wanted !== 'punish' || l.mistakes.length) ? wanted : l.punish.due && !l.due ? 'punish' : l.step === null || l.step === undefined ? 'learn' : 'memory');
  const off = keys({ f: () => board.flip(), h: hint });
  return () => { run++; off(); board.destroy(); };
}

function fromGames(l) {
  if (!l.games.length) return null;
  const sans = l.moves.map(m => m.san), at = (g, san) => numbered([...sans.slice(0, g.ply), san], g.ply);
  return h('section.aside', h('h2', 'In your games'), h('ul', l.games.slice(0, 4).map(g => h('li',
    g.left === 'you' ? `You played ${at(g, g.played)}, the line plays ${at(g, g.line)}. ` : g.left === 'they' ? `They left the line with ${at(g, g.played)}. ` : 'You followed the whole line. ',
    h('a', { href: `#/games/${g.game}?at=${g.ply}` }, `Against ${g.opponent}`)))));
}
