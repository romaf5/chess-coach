// The winter look: a village of chess pieces on the Today page, and a tree that lights up as you train.
// Colors, snow and the string of lights are in css/festive.css. index.html decides if it is winter.
import { celebrate, h, sound } from './util.js';

export const festive = () => 'festive' in document.documentElement.dataset;
export function applyFestive(mode) {
  localStorage.festive = mode;
  document.documentElement.toggleAttribute('data-festive', window.isWinter(mode));
}

// What day is it? [headline, note]
export function greeting(now = new Date()) {
  const month = now.getMonth(), day = now.getDate(), left = `${32 - day} days to New Year`;
  if (month === 11) {
    if (day < 24) return [`${25 - day} days to Christmas`, `${left}.`];
    if (day < 26) return [day === 24 ? 'Christmas Eve' : 'Merry Christmas', `${left}.`];
    if (day < 31) return [left, ''];
    const s = Math.ceil((new Date(now.getFullYear() + 1, 0) - now) / 1000), two = n => String(n).padStart(2, '0');
    return [`New Year in ${Math.floor(s / 3600)}:${two(Math.floor(s / 60) % 60)}:${two(s % 60)}`, ''];
  }
  if (month === 0 && day < 14) return [`Happy New Year ${now.getFullYear()}`, ''];
  if (month === 0 && day === 14) return ['Happy Old New Year', ''];
  return ['Today', ''];
}

const svg = markup => { const t = document.createElement('template'); t.innerHTML = `<svg xmlns="http://www.w3.org/2000/svg">${markup}</svg>`; return t.content.firstChild.firstChild; };

// A rook as a tower with lit windows.
const tower = (x, y, s, windows) => `<g transform="translate(${x} ${y}) scale(${s})">
  <path class="stone" d="M-26 0l5-62h42l5 62z"/><path class="shade" d="M6 0l3-62h12l5 62z"/>
  <path class="stone" d="M-28-62v-24h12v8h9v-8h14v8h9v-8h12v24z"/><path class="shade" d="M12-62v-16h4v-8h12v24z"/>
  <path class="snow" d="M-30-84c0-6 16-6 16 0zM-9-84c0-6 18-6 18 0zM14-84c0-6 16-6 16 0zM-32-60c4-5 60-5 64 0z"/>
  ${windows.map(([wx, wy], i) => `<path class="window w${i % 3}" d="M${wx - 5} ${wy}v-9a5 5 0 0110 0v9z"/>`).join('')}
  <path class="door" d="M-8 0v-14a8 8 0 0116 0v14z"/><circle class="wreath" cy="-13" r="3.6"/></g>`;

const TIERS = [[150, 218, 80], [112, 180, 64], [78, 139, 47], [48, 99, 31]];
const tier = ([top, low, half]) => `<path class="fir" d="M0 ${top}C${half * .3} ${top + 26} ${half * .62} ${low - 18} ${half} ${low - 3}Q${half * .72} ${low + 7} ${half * .48} ${low}Q${half * .24} ${low + 10} 0 ${low + 2}Q${-half * .24} ${low + 10} ${-half * .48} ${low}Q${-half * .72} ${low + 7} ${-half} ${low - 3}C${-half * .62} ${low - 18} ${-half * .3} ${top + 26} 0 ${top}z"/>
  <path class="frost" d="M${-half} ${low - 3}C${-half * .62} ${low - 18} ${-half * .3} ${top + 26} 0 ${top}C${-half * .2} ${top + 30} ${-half * .42} ${low - 14} ${-half} ${low - 3}z"/>`;
const strand = (y, half, dip) => Array.from({ length: 7 }, (_, i) => { const t = i / 3 - 1; return `<circle class="lamp l${i % 3}" cx="${(t * half).toFixed(1)}" cy="${(y + dip * (1 - t * t)).toFixed(1)}" r="2"/>`; }).join('');
const BAUBLES = [[-17, 122], [19, 126], [-36, 163], [2, 158], [38, 166], [-20, 203], [25, 204], [-58, 205], [60, 206], [0, 90]];

const STAGE = `<svg class="village" viewBox="0 0 1200 250" width="1200" height="250" aria-hidden="true">
  <defs>${['#ff5a5f', '#ffc94d', '#7cc4ff', '#ffd368', '#fdf3d3'].map((c, i) => `<radialGradient id="glow${i}"><stop stop-color="${c}" stop-opacity=".75"/><stop offset=".45" stop-color="${c}" stop-opacity=".28"/><stop offset="1" stop-color="${c}" stop-opacity="0"/></radialGradient>`).join('')}</defs>
  <g class="moon"><circle cx="944" cy="48" r="70" fill="url(#glow4)" opacity=".5"/><circle cx="944" cy="48" r="20"/></g>
  <path class="far" d="M-2600 250V206C-1800 150-1100 214-500 182C-200 166 0 196 220 178C420 160 560 196 740 172C900 152 1040 190 1200 168V250z"/>
  <g class="pines"><path d="M430 196l11-34 11 34zM452 198l9-28 9 28zM318 192l10-31 10 31zM640 190l9-27 9 27zM610 194l12-38 12 38zM150 194l9-28 9 28zM172 194l12-37 12 37z"/></g>
  ${tower(742, 216, .82, [[-9, -34], [9, -34], [0, -50]])}${tower(836, 222, 1.12, [[-10, -34], [10, -34], [0, -47]])}
  <path class="near" d="M-2600 250V222C-1900 196-1200 232-600 214C-200 202 100 226 380 214C600 206 760 224 900 216C1020 210 1100 220 1200 214V250z"/>
  <g transform="translate(884 176) scale(1.18)"><path class="antler" d="M18 8C16 2 12 0 9-5M14.5 1C11 1 9 0 7-1M20 7C22 1 26-1 28-6M22.5 1C26 1 28 0 30-1"/>
    <path class="deer" d="M22 10C32.5 11 38.5 18 38 39H15C15 30 25 32.5 23 18"/><path class="deer" d="M24 18C24.38 20.91 18.45 25.37 16 27 13 29 13.18 31.34 11 31 9.958 30.06 12.41 27.96 11 28 10 28 11.19 29.23 10 30 9 30 5.997 31 6 26 6 24 12 14 12 14S13.89 12.1 14 10.5C13.27 9.506 13.5 8.5 13.5 7.5 14.5 6.5 16.5 10 16.5 10H18.5S19.28 8.008 21 7C22 7 22 10 22 10"/>
    <circle class="nose" cx="7.2" cy="26.5" r="2.6"/><circle cx="14.8" cy="15.8" r="1.2" fill="#1c1210"/><path class="scarf" d="M23.5 27.5C28 30 34 30.5 38 28.5V33C32 35 26 34 21.5 31z"/></g>
  <g transform="translate(1158 222)"><path class="ball" d="M-19 0C-19-6-13-8-12-13C-10-20-8-24-6-29H6C8-24 10-20 12-13C13-8 19-6 19 0z"/><circle class="ball" cy="-37" r="11"/>
    <path class="scarf" d="M-9-30C-4-26 4-26 9-30L8-25C4-22-4-22-8-25zM3-25l5 12-5 1-4-11z"/><circle cx="-6" cy="-40" r="1.3"/><circle cx="2" cy="-40" r="1.3"/><path fill="#ef8a35" d="M-3-37l-11 3 11 1z"/><circle cx="-1" cy="-18" r="1.2"/><circle cx="-1" cy="-11" r="1.2"/>
    <path class="hat" d="M-10-44C-8-54 0-59 8-56C13-54 14-49 13-45C10-48 8-47 9-43z"/><path class="ball" d="M-12-43C-6-48 6-48 12-43C6-40-6-40-12-43z"/><circle class="ball" cx="13" cy="-44" r="3"/></g>
</svg>`;

// The header of the Today page. A bauble for every task: finished ones shine, and the star comes on last.
export function village(tasks, text, action) {
  const [headline, note] = greeting(), title = h('h1', headline), all = tasks.length > 0 && tasks.every(t => t.done >= t.target);
  const art = h('div.sky'), done = tasks.filter(t => t.done >= t.target).length;
  art.innerHTML = STAGE;
  const tree = svg(`<g class="tree ${all ? 'full' : ''}" transform="translate(1056 4)"><path class="trunk" d="M-9 212h18v14h-18z"/>${TIERS.map(tier).join('')}
    ${strand(88, 19, 7)}${strand(126, 32, 9)}${strand(166, 47, 11)}${strand(203, 62, 11)}
    ${tasks.slice(0, BAUBLES.length).map((t, i) => { const [x, y] = BAUBLES[i], lit = t.done >= t.target; return `<g class="bauble b${i % 3} ${lit ? 'lit' : ''}" style="animation-delay:${.35 + i * .09}s"><circle class="glow" cx="${x}" cy="${y + 7}" r="22" fill="url(#glow${i % 3})"/><path class="hook" d="M${x} ${y - 3}v4"/><circle class="ball" cx="${x}" cy="${y + 7}" r="6.8"/><circle class="shine" cx="${x - 2.2}" cy="${y + 4.6}" r="1.7"/></g>`; }).join('')}
    <g class="star" transform="translate(0 42)"><circle class="glow" r="54" fill="url(#glow3)"/><path d="M0-17L3.4-6.8 12-12 6.8-3.4 17 0 6.8 3.4 12 12 3.4 6.8 0 17-3.4 6.8-12 12-6.8 3.4-17 0-6.8-3.4-12-12-3.4-6.8z"/></g></g>`);
  art.firstChild.append(tree);
  const bells = h('button.bells', { 'aria-label': 'Ring the bells', title: 'Ring the bells', onclick: () => { sound.carol(); tree.classList.remove('ring'); tree.getBoundingClientRect(); tree.classList.add('ring'); } });
  const el = h('header.today.village-head', art, h('div.snowfall', { 'aria-hidden': 'true' }, h('i'), h('i')), bells,
    h('div', title, h('p', [note, text, all ? 'The whole tree is lit.' : done ? `${done} of ${tasks.length} baubles are lit.` : tasks.length ? 'Every task you finish lights a bauble on the tree.' : ''].filter(Boolean).join(' ')), action));
  // The last hours of the year tick down on the page, and midnight gets its fireworks.
  const clock = setInterval(() => {
    const [now] = greeting();
    if (now === title.textContent) return;
    if (title.textContent.startsWith('New Year in') && now.startsWith('Happy')) for (let i = 0; i < 4; i++) setTimeout(() => el.isConnected && celebrate(el), i * 1100);
    title.textContent = now;
  }, 1000);
  return [el, () => clearInterval(clock)];
}
