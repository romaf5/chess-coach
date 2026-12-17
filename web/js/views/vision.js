import { add, api, h, fill, coach, sound, wait, bump, celebrate } from '../util.js';
import { Board, stage } from '../board.js';

const FILES = 'abcdefgh';
const randomSquare = () => FILES[Math.floor(Math.random() * 8)] + (1 + Math.floor(Math.random() * 8));

export default async function vision(root, [kind]) {
  if (kind === 'coords') return coords(root);
  if (kind === 'knight') return knight(root);
  if (kind === 'loose' || kind === 'checks') return scan(root, kind);
  const best = (await api('home')).bests;
  const card = (id, title, text) => h('a.card', { href: '#/vision/' + id }, h('strong', title), h('span', text), h('small', best[id] ? `Best: ${best[id]}` : 'Not played yet'));
  add(root, h('h1', 'Board vision'), h('p.lead', 'Most blunders happen because you did not see something. Two minutes here as a warm-up makes everything else easier.'),
    h('div.cards', card('loose', 'Loose pieces', 'Click every enemy piece you could win right now.'), card('checks', 'All the checks', 'Find every check in the position.'),
      card('coords', 'Coordinates', 'Click the named square. Thirty seconds.'), card('knight', 'Knight paths', 'Reach the target in as few jumps as possible.')));
}

async function end(say, mode, score, again, text) {
  const r = await api('runs', { mode, score });
  coach(say, r.record && score ? `${score}: a new record` : `Score: ${score}`, text, 'good', h('p.muted', `Best: ${r.best}`), h('div.row', h('button.primary', { onclick: again }, 'Again'), h('a.button', { href: '#/vision' }, 'Other exercises')));
  if (r.record && score) celebrate(say);
}

async function coords(root) {
  const board = new Board({ coordinates: false }), say = h('div.coach'), target = h('div.score.target', '—'), clock = h('div.clock', '30');
  let want, score = 0, timer, live = false;
  const next = () => { bump(target); let s; do s = randomSquare(); while (s === want); want = s; target.textContent = s; };
  function start() {
    board.set('8/8/8/8/8/8/8/8 w - - 0 1', { orientation: Math.random() < .5 ? 'white' : 'black' });
    score = 0; live = true; next();
    coach(say, `You look from ${board.orientation === 'white' ? 'White' : 'Black'}'s side`, 'Click the square.');
    const ends = Date.now() + 30000;
    clearInterval(timer);
    timer = setInterval(() => {
      const left = Math.ceil((ends - Date.now()) / 1000);
      clock.textContent = Math.max(0, left);
      if (left <= 0) { clearInterval(timer); live = false; target.textContent = '—'; end(say, 'coords', score, start, 'Knowing the squares by name makes lessons and notation easy to follow.'); }
    }, 200);
  }
  board.onSquare = sq => {
    if (!live) return;
    const ok = sq === want;
    board.mark(ok ? { right: [sq] } : { wrong: [sq], right: [want] });
    if (ok) score++; else sound.play('bad');
    next();
  };
  stage(root, board, h('h1', 'Coordinates'), h('div.racehead', target, clock), say);
  board.set('8/8/8/8/8/8/8/8 w - - 0 1');
  coach(say, 'Ready?', 'A square name appears. Click it. Files are letters, ranks are numbers.', '', h('button.primary', { onclick: start }, 'Start'));
  return () => { clearInterval(timer); board.destroy(); };
}

async function scan(root, kind) {
  const ROUNDS = 8, board = new Board(), say = h('div.coach'), marks = h('div.marks'), after = h('div.row');
  let d, found, clean, round, score;
  const total = () => (kind === 'loose' ? d.squares : d.moves).length;
  function start() { round = 0; score = 0; fill(marks); next(); }
  async function next() {
    fill(after);
    if (round >= ROUNDS) return end(say, kind, score, start, `${score} of ${ROUNDS} positions without an error.`);
    round++;
    d = await api('vision/' + kind);
    found = new Set(); clean = true;
    board.set(d.fen, { orientation: d.color, who: kind === 'checks' ? d.color : null });
    prompt();
  }
  function prompt(note = '') {
    const side = d.color === 'white' ? 'White' : 'Black', left = total() - found.size;
    coach(say, kind === 'loose' ? `You are ${side}. What can you win?` : `You are ${side}. Find every check.`, note || (kind === 'loose' ? `Click the enemy pieces and pawns that are not protected well enough. ${left} to find.` : `Play each checking move. ${left} to find.`), note ? 'bad' : '');
    fill(after, h('button', { onclick: giveUp }, 'Show me'));
  }
  function finish() {
    marks.append(h('i', { class: clean ? 'ok' : 'miss' }, clean ? '✓' : '✕'));
    if (clean) { score++; sound.play('good'); }
    board.allow(null);
    coach(say, clean ? 'All found' : 'That is all of them', kind === 'loose' ? d.squares.join(', ') : d.moves.map(m => m.san).join(', '), clean ? 'good' : '');
    fill(after, h('button.primary', { onclick: next }, round >= ROUNDS ? 'Finish' : 'Next'));
    after.firstChild.focus({ preventScroll: true });
  }
  function giveUp() {
    clean = false;
    if (kind === 'loose') board.mark({ right: d.squares }); else board.arrows(d.moves.map(m => [m.uci.slice(0, 2), m.uci.slice(2, 4)]));
    finish();
  }
  if (kind === 'loose') board.onSquare = sq => {
    if (!d || found.size >= total() || after.querySelector('.primary')) return;
    if (d.squares.includes(sq)) { found.add(sq); board.mark({ right: [...found] }); if (found.size === total()) finish(); else prompt(); }
    else if (board.chess.get(sq)) { clean = false; board.mark({ right: [...found], wrong: [sq] }); prompt(`${sq} is protected well enough, or it is your own piece. ${total() - found.size} to find.`); }
  };
  board.onMove = async move => {
    const hit = d.moves.some(m => m.uci === move.lan);
    await wait(250);
    board.undo();
    if (hit) found.add(move.lan); else clean = false;
    board.arrows([...found].map(u => [u.slice(0, 2), u.slice(2, 4)]));
    if (found.size === total()) finish(); else prompt(hit ? '' : `${move.san} is not a check. ${total() - found.size} to find.`);
  };
  stage(root, board, h('h1', kind === 'loose' ? 'Loose pieces' : 'All the checks'), say, after, marks);
  start();
  return () => board.destroy();
}

async function knight(root) {
  const board = new Board({ coordinates: true }), say = h('div.coach'), marks = h('div.marks');
  let at, goal, best, jumps, score, round, live = false;
  const reach = sq => [[1, 2], [2, 1], [-1, 2], [-2, 1], [1, -2], [2, -1], [-1, -2], [-2, -1]]
    .map(([f, r]) => [FILES.indexOf(sq[0]) + f, Number(sq[1]) + r]).filter(([f, r]) => f >= 0 && f < 8 && r >= 1 && r <= 8).map(([f, r]) => FILES[f] + r);
  const distance = (a, b) => { let edge = [a], seen = new Set(edge), n = 0; while (!seen.has(b)) { n++; edge = edge.flatMap(reach).filter(s => !seen.has(s) && seen.add(s)); } return n; };
  function draw() {
    const rows = [8, 7, 6, 5, 4, 3, 2, 1].map(r => [...FILES].map(f => (f + r === at ? 'N' : '1')).join('').replace(/1+/g, m => m.length));
    board.set(rows.join('/') + ' w - - 0 1', { slide: jumps > 0 }); board.mark({ goal: [goal] });
  }
  function start() { score = 0; round = 0; fill(marks); next(); }
  function next() {
    if (round++ >= 8) { live = false; return end(say, 'knight', score, start, `${score} of 8 by the shortest path.`); }
    do { at = randomSquare(); goal = randomSquare(); best = distance(at, goal); } while (best < 2);
    jumps = 0; live = true; draw();
    coach(say, `Reach ${goal}`, `The shortest way takes ${best} jumps. Click the squares one by one.`);
  }
  board.onSquare = async sq => {
    if (!live || !reach(at).includes(sq)) return;
    at = sq; jumps++; draw(); sound.play('move');
    if (at !== goal) return;
    const ok = jumps === best; live = false;
    score += ok;
    marks.append(h('i', { class: ok ? 'ok' : 'miss' }, ok ? '✓' : '✕'));
    coach(say, ok ? 'Shortest path' : `${jumps} jumps, ${best} were possible`, '', ok ? 'good' : '');
    await wait(650); next();
  };
  stage(root, board, h('h1', 'Knight paths'), say, marks);
  start();
  return () => { live = false; board.destroy(); };
}
