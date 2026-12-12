// Detaliul unui moment (player, linia de timp, „de ce”, stil, postare) și ferestrele Postează / Trimite artistului.
import { $, el, say, MOMENTS, base, load, colorOf, handle } from './core.js';

let cur = null; // {m, d, t_lo, dur}
const video = () => $('#dVideo');

export function pauseDetail() { video().pause(); }

export async function showDetail(id, slot, { scroll = true } = {}) {
  const m = MOMENTS.find(x => x.id === id);
  if (!m) return;
  const d = await load(m);
  if (!d.rep) { say('Nu găsesc datele momentului.'); return; }
  const sec = $('#detail');
  if (slot && sec.parentElement !== slot) slot.append(sec);
  sec.hidden = false;
  const v = video();
  const [t_lo, t_hi] = d.rep.interval;
  cur = { m, d, t_lo, dur: t_hi - t_lo };
  updateWhy.last = null;
  $('#dKicker').textContent = `${m.artist} · ${m.place}`;
  $('#dTitle').textContent = m.song;

  const tabs = $('#dTabs');
  tabs.textContent = '';
  const srcs = [['montaj', 'Montaj multi-unghi', `${base(id)}/out/montaj.mp4`]];
  if (m.director) {
    srcs.push(['postare', 'Postare @beachplease', `${base(id)}/out/director/postare.mp4`]);
    srcs.push(['artist', 'Pentru artist', `${base(id)}/out/director/artist.mp4`]);
  }
  const first = srcs.length > 1 ? 1 : 0;
  srcs.forEach(([k, label, src], i) => {
    const b = el('button', null, label);
    b.type = 'button';
    b.setAttribute('role', 'tab');
    b.setAttribute('aria-selected', String(i === first));
    b.addEventListener('click', () => {
      const t = v.currentTime || 0;
      v.src = src;
      v.currentTime = t;
      v.play().catch(() => {});
      tabs.querySelectorAll('button').forEach(x => x.setAttribute('aria-selected', String(x === b)));
    });
    tabs.append(b);
  });
  v.src = srcs[first][2];

  const tl = $('#dTimeline');
  tl.textContent = '';
  d.rep.cadre.forEach(c => {
    const s = el('div', 's', handle(d, c.clip).replace('telefonul ', ''));
    s.style.flex = String(c.t1 - c.t0);
    s.style.background = colorOf(c.clip);
    s.title = `${handle(d, c.clip)} · ${(c.t1 - c.t0).toFixed(1)} s`;
    tl.append(s);
  });
  tl.append(el('div', 'ph'));
  tl.onclick = e => {
    const r = tl.getBoundingClientRect();
    v.currentTime = ((e.clientX - r.left) / r.width) * cur.dur;
  };
  $('#dLegend').textContent = `${d.rep.cadre.length} tăieturi din ${new Set(d.rep.cadre.map(c => c.clip)).size} telefoane · `
    + `${Math.round(d.rep.tempo_bpm)} BPM · apasă pe bară ca să sari la un unghi`;

  renderStyle(d.style);
  renderPlan(d.plan);
  renderCredits(d);
  updateWhy(0);
  if (scroll) sec.scrollIntoView({ behavior: 'smooth', block: 'start' });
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
  const note = (w.note || {})[c.clip];
  $('#whyText').textContent = (note && note.motiv) || c.de_ce.split(';')[0];
  const bars = $('#whyBars');
  bars.textContent = '';
  if (note) {
    [['Artist', note.artist, true], ['Public', note.public, true], ['Cadru', note.cadru, true],
     ['Claritate', note.claritate, false], ['Stabilitate', note.stabilitate, false]].forEach(([k, val, ai]) => {
      if (val == null) return;
      const row = el('div', ai ? 'bar ai' : 'bar');
      const i = el('i');
      const fill = el('b');
      fill.style.width = `${Math.max(0, Math.min(10, val)) * 10}%`;
      i.append(fill);
      row.append(el('span', null, k), i, el('span', null, (+val).toFixed(val % 1 ? 1 : 0)));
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
        + 'ca să nu taie la fiecare beat: un cadru ține minimum câteva bătăi.'
      : `Notă ${note.total.toFixed(1)}, cea mai bună din momentul ăsta. Urmau `
        + others.map(([k, val]) => `${handle(d, k)} (${val.total.toFixed(1)})`).join(' și ') + '.';
    alt += ' Roz = notat de AI, verde = măsurat din imagine.';
  }
  $('#whyAlt').textContent = alt;
}

function renderStyle(st) {
  $('#styleCard').hidden = !st;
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

function renderPlan(plan) {
  $('#postGrid').hidden = !plan;
  if (!plan) return;
  $('#postDesc').textContent = plan.descriere_postare;
  $('#postTags').textContent = (plan.hashtaguri || []).join(' ');
  $('#artistMsg').textContent = plan.mesaj_artist;
  $('#explain').textContent = plan.explicatie;
  $('#explain').classList.remove('open');
}

function renderCredits(d) {
  const box = $('#creditList');
  box.textContent = '';
  Object.entries(secondsOnScreen(d)).sort((a, b) => b[1] - a[1]).forEach(([clip, s]) => {
    const sp = el('span', null, handle(d, clip));
    sp.style.boxShadow = `inset 3px 0 0 ${colorOf(clip)}`;
    sp.append(el('small', null, `${s.toFixed(1)} s pe ecran`));
    box.append(sp);
  });
}
const secondsOnScreen = d => {
  const secs = {};
  d.rep.cadre.forEach(c => { secs[c.clip] = (secs[c.clip] || 0) + (c.t1 - c.t0); });
  return secs;
};

// ---------------------------------------------------------------- ferestrele (simulări)
const modal = () => $('#modal');
function closeModal() {
  modal().hidden = true;
  $('#mVideo').pause();
}
function openModal({ title, videoSrc, body, okLabel, onOk }) {
  $('#mTitle').textContent = title;
  $('#mVideo').src = videoSrc;
  const box = $('#mBody');
  box.textContent = '';
  box.append(...body);
  $('#mOk').textContent = okLabel;
  $('#mOk').onclick = () => { if (onOk() !== false) closeModal(); };
  modal().hidden = false;
}

function openPost() {
  if (!cur || !cur.d.plan) return;
  const { d, m } = cur;
  const fans = Object.keys(secondsOnScreen(d)).map(c => handle(d, c)).filter(h => h.startsWith('@'));
  const head = el('div', 'ig-head');
  head.append(el('span', 'ig-av', 'BP'), el('b', null, 'beachplease'), el('span', 'muted small', ' · Reel'));
  const cap = el('p', 'pre', `${d.plan.descriere_postare}\n\n${(d.plan.hashtaguri || []).join(' ')}`);
  const tag = el('p', 'muted small', `Tag automat pentru ${fans.length} fani: ${fans.slice(0, 4).join(', ')}${fans.length > 4 ? '…' : ''}`);
  openModal({
    title: 'Postează pe @beachplease', videoSrc: `${base(m.id)}/out/director/postare.mp4`,
    body: [head, cap, tag, el('p', 'muted small', 'Simulare pentru demo: nimic nu pleacă din pagină.')],
    okLabel: 'POSTEAZĂ',
    onOk: () => say(`Simulare: reel-ul ${m.song} ar apărea acum pe @beachplease, cu tag pentru ${fans.length} fani.`),
  });
}

function openSend() {
  if (!cur || !cur.d.plan) return;
  const { d, m } = cur;
  const lbl = el('label', 'field');
  lbl.append(el('span', null, `Emailul echipei ${m.artist}`));
  const inp = el('input');
  inp.type = 'email'; inp.placeholder = 'management@artist.com'; inp.autocomplete = 'off'; inp.id = 'mEmail';
  lbl.append(inp);
  const lbl2 = el('label', 'field');
  lbl2.append(el('span', null, 'Mesaj'));
  const ta = el('textarea');
  ta.rows = 5;
  ta.value = d.plan.mesaj_artist;
  lbl2.append(ta);
  const att = el('div', 'attach');
  [`${m.song} – varianta curată.mp4`, `${m.song} – postare.mp4`, `credite fani (${Object.keys(secondsOnScreen(d)).length})`]
    .forEach(a => att.append(el('span', null, a)));
  const err = el('p', 'err small');
  openModal({
    title: `Trimite artistului · ${m.artist}`, videoSrc: `${base(m.id)}/out/director/artist.mp4`,
    body: [lbl, lbl2, att, err, el('p', 'muted small', 'Simulare pentru demo: nu se trimite niciun email.')],
    okLabel: 'TRIMITE',
    onOk: () => {
      const ok = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(inp.value.trim());
      if (!ok) { err.textContent = 'Scrie un email valid.'; inp.focus(); return false; }
      say(`Simulare: pachetul ${m.song} ar pleca acum la ${inp.value.trim()}.`);
      return true;
    },
  });
  setTimeout(() => inp.focus(), 50);
}

export function initDetail() {
  video().addEventListener('timeupdate', () => updateWhy(video().currentTime));
  $('#explain').addEventListener('click', e => e.currentTarget.classList.toggle('open'));
  $('#btnPost').addEventListener('click', openPost);
  $('#btnSend').addEventListener('click', openSend);
  $('#mCancel').addEventListener('click', closeModal);
  modal().addEventListener('click', e => { if (e.target === modal()) closeModal(); });
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && !modal().hidden) closeModal(); });
}
