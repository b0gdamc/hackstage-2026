// Machetă Beach, Please! × CrowdCut. Doar CrowdCut e funcțional; restul site-ului e decor.
// Rute: #acasa · #crowdcut · #crowdcut/<moment> · #crowdcut/urca · #crowdcut/organizator[/ziua-N | /artist/<slug>]
import { $, el, say, MOMENTS, base, load } from './core.js';
import { initDetail, showDetail, pauseDetail } from './detail.js';
import { mountUpload } from './upload.js';
import { mountOrg } from './org.js';
import { mountWall } from './wall.js';

// ---------------------------------------------------------------- decor inert, meniu, countdown
document.addEventListener('click', e => {
  const a = e.target.closest('[data-inert]');
  if (!a) return;
  e.preventDefault();
  say('Machetă de concept: aici funcționează doar CrowdCut.');
});
const burger = $('.burger');
const mm = $('.mobile-menu');
burger.addEventListener('click', () => {
  const open = mm.hidden;
  mm.hidden = !open;
  burger.setAttribute('aria-expanded', String(open));
});

const target = new Date('2026-12-14T00:00:00');
function tick() {
  let s = Math.max(0, Math.floor((target - Date.now()) / 1000));
  const d = Math.floor(s / 86400); s -= d * 86400;
  const h = Math.floor(s / 3600); s -= h * 3600;
  const m = Math.floor(s / 60); s -= m * 60;
  const p = n => String(n).padStart(2, '0');
  $('#cd').textContent = `${p(d)}D ${p(h)}H ${p(m)}M ${p(s)}S`;
}
tick();
setInterval(tick, 1000);

const LINEUP = {
  2027: 'Lil Uzi Vert, Yeat, Swae Lee, Trippie Redd, Ken Carson',
  2026: 'Playboi Carti, Future, Don Toliver, Tyla, Yeat, Quavo, Ski Mask the Slump God, Nemzzz, Sheck Wes',
  2025: 'A$AP Rocky, 21 Savage, Young Thug, Lil Baby, Ken Carson, Yeat, NLE Choppa, Denzel Curry, Swae Lee',
  2024: 'Travis Scott, Wiz Khalifa, Don Toliver, Yeat, Anitta, Ice Spice, NLE Choppa, Trippie Redd, Chief Keef',
  2023: '6ix9ine, DaBaby, Central Cee, NLE Choppa, Sfera Ebbasta',
  2022: 'B.U.G. Mafia, Deliric, Puya, Ian, Killa Fonic, Rava, Oscar, Satra B.E.N.Z., MGL',
};
function showLineup(y) {
  const box = $('#lineup');
  box.textContent = '';
  LINEUP[y].split(', ').forEach((n, i, a) => {
    box.append(document.createTextNode(n));
    if (i < a.length - 1) box.append(el('span', null, ' · '));
  });
}
document.querySelectorAll('.years button').forEach(b => b.addEventListener('click', () => {
  document.querySelectorAll('.years button').forEach(x => x.setAttribute('aria-selected', String(x === b)));
  showLineup(b.textContent);
}));
showLineup('2027');
const stars = ['TRAVIS SCOTT', 'PLAYBOI CARTI', 'FUTURE', 'A$AP ROCKY', '21 SAVAGE', 'LIL BABY', 'YOUNG THUG',
  'DON TOLIVER', 'TYLA', 'YEAT', 'QUAVO', 'WIZ KHALIFA', 'ANITTA', 'CENTRAL CEE', 'DABABY'];
[...stars, ...stars].forEach(n => $('#mq').append(el('span', null, n)));

const io = new IntersectionObserver(es => es.forEach(e => {
  if (e.isIntersecting) e.target.play().catch(() => {});
  else e.target.pause();
}), { threshold: 0.35 });
io.observe($('.cc-band-vid'));

// ---------------------------------------------------------------- CrowdCut: lista de momente
async function renderMoments() {
  const box = $('#moments');
  if (box.childElementCount) return;
  let phones = 0;
  for (const m of MOMENTS) {
    const d = await load(m);
    const n = d.rep ? Object.keys(d.rep.clipuri || {}).length : 0;
    phones += n;
    const b = el('button', 'moment');
    b.type = 'button';
    b.dataset.id = m.id;
    const v = el('video');
    v.src = `${base(m.id)}/out/montaj.mp4#t=2`;
    v.muted = true; v.loop = true; v.playsInline = true; v.preload = 'metadata';
    b.addEventListener('mouseenter', () => v.play().catch(() => {}));
    b.addEventListener('mouseleave', () => v.pause());
    const badges = el('div', 'm-badges');
    badges.append(el('span', 'badge', `${n} TELEFOANE`));
    if (m.director) badges.append(el('span', 'badge g', 'EDIT AI'));
    const info = el('div', 'm-info');
    info.append(el('p', 'kicker', m.artist), el('h3', null, m.song), el('p', 'm-meta', `${m.place} · ${m.date}`));
    b.append(v, badges, info);
    b.addEventListener('click', () => { location.hash = `crowdcut/${m.id}`; });
    box.append(b);
  }
  const stats = $('#ccStats');
  [[MOMENTS.length, 'momente montate'], [phones, 'telefoane din public'],
   [MOMENTS.filter(m => m.director).length, 'edituri ale regizorului AI']].forEach(([v, l]) => {
    const dv = el('div');
    dv.append(el('b', null, String(v)), el('span', null, l));
    stats.append(dv);
  });
}

// ---------------------------------------------------------------- rutare
const VIEWS = ['acasa', 'crowdcut', 'urca', 'org'];
function show(view) {
  VIEWS.forEach(v => { $(`#view-${v}`).hidden = v !== view; });
  const cc = view !== 'acasa';
  document.querySelectorAll('.cc-link').forEach(a => (cc ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current')));
  mm.hidden = true;
  burger.setAttribute('aria-expanded', 'false');
  const hv = $('.hero-vid');
  if (view === 'acasa') hv.play().catch(() => {}); else hv.pause();
}

function route() {
  const parts = location.hash.replace(/^#/, '').split('/');
  if (parts[0] !== 'crowdcut') {
    show('acasa');
    pauseDetail();
    window.scrollTo(0, 0);
    return;
  }
  const sub = parts[1];
  if (sub === 'urca') {
    show('urca');
    pauseDetail();
    mountUpload();
    window.scrollTo(0, 0);
  } else if (sub === 'organizator') {
    show('org');
    mountOrg(parts.slice(2));
  } else {
    show('crowdcut');
    renderMoments().then(() => {
      document.querySelectorAll('.moment').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.id === sub)));
      if (sub && MOMENTS.some(m => m.id === sub)) showDetail(sub, $('#ccSlot'));
      else { $('#detail').hidden = true; pauseDetail(); window.scrollTo(0, 0); }
    });
  }
}
initDetail();
window.addEventListener('hashchange', route);
route();

mountWall($('.cc-hero'));
