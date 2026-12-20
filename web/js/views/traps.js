import { add, api, h, fill, coach, wait, sound, keys, shake, celebrate, cap, toast } from '../util.js';
import { Board, START, stage } from '../board.js';
import { ends, mini, moveList, numbered, plural, punish, tabs, written } from '../drill.js';

const PRIZE = { mate: 'Ends in mate', material: 'Wins material', position: 'Better position' };

export default async function traps(root, [id, mode]) {
  if (id === 'quiz') return quiz(root);
  const data = await api('traps'), trap = data.traps.find(t => t.id === id);
  if (trap) return lesson(root, data.traps, trap, mode);
  const next = data.traps.find(t => t.id === data.next), due = data.traps.filter(t => t.skills.avoid.due || t.skills.set.due);
  const card = t => h('a.card.trap', { href: '#/traps/' + t.id, class: t.skills.avoid.step ? 'known' : '' }, mini(t.fen, t.victim),
    h('span.what', h('strong', t.name), h('span', written(t.lead.map(m => m.san))), h('small', status(t))));
  add(root, h('h1', 'Opening traps'),
    h('p.lead', 'Each trap has three steps: see how it works, avoid it yourself, then set it. Avoiding comes first: you need it no matter who you play.'),
    h('div.row', h('a.button.primary', { href: '#/traps/' + next.id }, `${due.length ? 'Review' : 'Learn'} ${next.name}`), h('a.button', { href: '#/traps/quiz' }, data.best === null ? 'Mixed test' : `Mixed test, best ${data.best} of 10`)),
    h('section.notice.rules', h('h2', 'Three questions that stop most traps'), h('ol',
      h('li', 'Why is this piece or pawn free?'), h('li', 'If I take it, which checks do they have?'), h('li', 'What does my piece stop protecting when it moves?'))),
    ['white', 'black'].map(side => h('section', h('h2', `When you play ${cap(side)}, watch out for these`), h('p.muted', `With ${side === 'white' ? 'Black' : 'White'}, you can set them yourself.`),
      h('div.cards', data.traps.filter(t => t.victim === side).map(card)))));
}

function status(t) {
  const { avoid, set } = t.skills, mine = t.met.filter(m => m.skill === 'avoid');
  const known = avoid.due || set.due ? 'Review now' : avoid.step && set.step ? 'You can avoid and set it' : avoid.step ? 'You can avoid it' : avoid.step === 0 || set.step !== null ? 'Learning' : 'New';
  return [known, mine.length ? (mine.some(m => m.fell) ? 'you fell for it in a game' : 'you met it in a game') : t.met.length ? 'came up in your games' : ''].filter(Boolean).join(' · ');
}

async function lesson(root, all, t, wanted) {
  const board = new Board(), say = h('div.coach'), buttons = h('div.row'), list = h('div.moves');
  const uci = part => part.map(m => m.uci), san = part => part.map(m => m.san), lead = uci(t.lead), them = cap(t.setter), bait = t.lead.at(-1);
  const steps = tabs([['see', 'See it'], ['avoid', 'Avoid it'], ['set', 'Set it']], start);
  for (const s of ['avoid', 'set']) if (t.skills[s].step) steps.known(s);
  let run = 0, mode = '', errors = 0, tries = 0, k = 0, hinted = false, back = null, forward = null;
  const primary = (text, onclick) => h('button.primary', { onclick }, text), focus = () => buttons.querySelector('.primary')?.focus({ preventScroll: true });

  function start(which) {
    mode = which; errors = 0; tries = 0; k = 0; hinted = false; back = forward = null;
    run++;
    steps.select(mode); fill(buttons);
    return { see, avoid, set }[mode]();
  }

  // 1. The whole story, one explained move at a time.
  function see() {
    const story = [...t.lead, ...t.fall], n = t.lead.length, stops = story.flatMap((m, i) => (m.note || i === n || i === story.length - 1 ? [i] : []));
    let at = -1, busy = false;
    const id = run;
    board.set(undefined, { orientation: t.victim });
    moveList(list, []);
    coach(say, t.name, `${cap(t.setter)} sets this trap. You see it from ${cap(t.victim)}'s side, the one who has to be careful.`);
    async function go(to) {
      if (busy || to >= stops.length + 1 || to < 0) return;
      if (to === stops.length) return moral();
      busy = true;
      const from = board.ucis.length, end = stops[to] + 1;
      if (end < from) board.show(START, uci(story.slice(0, end)));
      for (let i = from; i < end; i++) { board.play(story[i].uci); moveList(list, san(story.slice(0, i + 1))); if (i < end - 1) { await wait(420); if (id !== run) return; } }
      moveList(list, san(story.slice(0, end)));
      at = to; busy = false;
      const i = stops[at], m = story[i];
      if (i === n) board.glyph(m.uci.slice(2, 4), 'wrong', '✕');
      if (i >= n) board.arrows([[...ends(m.uci), (i - n) % 2 ? 'red' : 'paleGrey']]);
      coach(say, i === n - 1 ? `The bait: ${m.san}` : i === n ? `The mistake: ${m.san}` : m.san, m.note || (i === story.length - 1 ? `${PRIZE[t.prize]}.` : ''), i === n ? 'bad' : i === n - 1 ? 'warn' : '');
      fill(buttons, at > 0 && h('button', { onclick: () => go(at - 1), title: 'Shortcut: left arrow' }, 'Back'), primary(i === n - 1 ? 'What goes wrong?' : 'Next', () => go(at + 1)));
      focus();
    }
    function moral() {
      at = stops.length;
      coach(say, PRIZE[t.prize], '', 'good', facts());
      fill(buttons, h('button', { onclick: () => go(at - 1) }, 'Back'), primary('Now avoid it', () => start('avoid')));
      focus();
    }
    forward = () => go(at + 1); back = () => go(at - 1);
    fill(buttons, primary('Show me', forward)); focus();
  }
  const facts = () => h('dl.facts', h('dt', 'Warning sign'), h('dd', t.sign), h('dt', 'Habit'), h('dd', t.habit));

  // Everything up to the bait, then the bait itself.
  async function lure(id, side) {
    board.set(undefined, { orientation: side });
    board.show(START, lead.slice(0, -1));
    moveList(list, san(t.lead.slice(0, -1)));
    await wait(800);
    return id === run;
  }

  // 2. The bait is on the board. Any sound answer counts.
  async function avoid() {
    const id = run;
    coach(say, 'Avoid it', `You are ${cap(t.victim)}. ${them} is about to set the trap.`);
    if (!await lure(id, t.victim)) return;
    board.play(bait.uci);
    moveList(list, san(t.lead));
    askSafe();
  }
  function askSafe() {
    board.allow(t.victim);
    coach(say, `${them} plays ${k ? t.safe[k - 1].san : bait.san}`, k ? t.safe[k - 1].note || 'And now?' : 'Your move. What is safe here?');
    fill(buttons, h('button', { onclick: hint, title: 'Shortcut: H' }, 'Hint'));
  }
  async function saved(move) {
    const id = run, m = t.safe[k];
    board.allow(null); board.arrows(); board.mark();
    if (move.lan !== m.uci) {
      const v = await api('play/judge', board.position()).catch(e => { toast(e.message); return null; });
      if (id !== run) return;
      if (v?.punishment) { errors++; tries++; return punish(board, say, buttons, { ...v, trap: v.trap?.id === t.id ? null : v.trap }, { live: () => id === run, retry: before => { board.show(START, before); askSafe(); if (tries > 1) { coach(say, `Safe is ${m.san}`, m.note, 'warn'); board.arrows([ends(m.uci)]); } } }); }
      board.glyph(move.to, 'right', '✓'); sound.play('good');
      return done('avoid', `${move.san} is safe too`, `The main answer is ${m.san}. ${m.note}`);
    }
    board.glyph(move.to, 'right', '✓'); sound.play('good'); fill(buttons);
    k++; tries = 0;
    moveList(list, [...san(t.lead), ...san(t.safe.slice(0, k))]);
    coach(say, m.san, m.note, 'good');
    await wait(900 + m.note.length * 22); if (id !== run) return;
    if (k >= t.safe.length) return done('avoid', 'You avoided it', '');
    board.play(t.safe[k].uci); k++;
    moveList(list, [...san(t.lead), ...san(t.safe.slice(0, k))]);
    if (k >= t.safe.length) return done('avoid', 'You avoided it', t.safe[k - 1].note);
    askSafe();
  }

  // 3. Your turn to set it. You play the bait, they fall for it, you finish.
  async function set() {
    const id = run;
    coach(say, 'Set it', `Now you are ${them}.`);
    if (!await lure(id, t.setter)) return;
    askSet();
  }
  const script = () => (k ? t.fall[k] : bait);
  function askSet() {
    board.allow(t.setter);
    if (!k) coach(say, 'Set the bait', `Which move invites ${t.fall[0].san}?`);
    else coach(say, `They play ${t.fall[k - 1].san}`, k === 1 ? 'They took the bait. Punish it.' : t.fall[k - 1].note || 'Go on.');
    fill(buttons, h('button', { onclick: hint, title: 'Shortcut: H' }, 'Hint'));
  }
  async function sprung(move) {
    const id = run, m = script();
    board.allow(null); board.arrows(); board.mark();
    if (move.lan !== m.uci && !board.chess.isCheckmate()) {
      const v = await api('play/judge', board.position()).catch(() => null);
      if (id !== run) return;
      const fine = ['best', 'excellent'].includes(v?.label);
      if (!fine) { errors++; tries++; sound.play('bad'); board.glyph(move.to, 'wrong', '✕'); }
      shake(board.el);
      await wait(450); if (id !== run) return;
      board.undo(); askSet();
      if (tries > 1) board.arrows([ends(m.uci)]);
      return coach(say, fine ? `${move.san} is a good move` : `Not ${move.san}`, fine ? `But ${k ? 'the trap has another finish' : 'it is not the bait'}. Try to find it.` : tries > 1 ? `The move is ${m.san}. ${m.note}` : k ? 'Look at checks first, then captures.' : `Think about what would tempt them to play ${t.fall[0].san}.`, fine ? 'warn' : 'bad');
    }
    board.glyph(move.to, 'right', '✓'); fill(buttons); tries = 0;
    coach(say, move.san, m.note, 'good');
    const reply = k ? k + 1 : 0;
    k = reply + 1;
    moveList(list, [...san(t.lead), ...san(t.fall.slice(0, reply))]);
    await wait(700 + m.note.length * 22); if (id !== run) return;
    if (reply >= t.fall.length) return done('set', PRIZE[t.prize], '');
    board.play(t.fall[reply].uci);
    if (!reply) board.glyph(t.fall[0].uci.slice(2, 4), 'wrong', '✕');
    moveList(list, [...san(t.lead), ...san(t.fall.slice(0, reply + 1))]);
    if (k >= t.fall.length) { await wait(500); return id === run && done('set', PRIZE[t.prize], ''); }
    askSet();
  }

  // First the warning sign, then the piece that moves.
  function hint() {
    if (!board.who) return;
    const first = mode === 'avoid' && !k && !hinted;
    errors++; hinted = true;
    if (first) return coach(say, 'Warning sign', t.sign, 'warn');
    board.mark({ hint: [ends((mode === 'avoid' ? t.safe[k] : script()).uci)[0]] });
    coach(say, 'Hint', 'The marked piece moves.', 'warn');
  }

  async function done(skill, title, text) {
    const id = run, clean = !errors;
    board.allow(null);
    const r = await api('traps/result', { ref: `${t.id}/${skill}`, ok: clean }).catch(e => { toast(e.message); return {}; });
    if (id !== run) return;
    if (clean) { steps.known(skill); celebrate(board.el); }
    coach(say, title, text, 'good', skill === 'avoid' ? facts() : h('dl.facts', h('dt', t.play ? 'Good to play' : 'Only as a surprise'), h('dd', t.worth)),
      h('p.muted.small', clean ? `You will see it again on ${r.due}.` : `${plural(errors, 'slip')}, so it comes back in ten minutes.`));
    const i = all.indexOf(t), next = all.find(x => x !== t && (x.skills.avoid.due || x.skills.set.due)) || [...all.slice(i + 1), ...all.slice(0, i)].find(x => x.skills.avoid.step === null);
    fill(buttons, !clean && h('button', { onclick: () => start(skill) }, 'Again'), skill === 'avoid' ? primary('Now set it', () => start('set')) : h('a.button.primary', { href: next ? '#/traps/' + next.id : '#/traps/quiz' }, next ? 'Next trap' : 'Mixed test'));
    focus();
  }

  board.onMove = move => (mode === 'avoid' ? saved(move) : sprung(move));
  stage(root, board, h('div.head', h('h1', t.name), h('a', { href: '#/traps' }, 'All traps')), steps, say, buttons, list, fromGames(t));
  start(['see', 'avoid', 'set'].includes(wanted) ? wanted : t.skills.avoid.due ? 'avoid' : t.skills.set.due ? 'set' : 'see');
  const off = keys({ f: () => board.flip(), h: hint, ArrowRight: () => mode === 'see' && forward?.(), ArrowLeft: () => mode === 'see' && back?.() });
  return () => { run++; off(); board.destroy(); };
}

function fromGames(t) {
  if (!t.met.length) return null;
  const sans = t.lead.map(m => m.san), text = m => {
    const move = numbered([...sans, m.played], m.ply);
    if (m.skill === 'avoid') return m.fell ? `You fell for it with ${move}. ` : `You avoided it with ${move}. `;
    return !m.fell ? `They avoided it with ${move}. ` : m.punished ? `They fell for it with ${move}, and you punished it. ` : `They fell for it with ${move}, and you missed the punishment. `;
  };
  return h('section.aside', h('h2', 'In your games'), h('ul', t.met.slice(0, 4).map(m => h('li', text(m), h('a', { href: `#/games/${m.game}?at=${m.ply + 1}` }, `Against ${m.opponent}`)))));
}

// Ten positions without names: a trap, a chance, or nothing special.
async function quiz(root) {
  const items = await api('traps/quiz'), board = new Board(), say = h('div.coach'), buttons = h('div.row'), dots = h('div.dots', items.map(() => h('i')));
  const missed = [];
  let at = 0, run = 0;

  async function load() {
    const q = items[at], id = ++run;
    [...dots.children].forEach((d, i) => d.classList.toggle('on', i === at));
    fill(buttons);
    board.set(undefined, { orientation: q.side });
    board.show(START, q.moves.slice(0, -1));
    coach(say, `Position ${at + 1} of ${items.length}`, `You are ${cap(q.side)}.`);
    await wait(650); if (id !== run) return;
    board.play(q.moves.at(-1));
    board.allow(q.side);
    coach(say, `Position ${at + 1} of ${items.length}`, `You are ${cap(q.side)}. Is there a trap, a chance, or nothing special? Find a good move.`);
  }
  board.onMove = async move => {
    const q = items[at], id = run, exact = move.lan === q.answer.uci;
    board.allow(null);
    const v = exact ? null : await api('play/judge', board.position()).catch(e => { toast(e.message); return null; });
    if (id !== run) return;
    if (!exact && !v) { board.undo(); return board.allow(q.side); }
    const right = exact || board.chess.isCheckmate() || ['best', 'excellent', ...(q.kind === 'set' ? [] : ['good'])].includes(v.label);
    dots.children[at].className = right ? 'right' : 'wrong';
    if (q.trap) api('traps/result', { ref: `${q.trap}/${q.kind}`, ok: right, quiz: true }).catch(() => {});
    const link = q.trap && h('a.button', { href: '#/traps/' + q.trap }, 'Study this trap'), onward = at === items.length - 1 ? 'See your score' : 'Next position';
    const next = () => { if (at === items.length - 1) score(); else { at++; load(); } };
    if (right) {
      sound.play('good'); board.glyph(move.to, 'right', '✓');
      const what = q.kind === 'calm' ? 'No trap here' : q.kind === 'avoid' ? 'You avoided a trap' : 'You punished their mistake', name = q.kind === 'calm' ? '' : `${q.name}. `;
      coach(say, what, q.kind === 'calm' ? `Just a normal position, and ${move.san} is a good move.` : name + (exact ? q.answer.note || q.habit : `${move.san} works. The main move is ${q.answer.san}. ${q.answer.note}`), 'good');
    } else {
      missed.push(q);
      const about = q.kind === 'calm' ? 'There was no trap here, but this move is a mistake. ' : '';
      if (v.punishment && q.kind !== 'set') return punish(board, say, buttons, { ...v, why: about + v.why, trap: null }, { live: () => id === run, retry: next, retryText: onward, extra: [link] });
      sound.play('bad'); board.glyph(move.to, 'wrong', '✕'); shake(board.el);
      await wait(500); if (id !== run) return;
      board.undo(); board.arrows([ends(q.answer.uci)]);
      coach(say, `${move.san} misses a chance`, `They took the bait (${q.name}). The answer is ${q.answer.san}. ${q.answer.note}`, 'bad');
    }
    fill(buttons, h('button.primary', { onclick: next }, onward), link);
    buttons.firstChild.focus({ preventScroll: true });
  };
  async function score() {
    const id = ++run, n = items.length - missed.length;
    const r = await api('runs', { mode: 'traps', score: n }).catch(() => ({}));
    if (id !== run) return;
    if (n >= 9) celebrate(board.el);
    const weak = [...new Map(missed.filter(q => q.trap).map(q => [q.trap, q])).values()];
    coach(say, `${n} of ${items.length}`, r.record ? 'Your best so far.' : `Your best is ${r.best ?? n}.`, n >= 8 ? 'good' : 'warn', weak.length > 0 && h('p', 'Worth another look:'), weak.length > 0 && h('div.tags', weak.map(q => h('a', { href: '#/traps/' + q.trap }, q.name))));
    fill(buttons, h('button.primary', { onclick: async () => { const fresh = await api('traps/quiz'); items.splice(0, items.length, ...fresh); missed.length = 0; at = 0; for (const d of dots.children) d.className = ''; load(); } }, 'Another ten'), h('a.button', { href: '#/traps' }, 'All traps'));
  }
  stage(root, board, h('div.head', h('h1', 'Mixed test'), h('a', { href: '#/traps' }, 'All traps')), dots, say, buttons);
  load();
  const off = keys({ f: () => board.flip() });
  return () => { run++; off(); board.destroy(); };
}
