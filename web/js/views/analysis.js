import { api, h, fill, coach, toast, keys, evalText, wait } from '../util.js';
import { Board, stage, sans, START } from '../board.js';

export default async function analysis(root, _parts, query) {
  const board = new Board({ evalBar: true, orientation: query.get('view') === 'black' ? 'black' : 'white' }), say = h('div.coach'), lines = h('ol.enginelines'), list = h('div.moves'), scanBox = h('div'), name = h('p.muted');
  let start = query.get('fen') || START, main = (query.get('moves') || '').split(',').filter(Boolean), at = Math.min(main.length, Number(query.get('at') ?? main.length) || 0), ask = 0, showEngine = true, named = null, names = [];

  function load(n) {
    board.show(start, main.slice(0, n), 'both');
    at = n; draw(); think();
  }
  // The whole line stays listed, so you can step back and still jump ahead.
  function draw() {
    const line = start + main;
    if (line !== named) { named = line; names = sans(start, main); }
    const first = start.split(' ')[1] === 'b' ? 1 : 0, rows = [], n = names.length;
    const ply = i => (i < 0 ? h('span', '…') : i < n && h('button.ply', { class: i === at - 1 ? 'on' : '', onclick: () => load(i + 1) }, names[i]));
    for (let i = -first; i < n; i += 2) rows.push(h('li', h('span.num', `${(i + first) / 2 + 1}.`), ply(i), ply(i + 1)));
    fill(list, n ? h('ol', rows) : h('p.muted.small', 'Move pieces for either side, or load a game below.'));
    const on = list.querySelector('.on');
    list.scrollTop = on ? on.offsetTop - list.clientHeight / 2 : 0;
  }
  async function think() {
    const id = ++ask;
    await wait(60); // skip positions you only step through
    if (id !== ask) return;
    for (const depth of [10, 18]) { // a quick answer first, then the deep one
      let r;
      try { r = await api('analyse', { ...board.position(), depth, lines: 3 }); } catch (e) { if (id === ask) toast(e.message); return; }
      if (id !== ask) return;
      report(r);
      if (r.over) return;
    }
  }
  function report(r) {
    name.textContent = r.opening || '';
    const top = r.lines[0];
    board.eval(top?.cp ?? 0, top?.mate, r.win);
    if (r.over) { coach(say, r.over === '1/2-1/2' ? 'Draw' : 'Checkmate', ''); fill(lines); fill(scanBox); return; }
    if (showEngine) {
      board.arrows(r.lines.slice(0, 1).map(l => [l.moves[0].slice(0, 2), l.moves[0].slice(2, 4)]));
      const exact = r.verdict === null ? '' : ` Endgame tables: ${['this is lost', 'this is a draw', 'this is won'][r.verdict + 1]} for the side to move.`;
      coach(say, `Best: ${top.idea.split(' ')[0]}`, top.idea + exact);
      fill(lines, r.lines.map(l => h('li', h('button', { onclick: () => { main = [...board.ucis, l.moves[0]]; load(main.length); } }, h('b', evalText(l.cp, l.mate)), h('span', l.san)))));
    } else { coach(say, 'Engine hidden', 'Make up your own mind first. Use the scan below as a checklist.'); fill(lines); }
    const s = r.scan, row = (t, items) => h('div', h('dt', t), h('dd', items.length ? items.join(', ') : 'none'));
    fill(scanBox, h('h2', 'Position scan'), h('dl.scan', row('Checks', s.checks.map(c => c.san)), row('Captures', s.captures.slice(0, 8).map(c => `${c.san} (${c.note})`)), row('Your pieces in danger', s.mine_loose.map(x => x.text)), row('Their pieces in danger', s.theirs_loose.map(x => x.text))));
  }
  board.onMove = () => { if (board.ucis.join() !== main.slice(0, board.ucis.length).join()) main = [...board.ucis]; at = board.ucis.length; board.arrows(); draw(); think(); };
  const step = d => { const n = Math.max(0, Math.min(main.length, at + d)); if (n !== at) load(n); };
  const box = h('textarea', { rows: 4, 'aria-label': 'PGN or FEN', placeholder: 'Paste a PGN or FEN' });
  stage(root, board, h('div.head', h('h1', 'Analysis'), h('label.inline', h('input', { type: 'checkbox', checked: true, onchange: e => { showEngine = e.target.checked; board.arrows(); think(); } }), 'Show engine')),
    h('div.row.tools', h('button', { onclick: () => step(-1), 'aria-label': 'Previous move' }, '◀'), h('button', { onclick: () => step(1), 'aria-label': 'Next move' }, '▶'), h('button', { onclick: () => board.flip() }, 'Flip'), h('button', { onclick: () => { start = START; main = []; load(0); } }, 'New board'),
      h('button', { onclick: () => { location.hash = `/play?color=${board.turn}&fen=${encodeURIComponent(board.fen)}`; } }, 'Play from here')),
    name, say, lines, list, scanBox,
    h('details', h('summary', 'Load a game or position'), h('form', { onsubmit: async e => { e.preventDefault(); try { const r = await api('analyse/load', { pgn: box.value }); start = r.start; main = r.moves; load(main.length); } catch (err) { toast(err.message); } } }, box, h('button', 'Load'))));
  load(at);
  const off = keys({ ArrowLeft: () => step(-1), ArrowRight: () => step(1), f: () => board.flip() });
  return () => { ask++; off(); board.destroy(); };
}
