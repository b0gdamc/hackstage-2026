// Consola organizatorului: clipuri urcate pe ore (toate cele 5 zile), cutii pe zile, artiștii zilei,
// apoi pagina artistului cu montajul și acțiunile „Postează pe @beachplease” / „Trimite artistului”.
// Cifrele sunt date demo; momentele lui Ye și Bruno Mars × ROSÉ (Ziua 3) sunt reale.
import { $, el, say, nf, DAYS, MOMENTS } from './core.js';
import { showDetail, pauseDetail } from './detail.js';

const HOURS = ['14', '15', '16', '17', '18', '19', '20', '21', '22', '23', '00', '01', '02', '03'];
const hourIdx = t => { const h = t.split(':')[0]; return HOURS.indexOf(h); };

// distribuția pe ore: vârfuri la seturile artiștilor (mai mari la cei cu mai multe clipuri), plus zgomot fix
function hourly(day) {
  const w = HOURS.map((_, i) => 0.04 + 0.02 * Math.sin(i * 1.7 + day.n * 2.3) ** 2);
  day.artists.forEach(a => {
    const c = hourIdx(a.time);
    w.forEach((_, i) => { w[i] += (a.clips / 10000) * Math.exp(-((i - c - 0.4) ** 2) / 1.1); });
  });
  const s = w.reduce((a, b) => a + b, 0);
  return w.map(x => Math.round((x / s) * day.total));
}

let built = false;
let selDay = null;

function build() {
  if (built) return;
  built = true;
  const total = DAYS.reduce((a, d) => a + d.total, 0);
  const kpis = $('#kpis');
  [[nf(total), 'clipuri urcate'], [nf(Math.round(total * 0.42)), 'fani care au filmat'],
   [nf(DAYS.reduce((a, d) => a + d.artists.length, 0)), 'seturi sincronizate'], ['3', 'edituri AI gata de postat']]
    .forEach(([v, l]) => { const d = el('div'); d.append(el('b', null, v), el('span', null, l)); kpis.append(d); });

  const chart = $('#chart');
  const tip = el('div', 'tip');
  chart.append(tip);
  const all = DAYS.map(hourly);
  const max = Math.max(...all.flat());
  DAYS.forEach((day, di) => {
    const g = el('div', 'cg');
    g.dataset.day = day.n;
    all[di].forEach((v, i) => {
      const b = el('div', 'cb');
      b.style.height = `${Math.max(2, (v / max) * 100)}%`;
      if (v > max * 0.72) b.classList.add('peak');
      b.addEventListener('mouseenter', () => {
        tip.textContent = `${day.label} ${day.date}, ${HOURS[i]}:00 · ${nf(v)} clipuri`;
        const r = b.getBoundingClientRect(); const cr = chart.getBoundingClientRect();
        tip.style.left = `${r.left - cr.left + r.width / 2}px`;
        tip.classList.add('on');
      });
      b.addEventListener('mouseleave', () => tip.classList.remove('on'));
      b.addEventListener('click', () => { location.hash = `crowdcut/organizator/ziua-${day.n}`; });
      g.append(b);
    });
    chart.append(g);
  });

  const days = $('#days');
  DAYS.forEach((day, i) => {
    const prev = i ? DAYS[i - 1].total : null;
    const b = el('button', 'day');
    b.type = 'button';
    b.dataset.day = day.n;
    b.append(el('span', 'dn', `ZIUA ${day.n}`), el('span', 'dd', `${day.label}, ${day.date}`), el('b', null, nf(day.total)),
      el('span', 'dl', 'clipuri'));
    if (prev) {
      const pct = Math.round(((day.total - prev) / prev) * 100);
      b.append(el('span', pct >= 0 ? 'delta up' : 'delta down', `${pct >= 0 ? '+' : ''}${pct}% față de ziua ${i}`));
    } else b.append(el('span', 'delta', 'prima zi'));
    if (day.artists.some(a => a.moments)) b.append(el('span', 'badge g', 'EDIT AI GATA'));
    b.addEventListener('click', () => { location.hash = `crowdcut/organizator/ziua-${day.n}`; });
    days.append(b);
  });
}

function showDay(n) {
  const day = DAYS.find(d => d.n === n);
  if (!day) return;
  selDay = n;
  document.querySelectorAll('.day, .cg').forEach(x => x.classList.toggle('sel', +x.dataset.day === n));
  $('#dayPanel').hidden = false;
  $('#dayTitle').textContent = `ZIUA ${day.n} · ${day.label.toUpperCase()}, ${day.date.toUpperCase()}`;
  $('#daySub').textContent = `${nf(day.total)} clipuri · ${day.artists.length} seturi · apasă pe un artist`;
  const box = $('#artists');
  box.textContent = '';
  [...day.artists].sort((a, b) => b.clips - a.clips).forEach(a => {
    const c = el('button', a.moments ? 'artist real' : 'artist');
    c.type = 'button';
    const top = el('div', 'a-top');
    top.append(el('span', 'a-time', `${a.time} · ${a.stage}`),
      el('span', a.moments ? 'badge g' : 'badge', a.moments ? 'EDIT AI GATA' : 'MONTAJ ÎN LUCRU'));
    const nums = el('div', 'a-nums');
    [[nf(a.clips), 'clipuri'], [nf(a.phones), 'telefoane'], [a.moments ? String(a.moments.length) : '–', 'momente']]
      .forEach(([v, l]) => { const d = el('div'); d.append(el('b', null, v), el('span', null, l)); nums.append(d); });
    c.append(top, el('h3', null, a.name), nums);
    if (a.moments) {
      const v = el('video');
      v.src = `/regizor/events/${a.moments[0]}/out/montaj.mp4#t=3`;
      v.muted = true; v.loop = true; v.playsInline = true; v.preload = 'metadata';
      c.prepend(v);
      c.addEventListener('mouseenter', () => v.play().catch(() => {}));
      c.addEventListener('mouseleave', () => v.pause());
    }
    c.addEventListener('click', () => {
      if (a.moments) location.hash = `crowdcut/organizator/artist/${a.slug}`;
      else say(`Demo: ${a.name} are ${nf(a.clips)} clipuri sincronizate; montajele reale sunt la Ye și Bruno Mars × ROSÉ (Ziua 3).`);
    });
    box.append(c);
  });
}

async function showArtist(slug) {
  const day = DAYS.find(d => d.artists.some(a => a.slug === slug));
  const a = day && day.artists.find(x => x.slug === slug);
  if (!a || !a.moments) { location.hash = 'crowdcut/organizator'; return; }
  if (selDay !== day.n) showDay(day.n);
  const p = $('#artistPanel');
  p.hidden = false;
  $('#aKicker').textContent = `ZIUA ${day.n} · ${a.time} · ${a.stage.toUpperCase()} · ${nf(a.clips)} CLIPURI`;
  $('#aTitle').textContent = a.name.toUpperCase();
  const seg = $('#aMoments');
  seg.textContent = '';
  seg.hidden = a.moments.length < 2;
  const open = id => {
    seg.querySelectorAll('button').forEach(b => b.setAttribute('aria-selected', String(b.dataset.id === id)));
    const hasEdit = MOMENTS.find(x => x.id === id).director;
    ['#aPost', '#aSend'].forEach(s => { $(s).disabled = !hasEdit; $(s).title = hasEdit ? '' : 'Momentul ăsta are doar montajul multi-unghi, fără edit AI'; });
    showDetail(id, $('#detailSlot'), { scroll: false });
  };
  a.moments.forEach((id, i) => {
    const m = MOMENTS.find(x => x.id === id);
    const b = el('button', null, m.song);
    b.type = 'button';
    b.dataset.id = id;
    b.setAttribute('aria-selected', String(i === 0));
    b.addEventListener('click', () => open(id));
    seg.append(b);
  });
  open(a.moments[0]);
  p.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

let wired = false;
export function mountOrg(path) {
  build();
  if (!wired) {
    wired = true;
    $('#aPost').addEventListener('click', () => $('#btnPost').click());
    $('#aSend').addEventListener('click', () => $('#btnSend').click());
  }
  const [kind, arg] = path;
  if (kind === 'artist') { showArtist(arg); return; }
  $('#artistPanel').hidden = true;
  pauseDetail();
  if (kind && kind.startsWith('ziua-')) {
    showDay(+kind.slice(5));
    $('#dayPanel').scrollIntoView({ behavior: 'smooth', block: 'start' });
  } else {
    showDay(3);
    window.scrollTo(0, 0);
  }
}
