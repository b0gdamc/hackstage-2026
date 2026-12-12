// Utilitare comune pentru macheta Beach, Please! × CrowdCut.

export const $ = (s, r = document) => r.querySelector(s);
export const el = (tag, cls, text) => {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  return e;
};

const toast = () => $('#toast');
let toastT;
export function say(msg) {
  const t = toast();
  t.textContent = msg;
  t.classList.add('on');
  clearTimeout(toastT);
  toastT = setTimeout(() => t.classList.remove('on'), 3200);
}

export const nf = n => n.toLocaleString('ro-RO');

// Momentele reale, din regizor/data (servit de backend la /regizor)
export const MOMENTS = [
  { id: 'apt', artist: 'Bruno Mars × ROSÉ', song: 'APT.', place: 'SoFi Stadium, Los Angeles', date: '13.07.2025',
    style: 'bruno-mars', director: true },
  { id: 'ye_intro', artist: 'Ye', song: 'Homecoming', place: 'Soldier Field, Chicago', date: 'intrarea în scenă',
    style: 'ye', director: true },
  { id: 'ye_clique', artist: 'Ye', song: 'Clique', place: 'Soldier Field, Chicago', date: 'același show',
    style: 'ye', director: false },
];
export const base = id => `/regizor/events/${id}`;
const getJSON = url => fetch(url).then(r => (r.ok ? r.json() : null)).catch(() => null);
const cache = {};
export async function load(m) {
  if (cache[m.id]) return cache[m.id];
  const [rep, credits, plan, style] = await Promise.all([
    getJSON(`${base(m.id)}/out/raport.json`),
    getJSON(`${base(m.id)}/credits.json`),
    m.director ? getJSON(`${base(m.id)}/out/director/plan.json`) : null,
    getJSON(`/regizor/styles/${m.style}.json`),
  ]);
  return (cache[m.id] = { rep, credits: credits || {}, plan, style: style && style.style });
}

const PAL = ['#1fe83f', '#ff3d8b', '#ffd23f', '#3fd2ff', '#b18cff', '#ff8f3f', '#7dffb0', '#ff6b6b', '#f5f5f5'];
const colors = {};
export const colorOf = clip => (colors[clip] ??= PAL[Object.keys(colors).length % PAL.length]);
export const handle = (d, clip) => (d.credits[clip] ? '@' + d.credits[clip] : `telefonul ${clip}`);

// ---------------------------------------------------------------- festivalul (date demo pentru consolă)
// Ziua 3 are artiștii pentru care avem montaje reale (Ye, Bruno Mars × ROSÉ).
export const DAYS = [
  { n: 1, label: 'Miercuri', date: '7 iulie', total: 18420, artists: [
    ['Ken Carson', '00:15', 'Main Stage', 6120], ['Destroy Lonely', '22:30', 'Main Stage', 3840],
    ['Lancey Foux', '21:00', 'Main Stage', 1910], ['OsamaSon', '19:40', 'Nibiru Stage', 1460],
    ['Nettspend', '18:30', 'Nibiru Stage', 1180]] },
  { n: 2, label: 'Joi', date: '8 iulie', total: 24910, artists: [
    ['Lil Uzi Vert', '00:30', 'Main Stage', 8420], ['Swae Lee', '22:45', 'Main Stage', 4960],
    ['Ice Spice', '21:15', 'Main Stage', 4210], ['Cash Cobain', '19:50', 'Nibiru Stage', 1730],
    ['Lil Tecca', '18:40', 'Nibiru Stage', 1590]] },
  { n: 3, label: 'Vineri', date: '9 iulie', total: 41380, artists: [
    ['Ye', '00:30', 'Main Stage', 12640, ['ye_intro', 'ye_clique']],
    ['Bruno Mars × ROSÉ', '22:15', 'Main Stage', 10870, ['apt']],
    ['Don Toliver', '20:45', 'Main Stage', 5320], ['Central Cee', '19:30', 'Main Stage', 4110],
    ['Rich Amiri', '18:15', 'Nibiru Stage', 1260]] },
  { n: 4, label: 'Sâmbătă', date: '10 iulie', total: 33050, artists: [
    ['Yeat', '00:20', 'Main Stage', 9310], ['21 Savage', '22:40', 'Main Stage', 7480],
    ['Tyla', '21:05', 'Main Stage', 5140], ['Trippie Redd', '19:45', 'Main Stage', 3420],
    ['Nemzzz', '18:30', 'Nibiru Stage', 1380]] },
  { n: 5, label: 'Duminică', date: '11 iulie', total: 27600, artists: [
    ['Future', '00:10', 'Main Stage', 8970], ['Playboi Carti', '22:30', 'Main Stage', 8150],
    ['Quavo', '21:00', 'Main Stage', 3960], ['Sheck Wes', '19:45', 'Nibiru Stage', 2310],
    ['Homixide Gang', '18:30', 'Nibiru Stage', 1270]] },
].map(d => ({ ...d, artists: d.artists.map(([name, time, stage, clips, moments]) =>
  ({ name, time, stage, clips, phones: Math.round(clips * 0.43), moments: moments || null,
     slug: name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') })) }));
