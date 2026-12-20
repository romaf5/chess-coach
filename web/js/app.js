// Shell and router. Each page is a module in views/ that fills the main area.
import { api, fill, h, sound } from './util.js';
import { applyFestive } from './festive.js';

const PAGES = [
  ['', 'Today', 'home'],
  ['play', 'Play', 'play'],
  ['puzzles', 'Puzzles', 'puzzles'],
  ['trainers', 'Trainers', 'trainers'],
  ['vision', 'Board vision', 'vision'],
  ['learn', 'Lessons', 'learn'],
  ['openings', 'Openings', 'openings'],
  ['traps', 'Traps', 'traps'],
  ['endgames', 'Endgames', 'endgames'],
  ['games', 'My games', 'games'],
  ['analysis', 'Analysis', 'analysis'],
  ['progress', 'Progress', 'progress'],
  ['settings', 'Settings', 'settings'],
];

const nav = document.getElementById('nav'), view = document.getElementById('view');
let cleanup = null, visit = 0;

// The navigation is built once. A highlight slides to the current page.
const pill = h('span.pill', { 'aria-hidden': 'true' });
const links = new Map(PAGES.map(([slug, title]) => [slug, h('a', { href: '#/' + slug }, title)]));
fill(nav, h('a.brand', { href: '#/' }, 'Chess Coach'), pill, [...links.values()]);
function place() {
  const a = nav.querySelector('[aria-current]');
  if (a) pill.style.cssText = `width:${a.offsetWidth}px;height:${a.offsetHeight}px;transform:translate(${a.offsetLeft}px, ${a.offsetTop}px)`;
}
function select(slug) {
  for (const [key, a] of links) if (key === slug) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
  links.get(slug).scrollIntoView({ block: 'nearest', inline: 'center' });
  place();
}
new ResizeObserver(place).observe(nav);
document.fonts.ready.then(place);

export function applyTheme(theme) {
  if (theme === 'auto') delete document.documentElement.dataset.theme;
  else document.documentElement.dataset.theme = theme;
}

async function route() {
  const mine = ++visit;
  const [path, query] = location.hash.replace(/^#\/?/, '').split('?');
  const parts = path.split('/').filter(Boolean).map(decodeURIComponent);
  const page = PAGES.find(p => p[0] === (parts[0] || '')) || PAGES[0];
  cleanup?.();
  cleanup = null;
  select(page[0]);
  document.title = `${page[1]} · Chess Coach`;
  // The old page stays until the new one is ready, or for a moment if it is slow. No blank flash.
  for (const old of view.children) old.inert = true;
  const root = h('div.page.arriving', { class: 'page-' + page[2] });
  view.append(root);
  const arrive = () => {
    if (mine !== visit || !root.classList.contains('arriving')) return;
    for (const old of [...view.children]) if (old !== root) old.remove();
    root.classList.replace('arriving', 'enter');
    window.scrollTo(0, 0);
  };
  const slow = setTimeout(() => { arrive(); if (mine === visit) document.body.classList.add('loading'); }, 140);
  try {
    const module = await import(`./views/${page[2]}.js`);
    if (mine !== visit) return;
    const result = await module.default(root, parts.slice(1), new URLSearchParams(query));
    const done = typeof result === 'function' ? result : null; // pages may return a cleanup function
    if (mine !== visit) done?.();
    else cleanup = done;
  } catch (e) {
    console.error(e);
    if (mine === visit) root.append(h('div.notice.bad', h('p', e.message), h('button', { onclick: route }, 'Try again')));
  } finally {
    clearTimeout(slow);
    if (mine === visit) { arrive(); document.body.classList.remove('loading'); } else root.remove();
  }
}

api('settings').then(s => { sound.on = s.sound; applyTheme(s.theme); applyFestive(s.festive); }).catch(() => {});
addEventListener('hashchange', route);
route();
// Load the other pages once things are quiet, so opening them is instant.
setTimeout(() => { for (const p of PAGES) import(`./views/${p[2]}.js`).catch(() => {}); }, 1200);
