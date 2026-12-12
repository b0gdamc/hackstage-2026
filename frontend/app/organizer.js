// Organizer flow (desktop first): days -> artists -> set heatmap -> moment (angles, AI edit, style) -> post/send.
// Plus the real "Live" screen: QR, clips from phones, real montage via POST /process.
import * as api from './services.js';
import {h, clear, demoTag, realTag, soonTag, tag, mmss, clockAt, dayLabel, shortName, num, toast, modal, scoreRows, statusRo} from './ui.js';

const CLIP_COLORS = ['#7250ea', '#ff2e88', '#22bfae', '#f1944f', '#4d8cf5', '#b04fe0', '#e85d5d', '#3aa76d'];
const state = {tab: 'festival', stack: [{view: 'days'}]};
let root, timers = [];
const stopTimers = () => { timers.forEach(clearInterval); timers = []; };

export function mount(el) { root = el; render(); }
export function unmount() { stopTimers(); }

function go(view, params = {}) { state.stack.push({view, ...params}); render(); }
function back() { if (state.stack.length > 1) state.stack.pop(); render(); }
function jump(i) { state.stack = state.stack.slice(0, i + 1); render(); }

async function render() {
  stopTimers();
  const top = state.stack[state.stack.length - 1];
  const page = h('div', {class: 'org'});
  page.append(h('div', {class: 'org-nav'},
    h('div', {class: 'tabs', role: 'tablist'},
      tabBtn('festival', 'Festival'), tabBtn('live', 'Live · QR')),
    h('span', {class: 'spacer'}),
    state.tab === 'festival' ? crumbs() : null));
  const body = h('div');
  page.append(body);
  clear(root, page);
  window.scrollTo({top: 0});
  try {
    if (state.tab === 'live') return await renderLive(body);
    const views = {days: renderDays, artists: renderArtists, set: renderSet, moment: renderMoment};
    await views[top.view](body, top);
  } catch (e) {
    clear(body, h('div', {class: 'glass panel'}, h('p', {class: 'err', text: 'Nu am putut încărca ecranul: ' + e.message})));
  }
}

function tabBtn(id, label) {
  return h('button', {type: 'button', 'aria-pressed': String(state.tab === id), onclick: () => { state.tab = id; render(); }}, label);
}
function crumbs() {
  const names = {days: 'Zile', artists: 'Artiști', set: 'Harta reacției', moment: 'Moment'};
  const box = h('nav', {class: 'crumbs', 'aria-label': 'Unde ești'});
  state.stack.forEach((s, i) => {
    if (i) box.append('›');
    const label = s.label || names[s.view];
    box.append(i < state.stack.length - 1 ? h('button', {type: 'button', onclick: () => jump(i)}, label) : h('span', {text: label}));
  });
  if (state.stack.length > 1) box.prepend(h('button', {class: 'back', type: 'button', onclick: back}, '← Înapoi'));
  return box;
}

// ---------------------------------------------------------------- O1 days
async function renderDays(body) {
  const fest = await api.getFestival();
  body.append(h('div', {class: 'page-head'},
    h('div', {}, h('h1', {text: fest.festival.name}), h('div', {class: 'sub', text: `${fest.festival.place} · ${fest.festival.dates}. Alege ziua.`})),
    h('span', {class: 'spacer'}), demoTag('Lineup demo · doar Don Toliver are date')));
  const grid = h('div', {class: 'days'});
  for (const d of fest.days) {
    const clips = d.artists.reduce((a, x) => a + (x.clips_count || 0), 0);
    const peak = d.artists.find(a => a.peak_moment);
    grid.append(h('button', {class: 'day' + (peak ? ' hot' : ''), type: 'button',
      onclick: () => go('artists', {day: d.day, label: d.label})},
      h('span', {class: 'muted small', text: dayLabel(d.date)}),
      h('b', {text: d.label}),
      h('span', {class: 'k', text: `${clips} clipuri primite`}),
      h('span', {class: 'k', text: peak ? `Vârf: ${peak.peak_moment} · ${peak.name}` : 'Vârf: fără date în demo'})));
  }
  body.append(grid);
}

// ---------------------------------------------------------------- O2 artists of a day
async function renderArtists(body, {day}) {
  const fest = await api.getFestival();
  const d = fest.days.find(x => x.day === day);
  const sets = {};
  for (const a of d.artists) if (a.set_id) sets[a.id] = await api.getSet(a.set_id);
  let sort = 'program';
  const head = h('div', {class: 'page-head'},
    h('div', {}, h('h1', {text: `${d.label} · ${dayLabel(d.date)}`}), h('div', {class: 'sub', text: 'Artiștii zilei, cu câte clipuri au venit de la public.'})),
    h('span', {class: 'spacer'}),
    h('div', {class: 'switch', role: 'group', 'aria-label': 'Sortare'},
      ...['program', 'reacție'].map(s => h('button', {type: 'button', 'aria-pressed': String(s === sort), onclick: e => {
        sort = s; head.querySelectorAll('.switch button').forEach(b => b.setAttribute('aria-pressed', String(b === e.currentTarget))); draw(); }}, 'După ' + s))));
  const grid = h('div', {class: 'artists'});
  body.append(head, grid);
  function draw() {
    const list = [...d.artists].sort(sort === 'program' ? (a, b) => a.start.localeCompare(b.start) : (a, b) => b.angles_peak - a.angles_peak);
    clear(grid, list.map(a => {
      const set = sets[a.id];
      const spark = set ? h('div', {class: 'spark', 'aria-hidden': 'true'}, set.reaction.map(r => h('i', {class: r.score >= 0.8 ? 'pk' : '', style: {height: Math.max(6, r.score * 100) + '%'}})))
        : h('div', {class: 'spark none', text: 'fără hartă în demo'});
      return h('button', {class: 'artist' + (set ? ' feat' : ''), type: 'button', onclick: () => {
        if (!set) return toast('În demo, harta reacției există doar pentru Don Toliver.');
        go('set', {setId: a.set_id, label: a.name});
      }},
        h('div', {class: 'ph', text: a.name.split(' ').map(w => w[0]).join('').slice(0, 2)}),
        h('div', {}, h('h3', {text: a.name}), h('div', {class: 'meta', text: `${a.stage} · ${clockAt(a.start)}`}),
          h('div', {class: 'meta', text: `${a.clips_count} clipuri · până la ${a.angles_peak} telefoane în același moment`}),
          a._mock ? demoTag() : null),
        spark);
    }));
  }
  draw();
}

// ---------------------------------------------------------------- O3 set heatmap
function songAt(set, minute) { return set.songs.find(s => minute >= s.start_min && minute < s.end_min); }

async function renderSet(body, {setId}) {
  const set = await api.getSet(setId);
  const total = set.reaction.length;
  const mins = (new Date(set.end) - new Date(set.start)) / 60000;
  body.append(h('div', {class: 'page-head'},
    h('div', {}, h('h1', {text: set.artist.name}),
      h('div', {class: 'sub', text: `${set.stage} · ${clockAt(set.start)}–${clockAt(set.end)} · ${set.clips_count} clipuri de la public`})),
    h('span', {class: 'spacer'}), demoTag('Reacția pe minut e ilustrativă · vârful Gemstone e real')));

  const tip = h('div', {class: 'heat-tip', 'aria-live': 'polite', text: 'Treci peste o bară sau atinge-o ca să vezi minutul.'});
  const bars = h('div', {class: 'heat-bars', role: 'group', 'aria-label': 'Harta reacției, un minut pe bară'});
  const momentFor = song => song && set.moments.find(m => m.minute >= song.start_min && m.minute < song.end_min);
  set.reaction.forEach(r => {
    const song = songAt(set, r.minute);
    const label = `${clockAt(set.start, r.minute)} · ${song ? song.title : '—'} · ${r.phones} telefoane · public: ${Math.round(r.crowd)}/10`;
    const b = h('button', {type: 'button', class: r.score >= 0.8 ? 'pk' : '', style: {height: Math.max(2, r.score * 100) + '%'}, 'aria-label': label});
    const show = () => {
      const m = momentFor(song);
      clear(tip, label, m && m.id === 'gemstone' ? h('button', {class: 'btn btn-ai btn-sm', type: 'button', style: {marginLeft: '10px'},
        onclick: () => openMoment(set, m)}, `Deschide ${m.title} →`) : null);
      bars.querySelectorAll('.sel').forEach(x => x.classList.remove('sel')); b.classList.add('sel');
    };
    b.addEventListener('mouseenter', show); b.addEventListener('focus', show); b.addEventListener('click', show);
    bars.append(b);
  });
  const songs = h('div', {class: 'songs'}, set.songs.map(s => {
    const peak = set.reaction.slice(s.start_min, s.end_min).some(r => r.score >= 0.8);
    return h('button', {type: 'button', class: peak ? 'pk' : '', style: {left: (s.start_min / total * 100) + '%', width: ((s.end_min - s.start_min) / total * 100) + '%'},
      title: s.title, onclick: () => { const m = momentFor(s); m && m.id === 'gemstone' ? openMoment(set, m) : toast(`În demo există detalii doar pentru Gemstone.`); }}, s.title);
  }));
  body.append(h('section', {class: 'glass heat'},
    h('div', {class: 'row'}, h('h2', {text: 'Harta reacției'}), h('span', {class: 'spacer'}),
      h('span', {class: 'legend', text: `${Math.round(mins)} min · bară = un minut · magenta = vârf`})),
    bars, songs, tip,
    h('p', {class: 'legend', text: 'Reacția = câți oameni filmau în același timp + cât de tare e publicul + ce vede AI-ul în cadre.'})));

  const topPhones = [...set.moments].sort((a, b) => b.phones_peak - a.phones_peak)[0];
  const loud = [...set.reaction].sort((a, b) => b.crowd - a.crowd)[0];
  const loudSong = songAt(set, loud.minute);
  body.append(h('div', {class: 'stats3'},
    stat('Cel mai filmat moment', `${topPhones.title} · ${topPhones.phones_peak} telefoane`),
    stat('Cel mai tare publicul', `${loudSong ? loudSong.title : '—'} · ${clockAt(set.start, loud.minute)}`),
    stat('Montaje gata', '1 · Gemstone')));

  body.append(h('h2', {text: 'Momente de top', style: {fontSize: '20px', margin: '18px 0 10px'}}),
    h('div', {class: 'moments'}, set.moments.map(m => h('div', {class: 'glass moment'},
      h('img', {src: m.thumb_url, alt: '', loading: 'lazy'}),
      h('div', {}, h('h3', {text: m.title}), h('div', {class: 'small muted', text: `${clockAt(set.start, m.minute)} · ${m.phones_peak} telefoane`}),
        m.id === 'gemstone' ? h('button', {class: 'btn btn-primary btn-sm', type: 'button', style: {marginTop: '8px'}, onclick: () => openMoment(set, m)}, 'Deschide')
          : h('span', {class: 'tiny muted', text: 'fără montaj în demo'}))))));
}
const stat = (l, v) => h('div', {class: 'glass stat'}, h('div', {class: 'l', text: l}), h('div', {class: 'v', text: v}));
function openMoment(set, m) { go('moment', {momentId: m.id, setId: set.id, label: m.title}); }

// ---------------------------------------------------------------- O4 moment
async function renderMoment(body, {momentId, setId}) {
  const [moment, set] = await Promise.all([api.getMoment(momentId), api.getSet(setId)]);
  const [edit, style] = await Promise.all([api.getEdit(moment.edit_id), api.getStyle(moment.style_profile_id)]);
  const m = set.moments.find(x => x.id === momentId);

  body.append(h('div', {class: 'page-head'},
    h('div', {}, h('h1', {text: moment.title}),
      h('div', {class: 'sub', text: `${set.artist.name} · ${clockAt(set.start, m.minute)} · ${mmss(moment.duration)} · ${moment.clips.length} unghiuri sincronizate · ${moment.rejected_count} respinse`})),
    h('span', {class: 'spacer'}),
    h('div', {class: 'row wrap'},
      h('button', {class: 'btn btn-ai', type: 'button', onclick: () => postModal(edit, moment)}, 'Postează pe @beachplease'),
      h('button', {class: 'btn btn-ghost', type: 'button', onclick: () => sendModal(edit, set)}, 'Trimite artistului'),
      h('a', {class: 'btn btn-ghost', href: edit.video_url, download: 'crowdcut-gemstone-demo.mp4'}, 'Descarcă'))));

  const grid = h('div', {class: 'mo-grid'});
  grid.append(anglesPanel(moment), editPanel(edit));
  body.append(grid, stylePanel(style));
}

function anglesPanel(moment) {
  const tiles = moment.clips.map(c => {
    const cov = h('i', {style: {left: (c.start / moment.duration * 100) + '%', width: (c.duration / moment.duration * 100) + '%'}});
    const local = h('span');
    const el = h('figure', {class: 'angle', style: {margin: 0}},
      h('img', {src: c.thumb_url, alt: `Cadru din clipul lui @${c.author}`, loading: 'lazy'}),
      h('div', {class: 'cov'}, cov),
      h('figcaption', {class: 'cap'}, h('span', {text: '@' + c.author}), local));
    return {c, el, local};
  });
  const busiest = moment.density.reduce((a, d) => d.phones > a.phones ? d : a, moment.density[0]);
  const slider = h('input', {type: 'range', min: 0, max: moment.duration, step: 0.1, value: (busiest.t0 + busiest.t1) / 2, 'aria-label': 'Timpul comun al clipurilor'});
  const density = h('div', {class: 'density', 'aria-hidden': 'true'}, moment.density.map(d => h('i', {style: {height: (d.phones / 14 * 100) + '%'}})));
  const meta = h('div', {class: 'scrub-meta'});
  const update = () => {
    const t = +slider.value; let n = 0;
    for (const {c, el, local} of tiles) {
      const on = t >= c.start && t <= c.start + c.duration;
      el.classList.toggle('on', on); el.classList.toggle('off', !on);
      local.textContent = on ? mmss(t - c.start) : '';
      n += on;
    }
    [...density.children].forEach((b, i) => b.classList.toggle('cur', t >= moment.density[i].t0 && t < moment.density[i].t1));
    clear(meta, h('span', {text: `${mmss(t)} din ${mmss(moment.duration)}`}), h('span', {text: `${n} telefoane filmau acum`}));
  };
  slider.addEventListener('input', update);
  update();
  return h('section', {class: 'glass panel'},
    h('div', {class: 'panel-head'}, h('h2', {text: 'Unghiurile sincronizate'}), realTag('Sincronizare reală'),
      h('span', {class: 'credit', text: 'Cadre filmate de fani la Beach, Please! 2026 · autori anonimizați'})),
    h('div', {class: 'angles'}, tiles.map(t => t.el)),
    h('p', {class: 'tiny muted', text: `${moment.rejected_count} clipuri respinse: ${moment.rejected_reason_example}.`}),
    h('div', {class: 'scrub'}, slider, density, meta),
    h('p', {class: 'tiny muted', text: 'Mută cursorul: vezi ce telefoane filmau în fiecare clipă. Bara verde din colț = partea din piesă prinsă de clip.'}));
}

function editPanel(edit) {
  const dur = Math.max(...edit.windows.map(w => w.t1), ...edit.shots.map(s => s.t1));
  const letters = [...new Set(edit.shots.map(s => s.clip))];
  const color = l => CLIP_COLORS[letters.indexOf(l) % CLIP_COLORS.length];
  const video = h('video', {src: edit.video_url, controls: true, muted: true, playsinline: true, loop: true, preload: 'metadata'});
  const cuts = h('div', {class: 'cuts', role: 'group', 'aria-label': 'Tăieturile montajului'});
  const head = h('div', {class: 'head'});
  const wins = h('div', {class: 'wins', role: 'group', 'aria-label': 'Ferestrele notate de AI'});
  const why = h('div', {class: 'why', 'aria-live': 'polite'});
  edit.shots.forEach((s, i) => cuts.append(h('button', {type: 'button', style: {left: (s.t0 / dur * 100) + '%', width: ((s.t1 - s.t0) / dur * 100) + '%', background: color(s.clip)},
    'aria-label': `Cadrul ${i + 1}: unghiul ${s.clip}, ${num(s.t0)}–${num(s.t1)} s`, onclick: () => { selectWindow(edit.windows.findIndex(w => w.t0 >= s.t0 - 1e-6), s); video.currentTime = s.t0; }}, s.clip)));
  cuts.append(head);
  edit.windows.forEach((w, i) => wins.append(h('button', {type: 'button', class: w.peak ? 'pk' : '', title: `${num(w.t0)}–${num(w.t1)} s · ${w.chosen}`,
    style: {left: (w.t0 / dur * 100) + '%', width: ((w.t1 - w.t0) / dur * 100) + '%', background: color(w.chosen)},
    'aria-label': `Fereastra ${num(w.t0)}–${num(w.t1)} s, ales ${w.chosen}`, onclick: () => { selectWindow(i); video.currentTime = w.t0 + 0.01; }})));
  let selected = -1;
  function selectWindow(i, shot) {
    if (i < 0) i = 0;
    selected = i;
    const w = edit.windows[i], s = w.scores[w.chosen] || {};
    const sh = shot || edit.shots.find(x => w.t0 >= x.t0 - 1e-6 && w.t0 < x.t1);
    cuts.querySelectorAll('button').forEach((b, k) => b.classList.toggle('sel', edit.shots[k] === sh));
    wins.querySelectorAll('button').forEach((b, k) => b.classList.toggle('sel', k === i));
    const alts = Object.entries(w.scores).filter(([k]) => k !== w.chosen).sort((a, b) => b[1].total - a[1].total)
      .map(([k, v]) => `${k} ${num(v.total)}`).join(' · ');
    clear(why,
      h('div', {class: 'when', text: `${num(w.t0)}–${num(w.t1)} s · AI-ul a ales unghiul ${w.chosen}${w.peak ? ' · moment de vârf' : ''}`}),
      h('q', {text: s.motiv || (sh && sh.why) || '—'}),
      scoreRows([['Artist', s.artist, true], ['Public', s.public, true], ['Cadru', s.cadru, true], ['Claritate', s.claritate], ['Stabilitate', s.stabilitate]]),
      h('div', {class: 'alts', text: `Scor total ${num(s.total)}${alts ? ' · alternative: ' + alts : ''}`}));
  }
  video.addEventListener('timeupdate', () => {
    const t = video.currentTime; head.style.left = (t / dur * 100) + '%';
    const i = edit.windows.findIndex(w => t >= w.t0 && t < w.t1);
    if (i >= 0 && i !== selected && !video.paused) selectWindow(i);
  });
  selectWindow(0);
  return h('section', {class: 'glass panel'},
    h('div', {class: 'panel-head'}, h('h2', {text: 'Montajul AI'}), tag('ai', 'Imagini generate cu AI · artist fictiv')),
    h('div', {class: 'edit-wrap'},
      h('div', {}, video, h('span', {class: 'ai-label', text: 'Imagini generate cu AI · artist fictiv'})),
      h('div', {},
        h('p', {class: 'small muted', style: {marginTop: 0}, text: `Montaj real produs de CrowdCut pe clipuri demo generate cu AI (nu pe cele 20 din stânga). ${edit.shots.length} cadre, ${edit.windows.length} ferestre notate.`}),
        h('div', {class: 'tiny muted', text: 'Cadre (literă = unghi)'}), cuts,
        h('div', {class: 'tiny muted', text: 'Ferestre notate · apasă pe una'}), wins,
        why,
        h('p', {class: 'tiny muted', text: 'Artist, public, cadru: note 0–10 date de AI pe cadre. Claritate și stabilitate: măsurate cu OpenCV.'}))));
}

function stylePanel(style) {
  if (!style) return null;
  const pal = style.palette || [];
  const g = style.grade || {};
  const moodTiles = [
    ['Paletă', pal[0], pal[1]], [`Contrast ${g.contrast}`, pal[1], pal[2]], [`Grain ${g.grain}`, pal[0], pal[2]],
    [g.vignette ? 'Vignetă' : 'Fără vignetă', pal[3], pal[1]], [`Saturație ${g.saturation}`, pal[2], pal[3]], [style.typography?.style || 'Titluri', pal[1], pal[0]]];
  const r = style.rhythm || {};
  return h('section', {class: 'glass panel', style: {marginTop: '16px'}},
    h('div', {class: 'panel-head'}, h('h2', {text: 'Stilul artistului'}), demoTag('Exemplu de format'), soonTag('Research AI în curând')),
    h('div', {class: 'style-grid'},
      h('div', {},
        h('div', {class: 'mood'}, moodTiles.map(([t, a, b]) => h('div', {style: {background: `linear-gradient(145deg,${a},${b})`}, text: t}))),
        h('p', {class: 'tiny muted', text: 'Moodboard-ul cu imagini vine din research-ul AI; aici sunt doar parametrii de stil.'})),
      h('div', {},
        h('div', {class: 'tiny muted', text: 'Paletă'}),
        h('div', {class: 'palette'}, pal.map(c => h('span', {style: {background: c}, text: c}))),
        h('dl', {class: 'kv'},
          h('dt', {text: 'Estetic'}), h('dd', {text: style.aesthetic}),
          h('dt', {text: 'Ritm'}), h('dd', {text: `${r.cuts_per_beat} tăietură pe beat${r.slowmo_on_drop ? ', slow-motion pe drop' : ''}${r.multi_angle_replay ? ', reluare din mai multe unghiuri' : ''}`}),
          h('dt', {text: 'Tranziții'}), h('dd', {text: (style.transitions || []).join(', ')}),
          h('dt', {text: 'Titluri'}), h('dd', {text: `${style.typography?.style}, ${style.typography?.position}`}),
          h('dt', {text: 'Subtitrări'}), h('dd', {text: style.captions}),
          h('dt', {text: 'Surse'}), h('dd', {text: style.sources?.length ? style.sources.join(', ') : 'în curând'})),
        h('button', {class: 'btn btn-ghost btn-sm', type: 'button', disabled: true, style: {marginTop: '12px'}}, 'Regenerează în alt stil · în curând'))));
}

// ---------------------------------------------------------------- O5 / O6 simulations
function postModal(edit, moment) {
  const authors = moment.clips.slice(0, 5).map(c => '@' + c.author).join(', ');
  const caption = h('textarea', {'aria-label': 'Descriere'});
  caption.value = 'Gemstone, din 20 de telefoane din public. Don Toliver, Main Stage, ziua 5.\n\n#BeachPlease2026 #DonToliver #Gemstone #CrowdCut';
  const plats = ['TikTok', 'Instagram Reels', 'YouTube Shorts'].map((p, i) => h('label', {class: 'check'}, h('input', {type: 'checkbox', checked: i < 2, value: p}), p));
  const out = h('div');
  const run = async schedule => {
    const platforms = plats.map(l => l.querySelector('input')).filter(i => i.checked).map(i => i.value);
    if (!platforms.length) return toast('Alege cel puțin o platformă.');
    clear(out, h('p', {class: 'small muted', text: 'Se pregătește…'}));
    const r = await api.publishEdit(edit.id, {platforms, caption: caption.value, schedule});
    clear(out, h('div', {class: 'confirm'},
      h('b', {text: schedule ? 'Programat pentru 13 iulie, 12:00' : 'Gata de postat'}),
      h('p', {class: 'small', style: {margin: '6px 0 0'}, text: `Simulare: nimic nu a fost publicat. Platforme: ${r.platforms.join(', ')}.`})));
  };
  modal('Postează pe @beachplease', h('div', {class: 'post'},
    h('div', {}, h('div', {class: 'phone-prev'}, h('video', {src: edit.video_url, muted: true, autoplay: true, loop: true, playsinline: true})),
      h('span', {class: 'ai-label', text: 'Imagini generate cu AI · artist fictiv'})),
    h('div', {},
      h('div', {class: 'row'}, h('b', {text: 'Descriere scrisă de AI'}), demoTag('Text demo'), tag('demo', 'Simulare')),
      caption,
      h('p', {class: 'small', text: `Tag-uri automate pentru autorii unghiurilor: filmat de ${authors}`}),
      h('div', {class: 'checks'}, plats),
      h('div', {class: 'row wrap', style: {marginTop: '14px'}},
        h('button', {class: 'btn btn-primary', type: 'button', onclick: () => run(true)}, 'Programează'),
        h('button', {class: 'btn btn-ghost', type: 'button', onclick: () => run(false)}, 'Postează acum')),
      h('div', {style: {marginTop: '14px'}}, out))));
}

function sendModal(edit, set) {
  const items = ['Montajul 9:16', 'Cele 20 de unghiuri brute sincronizate', 'Harta reacției pe set', 'Top 5 momente']
    .map(t => h('label', {class: 'check'}, h('input', {type: 'checkbox', checked: true, value: t}), t));
  const msg = h('textarea', {'aria-label': 'Mesaj'});
  msg.value = `Salut! Vă trimitem montajul cu Gemstone din setul de la Beach, Please! (${dayLabel(set.start)}), făcut din clipurile publicului, plus harta reacției pe tot setul.`;
  const out = h('div');
  modal('Trimite artistului', h('div', {},
    h('div', {class: 'row'}, h('span', {class: 'small', text: 'Către: Echipa Don Toliver (management)'}), tag('demo', 'Simulare')),
    h('p', {class: 'small muted', text: 'Ce conține pachetul'}), h('div', {class: 'checks'}, items),
    h('p', {class: 'small muted', text: 'Mesaj scris de AI (îl poți schimba)'}), msg,
    h('div', {class: 'row', style: {marginTop: '12px'}}, h('button', {class: 'btn btn-primary', type: 'button', onclick: async () => {
      const include = items.map(l => l.querySelector('input')).filter(i => i.checked).map(i => i.value);
      if (!include.length) return toast('Alege ce trimiți.');
      clear(out, h('p', {class: 'small muted', text: 'Se pregătește…'}));
      await api.sendToArtist(edit.id, {include, message: msg.value});
      clear(out, h('div', {class: 'confirm'}, h('b', {text: 'Pachet pregătit'}), h('p', {class: 'small', style: {margin: '6px 0 0'}, text: `Simulare: nimic nu a fost trimis. Conține: ${include.join(', ')}.`})));
    }}, 'Trimite')),
    h('div', {style: {marginTop: '12px'}}, out)), {wide: false});
}

// ---------------------------------------------------------------- O7 live (real backend)
async function renderLive(body) {
  const url = await api.getPublicUrl();
  const qr = h('section', {class: 'glass qr-big'},
    h('div', {class: 'row', style: {justifyContent: 'center'}}, realTag('Upload real')),
    url ? h('img', {src: '/qr.svg?u=' + encodeURIComponent(url), alt: 'Cod QR pentru încărcare'}) : null,
    h('h2', {text: 'Filmează sala și încarcă aici', style: {fontSize: '20px', marginTop: '10px'}}),
    url ? h('div', {class: 'url', text: url.replace('https://', '')})
      : h('p', {class: 'small muted', text: 'Tunelul nu e pornit. În backend/: python -m tools.tunnel'}));
  const received = h('b', {text: '0'}), lastJob = h('b', {text: '—'});
  const list = h('div', {class: 'clip-list'});
  const songSel = h('select', {'aria-label': 'Piesa'}, h('option', {value: ''}, 'Fără piesă: aliniez clipurile între ele'));
  const songFile = h('input', {type: 'file', accept: 'audio/*,.wav,.mp3,.m4a,.flac,.ogg', hidden: true});
  const startBtn = h('button', {class: 'btn btn-ai', type: 'button', disabled: true}, 'Fă montajul');
  const job = h('div');
  const result = h('div');
  let busy = false;
  const selected = () => [...list.querySelectorAll('input:checked')].map(i => i.value);
  const refreshBtn = () => { const n = selected().length; startBtn.disabled = busy || !n; startBtn.textContent = busy ? 'Se face montajul…' : `Fă montajul (${n})`; };

  async function loadClips() {
    let clips;
    try { ({clips} = await api.listUploads()); } catch (e) { clear(list, h('p', {class: 'small err', text: 'Nu pot citi clipurile: ' + e.message})); return; }
    received.textContent = clips.length;
    const checked = new Set(selected());
    const known = new Set([...list.querySelectorAll('input')].map(i => i.value));
    clear(list, clips.length ? clips.slice().reverse().map(c => h('label', {class: 'clip-item'},
      h('input', {type: 'checkbox', value: c.file, checked: checked.has(c.file) || !known.has(c.file), onchange: refreshBtn}),
      h('span', {text: shortName(c.file)}), h('small', {class: 'muted', text: (c.bytes / 1048576).toFixed(1) + ' MB'})))
      : h('p', {class: 'small muted', text: 'Încă nu a venit niciun clip. Scanează codul cu telefonul.'}));
    refreshBtn();
  }
  async function loadSongs(pick) {
    try {
      const {songs} = await api.listSongs(); const keep = pick || songSel.value;
      songSel.length = 1; songs.slice().reverse().forEach(s => songSel.add(new Option(shortName(s.file), s.file)));
      songSel.value = [...songSel.options].some(o => o.value === keep) ? keep : '';
    } catch (_) { /* optional */ }
  }
  songFile.addEventListener('change', async () => {
    const f = songFile.files[0]; songFile.value = ''; if (!f) return;
    try { const r = await api.uploadSong(f); toast('Piesa e încărcată.'); loadSongs(r.file); } catch (e) { toast('Piesa nu s-a încărcat: ' + e.message); }
  });
  const STAGES = {queued: 'În așteptare', sync: 'Sincronizez după sunet', analyze: 'Notez claritatea și stabilitatea', vision: 'AI-ul se uită la cadre', choose: 'Aleg unghiurile', render: 'Randez clipul vertical', done: 'Gata'};
  startBtn.addEventListener('click', async () => {
    busy = true; refreshBtn();
    const bar = h('i'), label = h('span', {text: STAGES.queued}), pct = h('span', {text: '0%'});
    clear(job, h('div', {class: 'row small'}, label, h('span', {class: 'spacer'}), pct), h('div', {class: 'bar'}, bar));
    try {
      const {job_id} = await api.startMontage(selected(), songSel.value);
      for (;;) {
        await new Promise(r => setTimeout(r, 900));
        const j = await api.getJob(job_id);
        label.textContent = STAGES[j.stage] || j.stage; pct.textContent = Math.round(j.progress * 100) + '%'; bar.style.width = j.progress * 100 + '%';
        if (j.status === 'error') throw new Error(j.error);
        if (j.status === 'done') { lastJob.textContent = j.result.clips.filter(c => c.used_s > 0).length; showRealResult(result, j); break; }
      }
    } catch (e) { clear(job, h('p', {class: 'small err', text: 'Montajul nu s-a făcut: ' + e.message})); }
    busy = false; refreshBtn();
  });

  body.append(h('div', {class: 'page-head'},
    h('div', {}, h('h1', {text: 'Live din sală'}), h('div', {class: 'sub', text: 'Clipurile urcate acum de pe telefoane, montate pe loc de motorul CrowdCut.'})),
    h('span', {class: 'spacer'}), realTag('Totul de pe acest ecran e real')),
    h('div', {class: 'live'},
      h('div', {}, qr, h('div', {class: 'counter'},
        h('div', {class: 'glass'}, received, h('span', {class: 'small muted', text: 'clipuri primite'})),
        h('div', {class: 'glass'}, lastJob, h('span', {class: 'small muted', text: 'unghiuri în ultimul montaj'})))),
      h('section', {class: 'glass panel'},
        h('div', {class: 'panel-head'}, h('h2', {text: 'Clipuri pentru montaj'}), h('span', {class: 'spacer'}),
          h('button', {class: 'btn btn-ghost btn-sm', type: 'button', onclick: () => { list.querySelectorAll('input').forEach(i => { i.checked = true; }); refreshBtn(); }}, 'Bifează toate'),
          h('button', {class: 'btn btn-ghost btn-sm', type: 'button', onclick: loadClips}, '↻')),
        list,
        h('div', {class: 'row wrap'}, h('div', {style: {flex: '1 1 240px'}}, songSel),
          h('button', {class: 'btn btn-ghost btn-sm', type: 'button', onclick: () => songFile.click()}, 'Încarcă piesa'), songFile),
        h('div', {style: {margin: '14px 0 8px'}}, startBtn), job, result)));
  await Promise.all([loadClips(), loadSongs()]);
  timers.push(setInterval(() => { if (!busy) loadClips(); }, 4000));
  const latest = await api.getLatestJob().catch(() => null);
  if (latest && latest.status === 'done') { lastJob.textContent = latest.result.clips.filter(c => c.used_s > 0).length; showRealResult(result, latest); }
}

function showRealResult(box, job) {
  const r = job.result;
  const placed = r.clips.filter(c => c.status === 'ok');
  const covered = r.windows.filter(w => Object.keys(w.scores).length);
  const lo = Math.min(...r.windows.map(w => w.t0)), hi = Math.max(...r.windows.map(w => w.t1)), span = Math.max(hi - lo, 1e-3);
  const detail = h('div', {'aria-live': 'polite'}, h('p', {class: 'small muted', text: 'Apasă pe un segment ca să vezi notele.'}));
  const showWhy = (w, file) => {
    const s = w.scores[file];
    clear(detail, h('div', {class: 'why', style: {marginTop: '10px'}},
      h('div', {class: 'when', text: `${num(w.t0)}–${num(w.t1)} s · ${shortName(file)}${w.chosen === file ? ' · ales de AI' : ''}`}),
      s.motiv ? h('q', {text: s.motiv}) : null,
      scoreRows([['Artist', s.artist, true], ['Public', s.public, true], ['Cadru', s.cadru, true],
        ['Claritate', s.sharpness_n * 10], ['Stabilitate', s.stability_n * 10]]),
      h('div', {class: 'alts', text: `Scor total ${num(s.score * 10)} / 10`})));
  };
  const firstChosen = r.windows.find(w => w.chosen && Object.keys(w.scores).length > 1) || r.windows.find(w => w.chosen);
  const tl = h('div', {class: 'real-tl'}, placed.map(c => h('div', {class: 'track'},
    h('span', {class: 'small', text: shortName(c.file), title: c.file}),
    h('div', {class: 'line'}, covered.filter(w => w.scores[c.file]).map(w => {
      const s = w.scores[c.file];
      const label = `${num(w.t0)}–${num(w.t1)} s · ${shortName(c.file)}${w.chosen === c.file ? ' · ales' : ''}`;
      return h('button', {type: 'button', class: w.chosen === c.file ? 'best' : '', title: label, 'aria-label': label,
        style: {left: ((w.t0 - lo) / span * 100) + '%', width: ((w.t1 - w.t0) / span * 100) + '%'}, onclick: () => showWhy(w, c.file)});
    })))));
  const left = r.clips.filter(c => c.status !== 'ok');
  clear(box, h('div', {class: 'row', style: {alignItems: 'flex-start', gap: '16px', marginTop: '14px', flexWrap: 'wrap'}},
    h('video', {class: 'result-video', src: job.video_url, controls: true, playsinline: true}),
    h('div', {style: {flex: '1 1 300px'}},
      h('div', {class: 'row'}, h('b', {text: `Montaj live · ${num(r.duration_s)} s`}), realTag('Rezultat real'), r.ai && r.ai.used ? tag('ai', 'Notat de AI') : null),
      h('p', {class: 'small muted', text: `${r.segments.length} segmente · ${r.grid === 'beats' ? 'tăieturi pe ritm' : 'tăieturi la 2 s'} · procesat în ${num(r.timings.total)} s`}),
      tl, detail,
      r.ai && r.ai.used ? h('p', {class: 'tiny muted', text: `AI vision (Claude) a notat ${r.ai.windows} momente: artist, public, cadru. Claritate și stabilitate: OpenCV.`})
        : h('p', {class: 'tiny muted', text: 'AI vision nu a rulat (fără cheie Anthropic sau un singur unghi pe moment): notele sunt doar claritate și stabilitate.'}),
      r.warnings.filter(x => x.startsWith('AI vision')).map(x => h('p', {class: 'tiny err', text: x})),
      left.length ? h('p', {class: 'tiny muted', text: 'Lăsate deoparte: ' + left.map(c => `${shortName(c.file)} (${statusRo(c.status)})`).join(', ')}) : null,
      h('a', {class: 'btn btn-ghost btn-sm', href: job.video_url, download: true}, 'Descarcă'))));
  if (firstChosen) showWhy(firstChosen, firstChosen.chosen);
}
