// Spectator flow (mobile first): home -> pick clips -> consent -> per-file upload -> processing status -> personal result.
// Upload, status and result are real (POST /upload, GET /jobs/latest). Points, notifications, live banner: demo data.
import * as api from './services.js';
import {h, clear, demoTag, realTag, soonTag, shortName, num, toast, modal, statusRo} from './ui.js';

const CONSENT_TEXT = 'Sunt de acord ca Beach, Please! să folosească acest clip în montaje și pe rețelele festivalului. Primesc credit când e folosit.';
const SETS = [
  {id: 'bp26-d5-don-toliver', label: 'Don Toliver · Main Stage · 12 iulie, 23:02'},
  {id: 'other', label: 'Alt concert (îl potrivim după sunet)'},
];
const STEPS = ['Clip primit', 'Sincronizat după sunet cu restul sălii', 'Unghiuri notate (AI + claritate, stabilitate)', 'Montaj vertical gata'];
const STAGE_INDEX = {queued: 1, sync: 1, analyze: 2, vision: 2, choose: 2, render: 3, done: 4};

let root, tab = 'home', timers = [];
const picked = [];          // {file, url, state: 'ready'|'uploading'|'done'|'fail', progress, error, server}
const stop = () => { timers.forEach(clearInterval); timers = []; };

export function mount(el) { root = el; render(); }
export function unmount() { stop(); }

function render() {
  stop();
  const views = {home: viewHome, upload: viewUpload, mine: viewMine, points: viewPoints, result: viewResult};
  const page = h('div', {class: 'fan'});
  const nav = h('nav', {class: 'fan-tabs', 'aria-label': 'Secțiuni'},
    ...[['home', '⌂', 'Acasă'], ['upload', '＋', 'Încarcă'], ['mine', '▶', 'Clipurile mele'], ['points', '★', 'Puncte']]
      .map(([id, icon, label]) => h('button', {type: 'button', 'aria-pressed': String(tab === id || (tab === 'result' && id === 'mine')),
        onclick: () => goTab(id)}, h('span', {'aria-hidden': 'true', text: icon}), label)));
  clear(root, nav, page);
  window.scrollTo({top: 0});
  views[tab](page);
}
const goTab = t => { tab = t; render(); };

function topBar(title, backTo) {
  return h('div', {class: 'fan-top'},
    backTo ? h('button', {class: 'back', type: 'button', onclick: () => goTab(backTo)}, '← Înapoi') : null,
    title ? h('b', {text: title}) : null,
    h('button', {class: 'bell', type: 'button', 'aria-label': 'Notificări', onclick: showNotifications}, '🔔', h('i')));
}

function showNotifications() {
  const n = api.getNotifications();
  modal('Notificări', h('div', {},
    h('div', {class: 'row'}, demoTag('Notificări demo')),
    h('div', {class: 'list'}, n.items.map(x => h('div', {class: 'li', style: {gridTemplateColumns: '1fr auto'}},
      h('span', {class: 'small', text: x.text}), h('span', {class: 's', text: x.when}))))), {wide: false});
}

// ---------------------------------------------------------------- S1 home
async function viewHome(page) {
  const mine = api.myUploads();
  const wave = (n, cls) => h('div', {class: 'wave ' + (cls || ''), 'aria-hidden': 'true'},
    Array.from({length: n}, (_, i) => h('i', {style: {height: (20 + Math.abs(Math.sin(i * 1.7)) * 80) + '%', animationDelay: (i * 0.07) + 's'}})));
  page.append(
    h('section', {class: 'hero'},
      h('div', {},
        h('span', {class: 'kicker'}, h('span', {class: 'dot'}), 'Live la festival'),
        h('h1', {}, 'Tu filmezi. ', h('span', {class: 'hl', text: 'Sala montează.'})),
        h('p', {class: 'lead', text: 'Urcă clipul de la concert. Îl potrivim după sunet cu ce au filmat ceilalți, iar AI-ul alege cel mai bun unghi la fiecare moment. Primești un clip vertical, gata de postat, cu credit pentru cadrele tale.'}),
        h('div', {class: 'hero-actions'},
          h('button', {class: 'btn btn-primary', type: 'button', onclick: () => goTab('upload')}, 'Încarcă un clip'),
          h('button', {class: 'btn btn-ghost', type: 'button', onclick: () => goTab('result')}, 'Montajul meu'))),
      h('div', {class: 'visual', 'aria-hidden': 'true'},
        h('div', {class: 'phones'},
          h('div', {class: 'ph-s'}, h('span', {text: 'Fan 1'})),
          h('div', {class: 'ph-s'}, h('span', {text: 'Fan 2'})),
          h('div', {class: 'ph-s'}, h('span', {text: 'Fan 3'})),
          h('span', {class: 'merge', text: '→'}),
          h('div', {class: 'ph-out'}, h('b', {text: 'crowdcut.mp4'}), h('em', {text: 'AI: unghiul 2, artist centrat'}), wave(14))),
        wave(48, 'wave-line'))),
    h('section', {class: 'how'},
      h('div', {}, h('i', {text: '1'}), h('b', {text: 'Filmezi din public'}), h('span', {text: '15–60 s din piesa care îți place, de unde stai.'})),
      h('div', {}, h('i', {text: '2'}), h('b', {text: 'Sincronizăm după sunet'}), h('span', {text: 'Toate clipurile din sală ajung pe aceeași linie de timp.'})),
      h('div', {}, h('i', {text: '3'}), h('b', {text: 'AI-ul face montajul'}), h('span', {text: 'Alege unghiul cel mai bun și îți arată de ce.'}))));
  const grid = h('div', {class: 'home-grid'});
  page.append(grid);
  grid.append(
    h('section', {},
      h('div', {class: 'live-banner'}, h('span', {class: 'dot'}),
        h('span', {}, h('b', {text: 'Don Toliver cântă acum pe Main Stage. '}), 'Încarcă ce filmezi.'), h('span', {class: 'spacer'}), demoTag('Demo')),
      topBar()),
    h('section', {class: 'glass card'},
      h('div', {class: 'row'}, h('b', {text: 'Clipurile tale'}), h('span', {class: 'spacer'}), mine.length ? realTag('De pe acest dispozitiv') : null),
      mine.length ? h('div', {class: 'list'}, mine.slice(0, 3).map(mineRow)) :
        h('p', {class: 'small muted', text: 'Încă nu ai încărcat nimic de pe acest dispozitiv.'}),
      mine.length ? h('button', {class: 'btn btn-ghost btn-sm', type: 'button', style: {marginTop: '10px'}, onclick: () => goTab('mine')}, 'Vezi toate') : null));
  const r = await api.getRewards();
  grid.append(h('section', {class: 'glass card'},
    h('div', {class: 'row'}, h('b', {text: 'Punctele tale'}), h('span', {class: 'spacer'}), demoTag()),
    h('div', {class: 'points'}, h('b', {text: r.points}), h('span', {class: 'muted small', text: `puncte · locul ${r.rank_tonight} în seara asta`})),
    h('button', {class: 'btn btn-ghost btn-sm', type: 'button', onclick: () => goTab('points')}, 'Recompense')));
}

function mineRow(u) {
  const at = new Date(u.at).toLocaleTimeString('ro-RO', {hour: '2-digit', minute: '2-digit'});
  return h('div', {class: 'li'}, h('div', {class: 'th', 'aria-hidden': 'true', text: '🎬'}),
    h('div', {}, h('b', {text: u.name}), h('span', {class: 's', text: `${u.set} · încărcat la ${at}`})),
    h('button', {class: 'btn btn-ghost btn-sm', type: 'button', onclick: () => goTab('result')}, 'Status'));
}

// ---------------------------------------------------------------- S2 upload
let addFiles = () => {};

function viewUpload(page) {
  const left = h('div'), side = h('aside', {class: 'glass up-side'});
  page.append(topBar('Încarcă', 'home'),
    h('h1', {text: 'Alege clipurile'}),
    h('p', {class: 'small muted', text: 'Clipuri de 15–60 s, filmate în 1080p (nu 4K). Maxim 100 MB pe clip.'}),
    h('div', {class: 'up-grid'}, left, side));
  const onFiles = e => { addFiles(e.target.files); e.target.value = ''; };
  left.append(h('div', {class: 'src'},
    h('label', {}, h('span', {'aria-hidden': 'true', text: '📷'}), 'Filmează acum',
      h('input', {type: 'file', accept: 'video/*', capture: 'environment', onchange: onFiles})),
    h('label', {}, h('span', {'aria-hidden': 'true', text: '🖼'}), 'Din galerie',
      h('input', {type: 'file', accept: 'video/*', multiple: true, onchange: onFiles}))));

  const list = h('div', {class: 'picked'});
  const setSel = h('select', {'aria-label': 'Concertul'}, SETS.map(s => h('option', {value: s.id}, s.label)));
  const consent = h('input', {type: 'checkbox', id: 'consent'});
  const send = h('button', {class: 'btn btn-primary', type: 'button', style: {width: '100%', marginTop: '12px', padding: '15px'}});
  const doneBox = h('div', {class: 'confirm', hidden: true, style: {marginTop: '12px'}},
    h('b', {text: 'Clipurile au ajuns.'}),
    h('p', {class: 'small muted', text: 'Le potrivim după sunet cu clipurile din sală când organizatorul face montajul.'}),
    h('button', {class: 'btn btn-primary btn-sm', type: 'button', onclick: () => goTab('result')}, 'Vezi statusul'));

  function draw() {
    clear(list, picked.map((p, i) => {
      const pct = Math.round(p.progress * 100);
      const st = {ready: 'Pregătit', uploading: `Se încarcă… ${pct}%`, done: 'Încărcat', fail: 'Nu s-a încărcat: ' + p.error}[p.state];
      return h('div', {class: 'pick ' + p.state},
        h('video', {src: p.url, muted: true, playsinline: true, preload: 'metadata'}),
        h('div', {}, h('div', {class: 'nm', text: p.file.name}),
          h('div', {class: 'st', text: `${(p.file.size / 1048576).toFixed(1)} MB · ${st}`}),
          p.state !== 'ready' ? h('div', {class: 'bar'}, h('i', {style: {width: pct + '%'}})) : null),
        p.state === 'fail' ? h('button', {class: 'btn btn-ghost btn-sm', type: 'button', disabled: !consent.checked,
            onclick: () => uploadOne(p, draw, currentSet())}, 'Reîncearcă')
          : p.state === 'ready' ? h('button', {class: 'rm', type: 'button', 'aria-label': 'Scoate ' + p.file.name,
            onclick: () => { URL.revokeObjectURL(p.url); picked.splice(i, 1); draw(); }}, '×')
          : h('span'));
    }));
    const waiting = picked.filter(p => p.state === 'ready' || p.state === 'fail');
    const busy = picked.some(p => p.state === 'uploading');
    send.disabled = busy || !waiting.length || !consent.checked;
    send.textContent = busy ? 'Se încarcă…' : !picked.length ? 'Alege un clip' : !waiting.length ? 'Trimis'
      : !consent.checked ? 'Bifează acordul ca să trimiți' : `Trimite ${waiting.length === 1 ? 'clipul' : waiting.length + ' clipuri'}`;
    doneBox.hidden = !picked.length || picked.some(p => p.state !== 'done');
  }
  const currentSet = () => SETS.find(s => s.id === setSel.value);
  consent.addEventListener('change', draw);
  send.addEventListener('click', async () => {
    if (!consent.checked) return;
    for (const p of picked.filter(p => p.state === 'ready' || p.state === 'fail')) await uploadOne(p, draw, currentSet());
  });
  addFiles = files => {
    for (const f of files) {
      if (!f.type.startsWith('video/') && !/\.(mp4|mov|m4v|webm|3gp|mkv)$/i.test(f.name)) { toast(`${f.name} nu e video.`); continue; }
      if (f.size > 100 * 1048576) { toast(`${f.name} are peste 100 MB. Filmează în 1080p.`); continue; }
      picked.push({file: f, url: URL.createObjectURL(f), state: 'ready', progress: 0});
    }
    draw();
  };
  left.append(list);
  side.append(
    h('label', {class: 'small muted', style: {display: 'block'}, text: 'Concertul'}), setSel,
    h('p', {class: 'tiny muted', text: 'Detectarea concertului din ora clipului vine în curând. Până atunci alege-l din listă.'}),
    h('label', {class: 'consent', for: 'consent'}, consent, h('span', {text: CONSENT_TEXT})),
    h('p', {class: 'tiny muted', text: 'Acordul e cerut pe acest telefon înainte de trimitere. Serverul de demo nu îl salvează încă.'}),
    send, doneBox);
  draw();
}

async function uploadOne(p, draw, set) {
  p.state = 'uploading'; p.progress = 0; p.error = null; draw();
  let last = 0;
  try {
    const r = await api.uploadClip(p.file, x => { p.progress = x; if (Date.now() - last > 120) { last = Date.now(); draw(); } });
    p.state = 'done'; p.progress = 1; p.server = r.file;
    api.rememberUpload({file: r.file, name: p.file.name, set: set.label.split(' · ')[0], at: Date.now()});
  } catch (e) {
    p.state = 'fail'; p.error = e.message || 'eroare';
  }
  draw();
}

// ---------------------------------------------------------------- S5 my clips
function viewMine(page) {
  const mine = api.myUploads();
  const two = h('div', {class: 'two'});
  page.append(topBar(), h('h1', {text: 'Clipurile mele'}), two);
  two.append(
    h('section', {class: 'glass card'},
      h('div', {class: 'row'}, h('b', {text: 'De pe acest dispozitiv'}), h('span', {class: 'spacer'}), realTag()),
      mine.length ? h('div', {class: 'list'}, mine.map(mineRow)) : h('p', {class: 'small muted', text: 'Nimic încă. Încarcă un clip din sală.'}),
      h('button', {class: 'btn btn-primary btn-sm', type: 'button', style: {marginTop: '10px'}, onclick: () => goTab('result')}, 'Vezi montajul')));
  api.getRewards().then(r => two.append(h('section', {class: 'glass card'},
    h('div', {class: 'row'}, h('b', {text: 'Cum arată statusurile'}), h('span', {class: 'spacer'}), demoTag('Exemple')),
    h('div', {class: 'list'}, r.uploads.map(u => h('div', {class: 'li'},
      u.thumb_url ? h('img', {class: 'th', src: api.MEDIA + u.thumb_url, alt: ''}) : h('div', {class: 'th', 'aria-hidden': 'true', text: u.status === 'rejected' ? '✕' : '⏳'}),
      h('div', {}, h('b', {text: u.moment}), h('span', {class: 's', text:
        u.status === 'synced' ? `Sincronizat cu ${u.angles} unghiuri${u.used_official ? ' · Folosit de @beachplease' : ''}`
        : u.status === 'processing' ? 'Se procesează' : 'Respins: ' + u.reason})),
      h('span')))))));
}

// ---------------------------------------------------------------- S3 processing + S4 result (real)
async function viewResult(page) {
  const mine = api.myUploads();
  const mineSet = new Set(mine.map(u => u.file));
  const box = h('div');
  page.append(topBar('Montajul tău', 'mine'), box);

  async function refresh() {
    let job;
    try { job = await api.getLatestJob(); } catch (e) { clear(box, h('p', {class: 'err small', text: 'Nu pot citi statusul: ' + e.message})); return; }
    if (!mine.length) return clear(box, h('h1', {text: 'Încă nu ai trimis clipuri'}),
      h('p', {class: 'small muted', text: 'Încarcă un clip și urmărește aici cum intră în montaj.'}),
      h('button', {class: 'btn btn-primary', type: 'button', onclick: () => goTab('upload')}, 'Încarcă'), demoResult());
    const includesMe = job && job.clips.some(c => mineSet.has(c));
    if (!includesMe) return clear(box, h('h1', {text: 'Clipul tău așteaptă montajul'}), steps(1, null),
      h('p', {class: 'small muted', text: 'Organizatorul pornește montajul din clipurile primite. Pagina se actualizează singură.'}), demoResult());
    if (job.status === 'error') return clear(box, h('h1', {text: 'Montajul nu a mers'}), steps(STAGE_INDEX[job.stage] || 1, null),
      h('p', {class: 'err small', text: job.error}));
    if (job.status !== 'done') return clear(box, h('h1', {text: 'Lucrăm la montaj'}), steps(STAGE_INDEX[job.stage] || 1, job.progress));
    stop();
    clear(box, personal(job, mineSet));
  }
  await refresh();
  if (tab === 'result') timers.push(setInterval(refresh, 2000));
}

function steps(current, progress) {
  return h('ul', {class: 'steps'}, STEPS.map((label, i) => h('li', {class: i < current ? 'done' : i === current ? 'now' : ''},
    h('i', {text: i < current ? '✓' : String(i + 1)}),
    h('span', {text: label + (i === current && progress != null ? ` · ${Math.round(progress * 100)}%` : '')}))));
}

function personal(job, mineSet) {
  const r = job.result;
  const mySegs = r.segments.filter(s => mineSet.has(s.file));
  const used = mySegs.reduce((a, s) => a + (s.t1 - s.t0), 0);
  let pos = 0;
  const tl = h('div', {class: 'mini-tl', 'aria-hidden': 'true'}, r.segments.map(s => {
    const w = (s.t1 - s.t0) / r.duration_s * 100;
    const el = h('i', {class: mineSet.has(s.file) ? 'mine' : '', style: {left: pos + '%', width: w + '%'}}); pos += w; return el;
  }));
  const rejected = r.clips.filter(c => mineSet.has(c.file) && c.status !== 'ok');
  const headline = mySegs.length
    ? `Unghiul tău apare de ${mySegs.length} ${mySegs.length === 1 ? 'dată' : 'ori'}: ${num(used)} s din ${num(r.duration_s)} s.`
    : rejected.length ? 'Clipul tău nu a putut fi potrivit cu sala de data asta.' : 'De data asta AI-ul a ales alte unghiuri.';
  const phones = r.clips.filter(c => c.used_s > 0).length;
  return h('div', {},
    h('div', {class: 'row wrap'}, h('h1', {text: 'Clipul tău, montat'}), realTag('Montaj real'), r.ai && r.ai.used ? h('span', {class: 'tag tag-ai', text: 'Ales de AI'}) : null),
    h('div', {class: 'res-grid'},
    h('video', {class: 'player', src: job.video_url, controls: true, playsinline: true}),
    h('div', {},
    steps(4, null),
    h('p', {style: {fontWeight: 650, margin: '20px 0 4px', fontSize: '18px'}, text: headline}),
    tl, h('p', {class: 'tiny muted', text: `Magenta = momentele cu unghiul tău. Montajul are ${r.segments.length} cadre din ${phones} ${phones === 1 ? 'telefon' : 'telefoane'}.`}),
    rejected.length ? h('p', {class: 'tiny muted', text: 'Nefolosit: ' + rejected.map(c => `${shortName(c.file)} (${statusRo(c.status)})`).join(', ')}) : null,
    h('div', {class: 'row wrap'},
      h('a', {class: 'btn btn-primary', href: job.video_url, download: 'crowdcut.mp4'}, 'Descarcă'),
      h('button', {class: 'btn btn-ghost', type: 'button', onclick: () => share(job.video_url)}, 'Distribuie')))));
}

async function share(url) {
  const full = new URL(url, location.href).href;
  if (navigator.share) { try { await navigator.share({title: 'CrowdCut', url: full}); } catch (_) { /* cancelled */ } return; }
  try { await navigator.clipboard.writeText(full); toast('Linkul e copiat.'); } catch (_) { toast(full); }
}

function demoResult() {
  return h('section', {class: 'glass card', style: {marginTop: '18px'}},
    h('div', {class: 'row'}, h('b', {text: 'Așa arată un rezultat'}), h('span', {class: 'spacer'}), demoTag('Exemplu')),
    h('video', {class: 'player', src: api.MEDIA + 'media/montaj_demo.mp4', muted: true, playsinline: true, controls: true, preload: 'metadata'}),
    h('span', {class: 'ai-label', style: {textAlign: 'center'}, text: 'Imagini generate cu AI · artist fictiv'}));
}

// ---------------------------------------------------------------- S6 points (mock)
async function viewPoints(page) {
  const r = await api.getRewards();
  page.append(topBar(), h('div', {class: 'row'}, h('h1', {text: 'Puncte'}), h('span', {class: 'spacer'}), demoTag('Funcție demo')),
    h('div', {class: 'two'},
    h('section', {class: 'glass card'},
      h('div', {class: 'points'}, h('b', {text: r.points}), h('span', {class: 'muted small', text: `@${r.handle} · locul ${r.rank_tonight} în seara asta`})),
      h('div', {class: 'list'}, r.history.map(x => h('div', {class: 'li', style: {gridTemplateColumns: '1fr auto'}},
        h('span', {class: 'small', text: x.what}), h('b', {text: '+' + x.points}))))),
    h('section', {class: 'glass card'}, h('div', {class: 'row'}, h('b', {text: 'Recompense'}), h('span', {class: 'spacer'}), soonTag()),
      h('div', {class: 'list'}, r.perks.map(p => h('div', {class: 'li', style: {gridTemplateColumns: '1fr auto'}},
        h('span', {class: 'small', text: p.title}),
        h('button', {class: 'btn btn-ghost btn-sm', type: 'button', disabled: true}, `${p.cost} p`)))),
      h('p', {class: 'tiny muted', text: 'Schimbul de puncte nu e activ în demo.'}))));
}
