import { add, api, h, fill, coach, sound, keys, celebrate } from '../util.js';
import { Board, stage } from '../board.js';

export default async function endgames(root, [id]) {
  const all = await api('endgames');
  if (!id) {
    const groups = [...new Set(all.map(d => d.group))];
    add(root, h('h1', 'Endgames'), h('p.lead', 'You play against perfect defense. With few pieces left, exact endgame tables judge every move, so you learn at once when a win slips away.'),
      groups.map(g => h('section', h('h2', g), h('div.cards', all.filter(d => d.group === g).map(d =>
        h('a.card', { href: '#/endgames/' + d.id, class: d.times ? 'known' : '' }, h('strong', d.name), h('span', d.idea), h('small', `${d.goal === 'win' ? 'Win it' : 'Hold the draw'}${d.times ? `, solved ${d.times}×` : ''}`)))))));
    return;
  }
  const board = new Board(), say = h('div.coach'), buttons = h('div.row'), steps = h('details', h('summary', 'How it works'));
  let d, live = false, run = 0;

  async function load() {
    d = await api('endgames/' + id);
    live = true; run++;
    board.set(d.fen, { orientation: d.side, who: d.side });
    fill(steps, h('summary', 'How it works'), h('ol', d.steps.map(s => h('li', s))));
    steps.open = !d.times && !all.find(x => x.id === id).times;
    coach(say, d.goal === 'win' ? `${d.side === 'white' ? 'White' : 'Black'} to move and win` : `${d.side === 'white' ? 'White' : 'Black'} to move and draw`, d.idea);
    tools();
  }
  const tools = () => fill(buttons, h('button', { onclick: hint }, 'Hint'), h('button', { onclick: takeback }, 'Take back'), h('button', { onclick: load }, 'Restart'));

  // Back to your own last decision, also while the defense is still thinking.
  function takeback() {
    if (!board.ucis.length) return;
    run++;
    board.undo();
    if (board.turn !== d.side) board.undo();
    board.arrows(); board.allow(d.side);
    coach(say, 'Taken back', d.idea);
  }

  board.onMove = () => step(false);
  async function step(insist) {
    const id2 = run;
    board.allow(null); board.arrows();
    const r = await api(`endgames/${id}/step`, { ...board.position(), insist });
    if (id2 !== run) return;
    if (r.status === 'slipped') {
      sound.play('bad');
      return coach(say, 'Careful', r.message, 'bad', h('div.row',
        h('button.primary', { onclick: () => { board.undo(); board.allow(d.side); coach(say, 'Try another move', d.idea); } }, 'Take it back'),
        h('button', { onclick: () => { board.undo(); board.allow(d.side); coach(say, `Better was ${r.better}`, ''); } }, 'Show a better move'),
        h('button.quiet', { onclick: () => step(true) }, 'Play on')));
    }
    if (r.reply) board.play(r.reply);
    if (r.status === 'playing') { coach(say, d.goal === 'win' ? 'Still winning' : 'Still a draw', d.idea); return board.allow(d.side); }
    live = false;
    const ok = r.status === 'success', next = all[all.findIndex(x => x.id === id) + 1];
    sound.play(ok ? 'good' : 'bad');
    if (ok) celebrate(board.el);
    coach(say, ok ? 'Done' : 'Not this time', r.message, ok ? 'good' : 'bad');
    fill(buttons, h('button', { class: ok ? '' : 'primary', onclick: load }, ok ? (d.random ? 'New position' : 'Again') : 'Try again'), ok && next && h('a.button.primary', { href: '#/endgames/' + next.id }, 'Next: ' + next.name));
  }
  async function hint() {
    if (!live || board.turn !== d.side) return;
    const r = await api('play/hint', board.position());
    board.arrows([[r.best.slice(0, 2), r.best.slice(2, 4)]]);
  }
  stage(root, board, h('div.head', h('h1', all.find(x => x.id === id).name), h('a', { href: '#/endgames' }, 'All endgames')), say, buttons, steps);
  await load();
  const off = keys({ h: hint, r: load, f: () => board.flip() });
  return () => { run++; off(); board.destroy(); };
}
