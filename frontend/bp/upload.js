// Pagina „Urcă clipul tău”: drag & drop sau +, acord obligatoriu, upload real (POST /upload) cu progres.
import { $, el, say, nf, DAYS } from './core.js';

let files = [];
let ready = false;

function fillShows() {
  const sel = $('#show');
  if (sel.options.length) return;
  DAYS.forEach(d => {
    const g = document.createElement('optgroup');
    g.label = `Ziua ${d.n} · ${d.label}, ${d.date}`;
    d.artists.forEach(a => {
      const o = el('option', null, `${a.name} · ${a.time}, ${a.stage}`);
      o.value = a.slug;
      o.dataset.clips = a.clips;
      g.append(o);
    });
    sel.append(g);
  });
  sel.value = 'bruno-mars-ros';
  if (!sel.value) sel.selectedIndex = 0;
  sel.addEventListener('change', showCount);
  showCount();
}
function showCount() {
  const o = $('#show').selectedOptions[0];
  $('#liveN').textContent = nf(+o.dataset.clips);
}

function addFiles(list) {
  const vids = [...list].filter(f => f.type.startsWith('video/') || /\.(mp4|mov|m4v|webm|3gp|mkv)$/i.test(f.name));
  if (vids.length < list.length) say('Am păstrat doar fișierele video.');
  files.push(...vids.map(f => ({ f, row: null, done: false })));
  renderFiles();
}
function renderFiles() {
  const ul = $('#files');
  ul.textContent = '';
  files.forEach((it, i) => {
    const li = el('li');
    const name = el('span', 'fn', it.f.name);
    const size = el('span', 'muted small', `${(it.f.size / 1048576).toFixed(1)} MB`);
    const bar = el('i', 'pbar');
    bar.append(el('b'));
    const st = el('span', 'st small', it.done ? 'urcat ✓' : '');
    const rm = el('button', 'rm', '×');
    rm.type = 'button';
    rm.setAttribute('aria-label', `Scoate ${it.f.name}`);
    rm.onclick = () => { files.splice(i, 1); renderFiles(); };
    li.append(name, size, bar, st);
    if (!it.done) li.append(rm);
    it.row = li;
    ul.append(li);
  });
  check();
}
function check() {
  const pending = files.filter(x => !x.done).length;
  $('#send').disabled = !(pending && $('#consent').checked);
  $('#upNote').textContent = !files.length ? ''
    : !$('#consent').checked ? 'Bifează acordul ca să poți trimite.'
    : pending ? `${pending} ${pending === 1 ? 'clip gata' : 'clipuri gata'} de trimis.` : '';
}

function uploadOne(it) {
  return new Promise(resolve => {
    const xhr = new XMLHttpRequest();
    const fill = it.row.querySelector('.pbar b');
    const st = it.row.querySelector('.st');
    xhr.upload.onprogress = e => { if (e.lengthComputable) fill.style.width = `${(e.loaded / e.total) * 100}%`; };
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        it.done = true;
        fill.style.width = '100%';
        st.textContent = 'urcat ✓';
        it.row.querySelector('.rm')?.remove();
        resolve(true);
      } else {
        let msg = 'nu a mers';
        try { msg = JSON.parse(xhr.responseText).detail || msg; } catch { /* răspuns fără JSON */ }
        st.textContent = msg;
        st.classList.add('err');
        resolve(false);
      }
    };
    xhr.onerror = () => { st.textContent = 'fără conexiune'; st.classList.add('err'); resolve(false); };
    const fd = new FormData();
    fd.append('file', it.f);
    xhr.open('POST', '/upload');
    xhr.send(fd);
  });
}

async function send() {
  $('#send').disabled = true;
  $('#send').textContent = 'SE URCĂ…';
  const todo = files.filter(x => !x.done);
  let ok = 0;
  for (const it of todo) ok += (await uploadOne(it)) ? 1 : 0;
  $('#send').textContent = 'URCĂ ÎN CROWDCUT';
  check();
  if (!ok) return;
  const o = $('#show').selectedOptions[0];
  const h = $('#handle').value.trim().replace(/^@?/, '@');
  const n = +o.dataset.clips + ok;
  $('#liveN').textContent = nf(n);
  const done = $('#upDone');
  done.hidden = false;
  $('#doneTitle').textContent = ok === 1 ? 'CLIPUL TĂU E ÎN CROWDCUT' : `${ok} CLIPURI SUNT ÎN CROWDCUT`;
  $('#doneText').textContent = `L-am pus la ${o.textContent.split(' · ')[0]}, lângă alți ${nf(n - ok)} fani. `
    + 'Îl sincronizăm după sunet cu restul telefoanelor. Dacă unghiul tău intră în montaj, '
    + (h.length > 1 ? `${h} primește tag de la @beachplease` : 'primești tag de la @beachplease')
    + ' și puncte în aplicație.';
  done.scrollIntoView({ behavior: 'smooth', block: 'center' });
}

export function mountUpload() {
  fillShows();
  if (ready) return;
  ready = true;
  const drop = $('#drop');
  const input = $('#file');
  ['dragenter', 'dragover'].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.add('over'); }));
  ['dragleave', 'drop'].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.remove('over'); }));
  drop.addEventListener('drop', e => addFiles(e.dataTransfer.files));
  input.addEventListener('change', () => { addFiles(input.files); input.value = ''; });
  $('#consent').addEventListener('change', check);
  $('#send').addEventListener('click', send);
}
