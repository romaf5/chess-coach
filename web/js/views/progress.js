import { add, api, h, cap } from '../util.js';
import { lineChart, bars, heatmap } from '../charts.js';

export default async function progress(root) {
  const p = await api('progress'), g = p.games, modes = { rush3: 'Rush, 3 min', rush5: 'Rush, 5 min', survival: 'Survival', streak: 'Streak', loose: 'Loose pieces', checks: 'All the checks', coords: 'Coordinates', knight: 'Knight paths' };
  const table = (head, rows) => h('details', h('summary', 'Show as table'), h('table', h('thead', h('tr', head.map(x => h('th', x)))), h('tbody', rows.map(r => h('tr', r.map(x => h('td', x)))))));
  const themes = p.themes.filter(t => t.n >= 5).sort((a, b) => a.solved - b.solved).slice(0, 14);
  add(root, h('h1', 'Progress'),
    h('dl.stats.wide', [['Day streak', p.streak], ['Puzzles done', p.puzzles.n], ['Solved', p.puzzles.n ? Math.round(100 * p.puzzles.solved / p.puzzles.n) + '%' : '–'], ['Games reviewed', g.reviewed]].map(([k, v]) => h('div', h('dt', k), h('dd', v)))),
    h('div.columns.even',
      h('section', h('h2', 'Puzzle rating'), p.rating.length ? [lineChart(p.rating.map(r => ({ y: r.rating, title: r.day })), { label: 'Puzzle rating' }), p.rating.length > 1 && table(['Day', 'Rating'], p.rating.map(r => [r.day, r.rating]))] : h('p.empty', 'Solve some rated puzzles and your curve starts here.')),
      h('section', h('h2', 'Training days'), heatmap(p.activity), h('h2', 'Records'), Object.keys(p.bests).length ? h('dl.records', Object.entries(p.bests).map(([k, v]) => h('div', h('dt', modes[k] || k), h('dd', v)))) : h('p.empty', 'Play a Rush or a vision exercise to set a record.'))),
    h('section', h('h2', 'Tactics by theme'), h('p.muted', 'Share solved, lowest first. Click one to train it.'),
      themes.length ? bars(themes.map(t => ({ name: t.name, value: t.solved, text: `${t.solved}%`, title: `${t.n} puzzles`, href: '#/puzzles/theme/' + t.id }))) : h('p.empty', 'Themes appear after a few puzzles.')));
  if (!g.reviewed) return add(root, h('section', h('h2', 'Your games'), h('p.empty', 'Review games to see which mistakes repeat. ', h('a', { href: '#/games' }, 'Go to my games'))));
  const most = Math.max(...g.mistakes.map(m => m.n), 1), total = Object.values(g.phases).reduce((a, b) => a + b, 0);
  // Advise on something concrete when there is one; "plans" only if nothing else stands out.
  const work = g.mistakes.find(m => m.id !== 'positional' && m.n > 1) || g.mistakes[0];
  add(root, h('section', h('h2', 'What goes wrong in your games'), bars(g.mistakes.map(m => ({ name: m.name, value: 100 * m.n / most, text: String(m.n), title: m.advice, href: m.link }))),
    g.mistakes.length > 0 && h('div.notice', h('p', h('strong', `Work on this first: ${work.name.toLowerCase()}. `), work.advice), h('a.button.primary', { href: work.link }, work.action)),
    total > 0 && h('p', `Mistakes by phase: ${['opening', 'middlegame', 'endgame'].map(k => `${Math.round(100 * (g.phases[k] || 0) / total)}% ${k}`).join(', ')}.`),
    g.quick.of > 4 && h('p', `${g.quick.n} of ${g.quick.of} mistakes were played in under five seconds.`)),
    g.accuracy.length > 1 && h('section', h('h2', 'Accuracy per game'), lineChart(g.accuracy.map(a => ({ y: Math.round(a.accuracy), title: a.day, detail: a.outcome })), { label: 'Accuracy', unit: '%' }), table(['Date', 'Accuracy', 'Result'], g.accuracy.map(a => [a.day, a.accuracy + '%', cap(a.outcome)]))),
    g.openings.length > 0 && h('section', h('h2', 'Your openings'), h('div.scroll', h('table', h('thead', h('tr', ['Opening', 'As', 'Won', 'Drawn', 'Lost'].map(x => h('th', x)))), h('tbody', g.openings.map(o => h('tr', [o.name, cap(o.color), o.win, o.draw, o.loss].map(x => h('td', x)))))))));
}
