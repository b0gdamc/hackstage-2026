// Machetă Beach, Please! × CrowdCut. Doar tab-ul CrowdCut e funcțional; restul e decor.
// Datele vin din regizor/data (servit la /regizor): raport.json, credits.json, plan.json, data/styles/*.json.

const $ = (s, r = document) => r.querySelector(s);
const el = (tag, cls, text) => {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  return e;
};

// ---------------------------------------------------------------- toast, decor inert
const toast = $('#toast');
let toastT;
function say(msg) {
  toast.textContent = msg;
  toast.classList.add('on');
  clearTimeout(toastT);
  toastT = setTimeout(() => toast.classList.remove('on'), 2600);
}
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

// countdown decorativ (ca pe site), către o dată fixă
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

// line-up (decor, dar tab-urile pe ani merg) și banda cu artiști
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

// videourile mici pornesc doar cât sunt pe ecran
const io = new IntersectionObserver(es => es.forEach(e => {
  if (e.isIntersecting) e.target.play().catch(() => {});
  else e.target.pause();
}), { threshold: 0.35 });
io.observe($('.cc-band-vid'));

// ---------------------------------------------------------------- CrowdCut: date
const MOMENTS = [
  { id: 'apt', artist: 'Bruno Mars × ROSÉ', song: 'APT.', place: 'SoFi Stadium, Los Angeles', date: '13.07.2025',
    style: 'bruno-mars', director: true },
  { id: 'ye_intro', artist: 'Ye', song: 'Homecoming', place: 'Soldier Field, Chicago', date: 'intrarea în scenă',
    style: 'ye', director: true },
  { id: 'ye_clique', artist: 'Ye', song: 'Clique', place: 'Soldier Field, Chicago', date: 'același show',
    style: 'ye', director: false },
];
const base = id => `/regizor/events/${id}`;
const getJSON = url => fetch(url).then(r => (r.ok ? r.json() : null)).catch(() => null);
const cache = {};
async function load(m) {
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
const colorOf = (() => {
  const map = {};
  return clip => (map[clip] ??= PAL[Object.keys(map).length % PAL.length]);
})();
const handle = (d, clip) => (d.credits[clip] ? '@' + d.credits[clip] : `telefonul ${clip}`);

// ---------------------------------------------------------------- CrowdCut: listă de momente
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

// ---------------------------------------------------------------- CrowdCut: detaliul unui moment
let cur = null; // {m, d, t_lo, dur}
const video = $('#dVideo');

async function showDetail(id) {
  const m = MOMENTS.find(x => x.id === id);
  if (!m) return;
  const d = await load(m);
  if (!d.rep) { say('Nu găsesc datele momentului.'); return; }
  document.querySelectorAll('.moment').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.id === id)));
  const [t_lo, t_hi] = d.rep.interval;
  cur = { m, d, t_lo, dur: t_hi - t_lo };
  $('#detail').hidden = false;
  $('#dKicker').textContent = `${m.artist} · ${m.place}`;
  $('#dTitle').textContent = m.song;

  const tabs = $('#dTabs');
  tabs.textContent = '';
  const srcs = [['montaj', 'Montaj multi-unghi', `${base(id)}/out/montaj.mp4`]];
  if (m.director) {
    srcs.push(['postare', 'Postare @beachplease', `${base(id)}/out/director/postare.mp4`]);
    srcs.push(['artist', 'Pentru artist', `${base(id)}/out/director/artist.mp4`]);
  }
  const pick = (key, src) => {
    const t = video.currentTime || 0;
    video.src = src;
    video.currentTime = t;
    video.play().catch(() => {});
    tabs.querySelectorAll('button').forEach(b => b.setAttribute('aria-selected', String(b.dataset.k === key)));
  };
  srcs.forEach(([k, label, src]) => {
    const b = el('button', null, label);
    b.type = 'button'; b.dataset.k = k; b.setAttribute('role', 'tab');
    b.addEventListener('click', () => pick(k, src));
    tabs.append(b);
  });
  video.src = srcs[srcs.length > 1 ? 1 : 0][2];
  tabs.querySelectorAll('button')[srcs.length > 1 ? 1 : 0].setAttribute('aria-selected', 'true');
  tabs.querySelectorAll('button').forEach(b => b.hasAttribute('aria-selected') || b.setAttribute('aria-selected', 'false'));

  // linia de timp cu unghiurile alese
  const tl = $('#dTimeline');
  tl.textContent = '';
  d.rep.cadre.forEach(c => {
    const s = el('div', 's', handle(d, c.clip).replace('telefonul ', ''));
    s.style.flex = String(c.t1 - c.t0);
    s.style.background = colorOf(c.clip);
    s.title = `${handle(d, c.clip)} · ${(c.t1 - c.t0).toFixed(1)} s`;
    tl.append(s);
  });
  const ph = el('div', 'ph');
  tl.append(ph);
  tl.onclick = e => {
    const r = tl.getBoundingClientRect();
    video.currentTime = ((e.clientX - r.left) / r.width) * cur.dur;
  };
  $('#dLegend').textContent = `${d.rep.cadre.length} tăieturi din ${new Set(d.rep.cadre.map(c => c.clip)).size} telefoane · `
    + `${Math.round(d.rep.tempo_bpm)} BPM · apasă pe bară ca să sari la un unghi`;

  renderStyle(d.style);
  renderPlan(m, d.plan);
  renderCredits(d);
  updateWhy(0);
  $('#detail').scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function updateWhy(t) {
  if (!cur) return;
  const { d, t_lo, dur } = cur;
  const T = t_lo + t;
  $('#dTimeline .ph').style.left = `${Math.min(100, (t / dur) * 100)}%`;
  const c = d.rep.cadre.find(x => T >= x.t0 && T < x.t1) || d.rep.cadre[d.rep.cadre.length - 1];
  const w = d.rep.ferestre.find(x => T >= x.t0 && T < x.t1) || d.rep.ferestre[d.rep.ferestre.length - 1];
  if (updateWhy.last === `${c.clip}|${w.i}`) return;
  updateWhy.last = `${c.clip}|${w.i}`;
  $('#whyClip').textContent = handle(d, c.clip);
  $('#whyClip').style.color = colorOf(c.clip);
  const note = (w.note || {})[w.ales || c.clip] || (w.note || {})[c.clip];
  $('#whyText').textContent = (note && note.motiv) || c.de_ce.split(';')[0];
  const bars = $('#whyBars');
  bars.textContent = '';
  if (note) {
    [['Artist', note.artist, true], ['Public', note.public, true], ['Cadru', note.cadru, true],
     ['Claritate', note.claritate, false], ['Stabilitate', note.stabilitate, false]].forEach(([k, v, ai]) => {
      if (v == null) return;
      const row = el('div', ai ? 'bar ai' : 'bar');
      const i = el('i');
      const fill = el('b');
      fill.style.width = `${Math.max(0, Math.min(10, v)) * 10}%`;
      i.append(fill);
      row.append(el('span', null, k), i, el('span', null, (+v).toFixed(v % 1 ? 1 : 0)));
      bars.append(row);
    });
  }
  const others = Object.entries(w.note || {}).filter(([k]) => k !== c.clip)
    .sort((a, b) => b[1].total - a[1].total).slice(0, 2);
  let alt = '';
  if (note && others.length) {
    const [bk, bv] = others[0];
    alt = bv.total > note.total + 0.05
      ? `Notă ${note.total.toFixed(1)}. Aici ${handle(d, bk)} avea ${bv.total.toFixed(1)}, dar AI-ul a rămas pe unghiul ăsta `
        + `ca să nu taie la fiecare beat: un cadru ține minimum câteva bătăi.`
      : `Notă ${note.total.toFixed(1)}, cea mai bună din momentul ăsta. Urmau `
        + others.map(([k, v]) => `${handle(d, k)} (${v.total.toFixed(1)})`).join(' și ') + '.';
    alt += ' Roz = notat de AI, verde = măsurat din imagine.';
  }
  $('#whyAlt').textContent = alt;
}
video.addEventListener('timeupdate', () => updateWhy(video.currentTime));

function renderStyle(st) {
  const card = $('#styleCard');
  card.hidden = !st;
  if (!st) return;
  $('#styleTitle').textContent = st.estetic;
  const sw = $('#styleSw');
  sw.textContent = '';
  (st.paleta || []).forEach(c => { const i = el('i'); i.style.background = c; i.title = c; sw.append(i); });
  const kv = $('#styleKv');
  kv.textContent = '';
  const ty = st.tipografie || {};
  [['Fonturi', [ty.font_titlu, ty.font_text].filter(Boolean).join(' + ')],
   ['Tranziții', (st.tranzitii || []).join(', ').replace('taietura', 'tăietură seacă').replace('fade_negru', 'fade la negru')],
   ['Ritm', st.ritm]].forEach(([k, v]) => { if (v) kv.append(el('dt', null, k), el('dd', null, v)); });
}

function renderPlan(m, plan) {
  $('#postGrid').hidden = !plan;
  if (!plan) return;
  $('#postDesc').textContent = plan.descriere_postare;
  $('#postTags').textContent = (plan.hashtaguri || []).join(' ');
  $('#artistMsg').textContent = plan.mesaj_artist;
  $('#explain').textContent = plan.explicatie;
}

function renderCredits(d) {
  const box = $('#creditList');
  box.textContent = '';
  const secs = {};
  d.rep.cadre.forEach(c => { secs[c.clip] = (secs[c.clip] || 0) + (c.t1 - c.t0); });
  Object.entries(secs).sort((a, b) => b[1] - a[1]).forEach(([clip, s]) => {
    const sp = el('span', null, handle(d, clip));
    sp.style.boxShadow = `inset 3px 0 0 ${colorOf(clip)}`;
    sp.append(el('small', null, `${s.toFixed(1)} s pe ecran`));
    box.append(sp);
  });
}

// ---------------------------------------------------------------- simulările de postare / trimitere
const modal = $('#modal');
function openModal(kind) {
  if (!cur || !cur.d.plan) return;
  const post = kind === 'post';
  $('#mTitle').textContent = post ? 'Postează pe @beachplease' : `Trimite echipei ${cur.m.artist}`;
  $('#mText').textContent = post
    ? `${cur.d.plan.descriere_postare}\n\n${(cur.d.plan.hashtaguri || []).join(' ')}`
    : cur.d.plan.mesaj_artist;
  $('#mText').style.whiteSpace = 'pre-line';
  $('#mVideo').src = `${base(cur.m.id)}/out/director/${post ? 'postare' : 'artist'}.mp4`;
  $('#mOk').textContent = post ? 'POSTEAZĂ' : 'TRIMITE';
  $('#mOk').onclick = () => {
    modal.hidden = true;
    $('#mVideo').pause();
    say(post ? 'Simulare: postarea ar pleca acum pe @beachplease. Fanii din credite primesc notificare.'
             : 'Simulare: pachetul (clip curat + mesaj) ar pleca acum la echipa artistului.');
  };
  modal.hidden = false;
}
$('#explain').addEventListener('click', e => e.currentTarget.classList.toggle('open'));
$('#btnPost').addEventListener('click', () => openModal('post'));
$('#btnSend').addEventListener('click', () => openModal('send'));
$('#mCancel').addEventListener('click', () => { modal.hidden = true; $('#mVideo').pause(); });
modal.addEventListener('click', e => { if (e.target === modal) { modal.hidden = true; $('#mVideo').pause(); } });

// ---------------------------------------------------------------- rutare
function route() {
  const h = location.hash.replace(/^#/, '');
  const cc = h.startsWith('crowdcut');
  $('#view-acasa').hidden = cc;
  $('#view-crowdcut').hidden = !cc;
  document.querySelectorAll('[data-nav="crowdcut"]').forEach(a => {
    if (a.classList.contains('cc-link')) a.toggleAttribute('aria-current', cc);
    if (cc) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
  });
  mm.hidden = true;
  burger.setAttribute('aria-expanded', 'false');
  const hv = $('.hero-vid');
  if (cc) {
    hv.pause();
    renderMoments().then(() => {
      const id = h.split('/')[1];
      if (id) showDetail(id);
      else { $('#detail').hidden = true; video.pause(); window.scrollTo(0, 0); }
    });
  } else {
    video.pause();
    hv.play().catch(() => {});
    if (h === 'acasa' || !h) window.scrollTo(0, 0);
  }
}
window.addEventListener('hashchange', route);
route();
