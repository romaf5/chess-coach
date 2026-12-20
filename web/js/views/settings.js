import { add, api, h, toast, sound } from '../util.js';
import { applyTheme } from '../app.js';
import { applyFestive } from '../festive.js';

export default async function settings(root) {
  const s = await api('settings');
  const save = async v => { try { await api('settings', v); toast('Saved'); } catch (e) { toast(e.message); } };
  const field = (label, input, note) => h('label.field', h('span', label), input, note && h('small', note));
  const choice = (options, value, set) => h('select', { onchange: e => set(e.target.value) }, options.map(([v, n]) => h('option', { value: String(v), selected: v === value }, n)));
  add(root, h('h1', 'Settings'), h('div.columns.even', h('div.fields',
    field('Your chess.com rating', h('input', { type: 'number', min: 100, max: 3000, value: s.level, onchange: e => save({ level: Number(e.target.value) }) }), 'Sets the default bot strength and your first puzzle rating.'),
    field('Training time per day', choice([[15, '15 minutes'], [30, '30 minutes'], [45, '45 minutes'], [60, '60 minutes']], s.minutes, v => save({ minutes: Number(v) }))),
    field('Appearance', choice([['auto', 'Same as my system'], ['light', 'Light'], ['dark', 'Dark']], s.theme, v => { applyTheme(v); save({ theme: v }); })),
    field('Winter look', choice([['auto', 'In December and early January'], ['on', 'All year'], ['off', 'Off']], s.festive, v => { applyFestive(v); save({ festive: v }); }), 'Snow, lights, and a tree that lights up as you train.'),
    field('Sounds', choice([['on', 'On'], ['off', 'Off']], s.sound ? 'on' : 'off', v => { sound.on = v === 'on'; save({ sound: sound.on }); }))),
    h('section', h('h2', 'Your data'), h('p.muted', 'Everything you do is stored in one file on this computer: ', h('code', 'data/coach.db'), '. Copy it to back up your progress.'),
    h('h2', 'Keyboard'), h('dl.scan', [['H', 'Hint'], ['T', 'Show the threat (while playing)'], ['F', 'Flip the board'], ['1 / 2', 'Choose a move in the blunder preventer'], ['← →', 'Step through a game'], ['↑ ↓', 'Jump between your mistakes in a game']].map(([k, v]) => h('div', h('dt', k), h('dd', v)))),
    h('p.muted.small', 'Engine: Stockfish. Puzzles, opening names and endgame tables: Lichess. Board: Chessground.'))));
}
