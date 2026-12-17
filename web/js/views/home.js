import { add, api, h, fill, toast, celebrate } from '../util.js';
import { Board } from '../board.js';
import { heatmap } from '../charts.js';

export default async function home(root) {
  const [d, daily, p] = await Promise.all([api('home'), api('puzzles/daily'), api('progress')]);
  const left = d.tasks.filter(t => t.done < t.target);
  const next = left[0];

  if (!d.settings.configured) add(root, welcome(d.settings, () => { fill(root); home(root); }));

  add(root, h('header.today',
    h('div', h('h1', 'Today'), h('p.muted', left.length
      ? `About ${left.reduce((n, t) => n + t.minutes, 0)} minutes left. Stop whenever you like, the plan starts fresh tomorrow.`
      : 'Plan complete. Anything from here is a bonus.')),
    next && h('a.button.primary', { href: next.link }, d.tasks.some(t => t.done) ? 'Continue training' : 'Start training')));

  const share = 100 * d.tasks.reduce((n, t) => n + Math.min(1, t.done / t.target), 0) / Math.max(1, d.tasks.length);
  add(root, h('div.meter', { role: 'progressbar', 'aria-label': 'Plan for today', 'aria-valuenow': Math.round(share), 'aria-valuemin': 0, 'aria-valuemax': 100 }, h('i', { style: `width:${share}%` })));
  const today = new Date().toDateString();
  if (!left.length && localStorage.celebrated !== today) { localStorage.celebrated = today; setTimeout(() => celebrate(root.querySelector('.today') || root), 300); }

  const board = new Board({ coordinates: false });
  board.set(daily.fen, { orientation: daily.fen.split(' ')[1] === 'w' ? 'black' : 'white' });
  board.play(daily.moves[0], true);
  add(root, h('div.columns',
    h('section',
      h('ol.plan', d.tasks.map(t => {
        const done = t.done >= t.target;
        return h('li', { class: done ? 'done' : t === next ? 'next' : '' },
          h('a', { href: t.link },
            h('span.tick', { 'aria-label': done ? 'Done' : 'To do' }, done ? '✓' : ''),
            h('span.what', h('strong', t.title), h('small', t.why)),
            h('span.count', t.target > 1 ? `${t.done} / ${t.target}` : `${t.minutes} min`)));
      })),
      h('h2', 'Your last 14 weeks'), heatmap(p.activity),
      h('p.muted.small', d.streak ? `${d.streak} day${d.streak > 1 ? 's' : ''} in a row.` : 'Train today to start a streak.')),
    h('aside',
      h('dl.stats',
        h('div', h('dt', 'Puzzle rating'), h('dd', d.rating)),
        h('div', h('dt', 'Day streak'), h('dd', d.streak)),
        h('div', h('dt', 'Due for review'), h('dd', d.due.puzzle + d.due.mistake + d.due.opening))),
      h('a.dailycard', { href: '#/puzzles/daily' }, board.el,
        h('strong', daily.done ? 'Puzzle of the day: solved' : 'Puzzle of the day'),
        h('small', (daily.fen.split(' ')[1] === 'w' ? 'Black' : 'White') + ' to move')))));
  board.ground.redrawAll();
  return () => board.destroy();
}

function welcome(s, done) {
  const level = h('input', { type: 'number', min: 100, max: 3000, value: s.level, id: 'lvl' });
  const minutes = h('select', { id: 'mins' }, [15, 30, 45, 60].map(m => h('option', { value: String(m), selected: m === s.minutes }, `${m} minutes`)));
  return h('form.notice', {
    onsubmit: async e => {
      e.preventDefault();
      try {
        await api('settings', { level: Number(level.value), minutes: Number(minutes.value), configured: true });
        done();
      } catch (err) { toast(err.message); }
    },
  }, h('h2', 'Two questions to set your level'),
    h('div.row', h('label', { for: 'lvl' }, 'Your chess.com rating', level), h('label', { for: 'mins' }, 'Time per day', minutes), h('button.primary', 'Make my plan')));
}
