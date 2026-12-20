import { add, api, h, fill, coach, badge, toast, keys, cap, evalText, LABELS, go } from '../util.js';
import { Board, stage } from '../board.js';
import { evalGraph } from '../charts.js';

export default async function games(root, [id], query) {
  return id ? review(root, Number(id), Number(query.get('at') || 0) - 1) : list(root);
}

async function list(root) {
  const [rows, s] = await Promise.all([api('games'), api('settings')]);
  const user = h('input', { type: 'text', required: true, pattern: '[A-Za-z0-9_\\-]{2,40}', value: s.chesscom || s.lichess || '', id: 'user', autocomplete: 'off' });
  const site = h('select', { 'aria-label': 'Site' }, h('option', { value: 'chess.com' }, 'chess.com'), h('option', { value: 'lichess', selected: !s.chesscom && !!s.lichess }, 'Lichess'));
  const limit = h('select', { 'aria-label': 'How many games' }, [10, 20, 50, 100].map(n => h('option', { value: String(n), selected: n === 20 }, `last ${n} games`)));
  const button = h('button.primary', 'Import');
  const pgn = h('textarea', { rows: 5, placeholder: '1. e4 e5 2. Nf3 …', 'aria-label': 'PGN' }), color = h('select', { 'aria-label': 'Your color' }, h('option', { value: 'white' }, 'I was White'), h('option', { value: 'black' }, 'I was Black'));
  const fresh = rows.filter(g => !g.reviewed && g.source !== 'coach').slice(0, 10);
  add(root, h('h1', 'My games'), h('p.lead', 'Optional, but useful: review a game and its mistakes become puzzles made just for you. Games are read from the public site, no password needed.'),
    h('form.row.import', {
      onsubmit: async e => {
        e.preventDefault(); button.disabled = true; button.textContent = 'Importing…';
        try { const r = await api('games/import', { site: site.value, user: user.value.trim(), limit: Number(limit.value) }); toast(r.added ? `${r.added} new games` : 'No new games'); fill(root); list(root); }
        catch (err) { toast(err.message); button.disabled = false; button.textContent = 'Import'; }
      },
    }, site, h('label.inline', { for: 'user' }, 'Username', user), limit, button),
    h('details', h('summary', 'Paste a game instead'), h('form', { onsubmit: async e => { e.preventDefault(); try { const r = await api('games/paste', { pgn: pgn.value, color: color.value }); go('/games/' + r.id); } catch (err) { toast(err.message); } } }, pgn, h('div.row', color, h('button', 'Add and review')))));
  if (fresh.length > 1) {
    const b = h('button', { onclick: async () => { b.disabled = true; for (const [i, g] of fresh.entries()) { b.textContent = `Reviewing ${i + 1} of ${fresh.length}…`; try { await api(`games/${g.id}/review`, {}); } catch (e) { toast(e.message); } } if (b.isConnected) { fill(root); list(root); } } }, `Review the latest ${fresh.length} at once`);
    add(root, h('div.row', b));
  }
  if (!rows.length) return add(root, h('p.empty', 'No games yet. Import some, or play a bot.'));
  add(root, h('div.scroll', h('table.games', h('thead', h('tr', ['Result', 'Opponent', 'You', 'Opening', 'Accuracy', 'Date', ''].map(x => h('th', x)))),
    h('tbody', rows.map(g => h('tr', h('td', h('span.outcome.' + g.outcome, cap(g.outcome))), h('td', `${g.color === 'white' ? g.black : g.white}${g.opp_rating && g.source !== 'coach' ? ` (${g.opp_rating})` : ''}`), h('td', cap(g.color)), h('td', g.opening), h('td', g.accuracy ? `${g.accuracy}%` : '–'), h('td', g.date), h('td', h('a', { href: '#/games/' + g.id }, g.reviewed ? 'Open' : 'Review'))))))));
}

// The first review of a game takes a moment, so show how far it is. Later visits are instant.
async function analyzed(root, id) {
  const bar = h('i'), text = h('p', 'Stockfish is looking at every position.');
  const note = h('div.notice', h('h2', 'Analyzing your game'), text, h('div.meter', bar));
  const poll = setInterval(async () => {
    const p = await api(`games/${id}/progress`).catch(() => ({}));
    if (!p.total) return;
    if (!note.isConnected) add(root, note);
    bar.style.width = 100 * p.done / p.total + '%';
    text.textContent = `Position ${p.done} of ${p.total}`;
  }, 150);
  try { return await api(`games/${id}/review`, {}); } finally { clearInterval(poll); note.remove(); }
}

async function review(root, id, from) {
  const g = await analyzed(root, id), practice = await api(`games/${id}/mistakes`);
  const board = new Board({ orientation: g.color, evalBar: true }), say = h('div.coach'), list = h('div.moves'), n = g.plies.length;
  const first = g.start.split(' ')[1] === 'b' ? 1 : 0, mineAt = i => ((i + first) % 2 === 0) === (g.color === 'white');
  const ucis = g.plies.map(p => p.uci), deeper = h('a.button', 'Analysis board');
  let at = -1;
  const key = g.plies.map((p, i) => (mineAt(i) && ['mistake', 'blunder'].includes(p.label) ? i : -1)).filter(i => i >= 0);
  const graph = n ? evalGraph(g.plies, first, mineAt, i => { stop(); show(i); }) : null;

  const cells = g.plies.map((p, i) => h('button.ply', { onclick: () => { stop(); show(i); } }, p.san, ['inaccuracy', 'mistake', 'blunder', 'book'].includes(p.label) && badge(p.label)));
  const rows = [];
  for (let i = -first; i < n; i += 2) rows.push(h('li', h('span.num', `${(i + first) / 2 + 1}.`), i < 0 ? h('span', '…') : cells[i], cells[i + 1]));
  fill(list, h('ol', rows));

  function show(i) {
    at = Math.max(-1, Math.min(n - 1, i));
    board.show(g.start, ucis.slice(0, at + 1));
    deeper.href = `#/analysis?fen=${encodeURIComponent(g.start)}&moves=${ucis.join(',')}&at=${at + 1}&view=${g.color}`;
    const p = g.plies[at];
    cells.forEach((c, k) => c.classList.toggle('on', k === at));
    if (at >= 0) { const c = cells[at]; list.scrollTop = c.offsetTop - list.clientHeight / 2; }
    graph?.select(at);
    if (!p) { board.eval(20, null, 52); return summary(); }
    board.eval(p.cp, p.mate, p.win);
    const bad = ['inaccuracy', 'mistake', 'blunder'].includes(p.label);
    if (p.label !== 'good') board.glyph(p.uci.slice(2, 4), p.label, LABELS[p.label][1]);
    if (bad) board.arrows([[p.best.slice(0, 2), p.best.slice(2, 4), 'green']]);
    coach(say, `${p.san}: ${LABELS[p.label][0].toLowerCase()}`, bad ? (mineAt(at) ? p.why : p.why.replace(/\bYour\b/g, 'Their').replace(/\byour\b/g, 'their').replace(/\bYou\b/g, 'They').replace(/\byou\b/g, 'they')) : p.why || '',
      p.label === 'blunder' || p.label === 'mistake' ? 'bad' : p.label === 'inaccuracy' ? 'warn' : p.label === 'best' ? 'good' : '',
      bad && h('p', h('strong', 'Better: '), p.better), bad && h('p.muted.small', p.line),
      h('p.muted.small', `Evaluation ${evalText(p.cp, p.mate)}${p.seconds !== null ? `, ${p.seconds} s on this move` : ''}`));
  }
  function summary() {
    coach(say, 'What to take from this game', '', '', h('ul', g.takeaways.map(t => h('li', t))));
  }
  const count = (k, who) => g.counts[who][k] || 0;
  // Auto-play walks through the game until you step in or it ends.
  let timer = null;
  const playing = h('button', { onclick: () => (timer ? stop() : start()) }, 'Auto-play');
  function stop() { clearInterval(timer); timer = null; playing.textContent = 'Auto-play'; }
  function start() {
    if (at >= n - 1) show(-1);
    playing.textContent = 'Pause';
    timer = setInterval(() => { show(at + 1); if (at >= n - 1) stop(); }, 1100);
  }
  const step = d => { stop(); if (at + d >= -1 && at + d < n) show(at + d); };
  const jump = d => { stop(); const next = d > 0 ? key.find(i => i > at) : [...key].reverse().find(i => i < at); if (next !== undefined) show(next); else toast('No more of your mistakes in that direction.'); };
  stage(root, board,
    h('div.head', h('h1', `${g.white} vs. ${g.black}`), h('span.outcome.' + g.outcome, cap(g.outcome))), h('p.muted', g.opening, g.url && [' · ', h('a', { href: g.url, target: '_blank', rel: 'noopener' }, 'Original game')]),
    // Above everything that changes height, so the buttons never move under the pointer.
    h('div.row.tools', h('button', { onclick: () => step(-1), 'aria-label': 'Previous move' }, '◀'), h('button', { onclick: () => step(1), 'aria-label': 'Next move' }, '▶'), key.length > 0 && h('button.primary', { onclick: () => jump(1) }, 'Next mistake'), playing, h('button', { onclick: () => { stop(); show(-1); } }, 'Start'), h('button', { onclick: () => board.flip() }, 'Flip')),
    list, say,
    h('table.counts', h('thead', h('tr', h('th', ''), h('th', 'You'), h('th', 'Opponent'))), h('tbody',
      h('tr', h('th', 'Accuracy'), h('td', h('strong', g.accuracy.me === null ? '–' : g.accuracy.me + '%')), h('td', h('strong', g.accuracy.them === null ? '–' : g.accuracy.them + '%'))),
      ['best', 'inaccuracy', 'mistake', 'blunder'].map(k => h('tr', h('th', badge(k), ' ' + LABELS[k][0]), h('td', count(k, 'me')), h('td', count(k, 'them')))))),
    h('div.row', practice.length > 0 && h('a.button', { href: '#/puzzles/review' }, `Practice your ${practice.length} mistake${practice.length > 1 ? 's' : ''}`), deeper));
  if (graph) root.querySelector('.boardcol').append(graph.el);
  show(from);
  const off = keys({ ArrowLeft: () => step(-1), ArrowRight: () => step(1), ArrowUp: () => jump(-1), ArrowDown: () => jump(1), Home: () => { stop(); show(-1); }, End: () => { stop(); show(n - 1); }, f: () => board.flip() });
  return () => { stop(); off(); board.destroy(); };
}
