import { add, api, h, fill, coach, keys, toast, clockText, wait, go, shake, bump, countTo, celebrate } from '../util.js';
import { Board, stage } from '../board.js';
import { Solver } from '../solver.js';

export default async function puzzles(root, [mode, arg]) {
  if (!mode) return hub(root);
  if (mode === 'sets') return sets(root);
  if (['rush3', 'rush5', 'survival', 'streak'].includes(mode)) return race(root, mode);
  return practice(root, mode, arg);
}

async function hub(root) {
  const [t, home] = await Promise.all([api('puzzles/themes'), api('home')]);
  const due = home.due.puzzle + home.due.mistake, best = m => (home.bests[m] ? `Best: ${home.bests[m]}` : 'Not played yet');
  const card = (href, title, text, note) => h('a.card', { href }, h('strong', title), h('span', text), note && h('small', note));
  const core = t.core.map(id => t.themes.find(x => x.id === id)), rest = t.themes.filter(x => !t.core.includes(x.id));
  const theme = x => h('a.theme', { href: '#/puzzles/theme/' + x.id, title: x.about }, h('span', x.name), h('small', x.n ? `${x.solved}% of ${x.n}` : 'New'));
  add(root, h('h1', 'Puzzles'),
    h('div.cards',
      card('#/puzzles/rated', 'Rated', 'Puzzles matched to your level. Your rating moves with every answer.', `Rating: ${home.rating}`),
      card('#/puzzles/review', 'Review', 'Puzzles and game mistakes you got wrong, at growing intervals.', due ? `${due} due now` : 'Nothing due'),
      card('#/puzzles/daily', 'Daily puzzle', 'One new puzzle every day.'),
      card('#/puzzles/sets', 'Repetition sets', 'Solve the same set again and again, faster each time.')),
    h('h2', 'Against the clock'),
    h('div.cards',
      card('#/puzzles/rush3', 'Rush, 3 minutes', 'Three mistakes and it is over.', best('rush3')),
      card('#/puzzles/rush5', 'Rush, 5 minutes', 'A little more time to think.', best('rush5')),
      card('#/puzzles/survival', 'Survival', 'No clock. Three mistakes.', best('survival')),
      card('#/puzzles/streak', 'Streak', 'Harder and harder. One mistake ends it.', best('streak'))),
    h('h2', 'By theme'), h('p.muted', 'Suggested for you: ', h('a', { href: '#/puzzles/theme/' + t.focus.id }, t.focus.name), '. ' + t.focus.why),
    h('div.themes', core.map(theme)), h('h3', 'More themes'), h('div.themes', rest.map(theme)));
}

// Rated, theme, daily, review and set training all share this page.
async function practice(root, mode, arg) {
  const board = new Board();
  const say = h('div.coach'), result = h('div.result'), buttons = h('div.row'), meta = h('p.muted.small');
  let themes = {}, queue = null, current, failed, hints, over = true, finished = false, rated = null, shift = 0, session = [0, 0];
  const titles = { rated: 'Rated puzzles', daily: 'Daily puzzle', review: 'Review', set: 'Repetition set' };
  if (mode === 'theme') themes = Object.fromEntries((await api('puzzles/themes')).themes.map(t => [t.id, t]));
  const title = titles[mode] || themes[arg]?.name || 'Puzzles';

  const solver = new Solver(board, {
    onRight: () => coach(say, 'Good. Keep going.', '', 'good'),
    onWrong: move => {
      if (!failed) { failed = true; if (current.kind !== 'mistake') report(false); else api(`mistakes/${current.mid}/result`, { ok: false }); }
      coach(say, `Not ${move.san}`, 'Take another look. What does your opponent reply?', 'bad');
      solver.retry();
    },
    onSolved: () => finish(true),
  });

  async function report(solved) {
    try {
      if (mode === 'set') { const r = await api(`sets/${arg}/result`, { pid: current.id, solved, ms: solver.ms }); if (r.finished) finished = r; return; }
      const r = await api(`puzzles/${current.id}/result`, { solved, ms: solver.ms, mode, hinted: hints > 0 && solved });
      session[solved ? 0 : 1]++;
      if (mode === 'rated') rated = r;
      meta.textContent = `${session[0]} solved, ${session[1]} missed this session`;
    } catch (e) { toast(e.message); }
  }

  async function finish(solved) {
    over = true;
    const mistake = current.kind === 'mistake';
    if (!failed && solved) { if (mistake) await api(`mistakes/${current.mid}/result`, { ok: true }); else await report(true); }
    const clean = solved && !failed;
    const score = rated && h('b', rated.rating), change = rated?.change;
    coach(say, clean ? (hints ? 'Solved with a hint' : 'Solved') : solved ? 'Got there' : 'Here is the solution', mistake ? current.text : '', clean ? 'good' : '', rated && h('p.delta', 'Rating ', score, h('span', { class: change < 0 ? 'down' : 'up' }, ` ${change > 0 ? '+' : change < 0 ? '−' : '±'}${Math.abs(change)}`)));
    if (rated) countTo(score, rated.before, rated.rating);
    fill(buttons, h('button.primary', { onclick: () => load() }, finished || mode === 'daily' ? 'Done' : 'Next'), h('a.button', { href: `#/analysis?fen=${encodeURIComponent(board.start)}&moves=${board.ucis.join(',')}` }, 'Analyze'));
    buttons.firstChild.focus({ preventScroll: true });
    if (mistake) return;
    const mine = current;
    const x = await api(`puzzles/${current.id}/explain`);
    if (mine !== current) return;
    fill(result, h('ol.walk', x.steps.map(s => h('li', h('strong', s.san), s.text && ' ' + s.text))),
      x.themes.length > 0 && h('div.tags', x.themes.map(t => h('a', { href: '#/puzzles/theme/' + t.id, title: t.about }, t.name))),
      h('p.muted.small', `Puzzle rating ${current.rating}. `, h('a', { href: current.url, target: '_blank', rel: 'noopener' }, 'From this game')));
  }

  async function fetchNext() {
    if (mode === 'review') {
      queue ||= (await api('puzzles/review')).items;
      return queue.shift();
    }
    if (mode === 'daily') return current ? null : api('puzzles/daily');
    if (mode === 'set') {
      if (finished) return null;
      const s = await api(`sets/${arg}/next`);
      meta.textContent = `${s.pos + 1} of ${s.size}`;
      return s.puzzle;
    }
    return api(`puzzles/next?shift=${shift}` + (mode === 'theme' ? `&theme=${arg}` : ''));
  }

  let load = async () => {
    fill(result); fill(buttons);
    rated = null;
    const p = await fetchNext();
    if (!p) return caughtUp();
    current = p; failed = false; hints = 0; over = false;
    if (p.kind === 'mistake') await loadMistake(p); else await solver.load(p);
    const color = board.turn === 'white' ? 'White' : 'Black';
    coach(say, `${color} to move`, p.kind === 'mistake' ? 'From your own game. You went wrong here. Find something better.'
      : mode === 'theme' ? themes[arg].about : 'Checks, captures, threats. Then find the best move.');
    fill(buttons,
      h('button', { onclick: hint }, 'Hint'), h('button', { onclick: giveUp }, 'Show solution'));
  };

  // Your own mistakes accept any move the engine considers about as good as the best.
  async function loadMistake(m) {
    solver.stop();
    const color = m.fen.split(' ')[1] === 'w' ? 'white' : 'black';
    board.set(m.fen, { orientation: color, who: color });
    board.arrows([[m.played.slice(0, 2), m.played.slice(2, 4), 'red']]);
    solver.began = performance.now();
    board.onMove = async move => {
      board.arrows();
      if (m.accept.includes(move.lan) || board.chess.isCheckmate()) { board.allow(null); board.glyph(move.to, 'right', '✓'); return finish(true); }
      if (!failed) { failed = true; api(`mistakes/${m.mid}/result`, { ok: false }); }
      coach(say, move.lan === m.played ? 'That is what you played in the game' : `Not ${move.san}`, 'Try again.', 'bad');
      board.glyph(move.to, 'wrong', '✕'); shake(board.el);
      await wait(500);
      if (current === m && !over) board.undo();
    };
  }

  function hint() {
    if (over) return;
    hints++;
    if (current.kind === 'mistake') board.mark({ hint: [current.best.slice(0, 2)] });
    else solver.hint(hints);
    if (hints === 1) coach(say, 'Hint', 'The marked piece moves.');
  }

  async function giveUp() {
    over = true;
    if (!failed) { failed = true; if (current.kind === 'mistake') api(`mistakes/${current.mid}/result`, { ok: false }); else report(false); }
    fill(buttons);
    if (current.kind === 'mistake') { board.show(current.fen, []); board.play(current.best); } else await solver.reveal();
    finish(false);
  }

  function caughtUp() {
    if (mode === 'daily') return go('/');
    if (mode === 'set') return go('/puzzles/sets');
    coach(say, 'All caught up', 'Nothing is due right now. Puzzles you miss will show up here again.', 'good');
    fill(buttons, h('a.button.primary', { href: '#/puzzles/rated' }, 'Solve rated puzzles'));
  }

  const difficulty = ['rated', 'theme'].includes(mode) && h('label.inline', 'Difficulty',
    h('select', { onchange: e => { shift = Number(e.target.value); } }, [['Easier', -250], ['Normal', 0], ['Harder', 200]].map(([n, v]) => h('option', { value: String(v), selected: v === 0 }, n))));
  stage(root, board, h('div.head', h('h1', title), difficulty), say, buttons, result, meta);
  // Sets own their solver callbacks; restore them after a "mistake" card replaced onMove.
  const solverMove = board.onMove;
  const plain = load;
  load = async () => { board.onMove = solverMove; await plain(); };
  await load();
  const off = keys({ h: hint, f: () => board.flip() });
  return () => { off(); solver.stop(); board.destroy(); };
}

async function race(root, mode) {
  const limit = { rush3: 180, rush5: 300 }[mode] || 0, lives = mode === 'streak' ? 1 : 3;
  const name = { rush3: 'Rush, 3 minutes', rush5: 'Rush, 5 minutes', survival: 'Survival', streak: 'Streak' }[mode];
  const board = new Board();
  const say = h('div.coach'), big = h('div.score', '0'), hearts = h('div.marks'), clock = h('div.clock');
  let score, misses, list, i, timer, ends, live = false, gone = false, ready = api(`puzzles/ladder/${mode}`);
  ready.catch(() => {}); // a failure shows when you press Start
  const solver = new Solver(board, { onWrong: () => answer(false), onSolved: () => answer(true), pause: 200 });

  async function answer(ok) {
    if (!live) return;
    api(`puzzles/${list[i].id}/result`, { solved: ok, ms: solver.ms, mode: mode === 'streak' ? 'streak' : 'rush' }).catch(() => {});
    hearts.append(h('i', { class: ok ? 'ok' : 'miss', title: `Rating ${list[i].rating}` }, ok ? '✓' : '✕'));
    if (ok) { big.textContent = ++score; bump(big); } else misses.push(list[i]);
    if (misses.length >= lives) { await wait(500); return end(); }
    i++;
    if (i >= list.length) return end();
    await wait(ok ? 140 : 500);
    if (live) next();
  }
  async function next() {
    await solver.load(list[i]);
    coach(say, `${board.turn === 'white' ? 'White' : 'Black'} to move`, '');
  }
  async function start() {
    coach(say, 'Loading puzzles…', '');
    list = await (ready || api(`puzzles/ladder/${mode}`));
    ready = null;
    if (gone) return;
    score = 0; misses = []; i = 0; live = true;
    big.textContent = '0'; fill(hearts);
    ends = Date.now() + limit * 1000;
    clearInterval(timer);
    if (limit) timer = setInterval(() => {
      const left = (ends - Date.now()) / 1000;
      clock.textContent = clockText(left);
      clock.classList.toggle('low', left < 20);
      if (left <= 0) end();
    }, 200);
    next();
  }
  async function end() {
    if (!live) return;
    live = false; clearInterval(timer); solver.stop();
    const r = await api('runs', { mode, score });
    coach(say, r.record && score ? `${score}: a new record` : `${score} solved`, misses.length ? 'The ones you missed are in your review queue and will come back.' : 'No mistakes at all.', 'good',
      h('p.muted', `Best: ${r.best}`), h('div.row', h('button.primary', { onclick: start }, 'Play again'), misses.length > 0 && h('a.button', { href: '#/puzzles' }, 'All puzzle modes')));
    if (r.record && score) celebrate(say);
  }
  stage(root, board, h('h1', name), h('div.racehead', big, limit > 0 && clock), say, hearts);
  board.set();
  clock.textContent = clockText(limit);
  coach(say, 'Ready?', `${limit ? `Solve as many as you can in ${limit / 60} minutes. ` : 'Take all the time you need. '}${lives === 1 ? 'One mistake ends the run.' : 'Three mistakes end the run.'} They start easy.`, '', h('button.primary', { onclick: start }, 'Start'));
  return () => { gone = true; live = false; clearInterval(timer); solver.stop(); board.destroy(); };
}

async function sets(root) {
  const list = await api('sets');
  const size = h('select', { 'aria-label': 'Set size' }, [30, 50, 100].map(n => h('option', { value: String(n), selected: n === 50 }, `${n} puzzles`)));
  const time = ms => `${Math.floor(ms / 60000)} min ${Math.round(ms / 1000) % 60} s`;
  add(root, h('h1', 'Repetition sets'),
    h('p.lead', 'Pick a set of slightly easy puzzles and solve all of it. Then do the same set again, faster. After a few rounds you recognize the patterns instead of calculating them. This is known as the Woodpecker method.'),
    h('div.row', size, h('button.primary', { onclick: async e => { e.target.disabled = true; const r = await api('sets', { size: Number(size.value) }); go('/puzzles/set/' + r.id); } }, 'Create a new set')),
    list.map(s => {
      const open = s.cycles.find(c => !c.finished), done = s.cycles.filter(c => c.finished);
      return h('section.setcard', h('div.head', h('h2', `${s.name}, ${s.size} puzzles`), h('div.row',
        h('a.button.primary', { href: '#/puzzles/set/' + s.id }, open && open.pos ? `Continue round ${s.cycles.length} (${open.pos} / ${s.size})` : `Start round ${done.length + 1}`),
        h('button.quiet', { onclick: async () => { if (confirm(`Delete ${s.name} and its rounds?`)) { await api('sets/' + s.id, undefined, 'DELETE'); fill(root); sets(root); } } }, 'Delete'))),
        done.length > 0 && h('table', h('thead', h('tr', ['Round', 'Solved', 'Time', 'Per puzzle'].map(x => h('th', x)))),
          h('tbody', done.map((c, n) => h('tr', h('td', n + 1), h('td', `${Math.round(100 * c.correct / s.size)}%`), h('td', time(c.ms)), h('td', `${(c.ms / s.size / 1000).toFixed(1)} s`))))));
    }));
}
