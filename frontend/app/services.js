// Services adapter: one place that decides what is real and what is demo data.
//
// REAL (backend/main.py):  POST /upload, GET /uploads, GET/POST /songs, POST /process,
//                          GET /jobs/{id}, GET /jobs/latest, GET /jobs/{id}/video, GET /public-url, GET /qr.svg
// MOCK (frontend/demo/mock, from the UI brief): festival, sets, moments, edits, style profiles,
//                          fan rewards and notifications. The brief's /api/... routes do not exist yet.
// SIMULATED: publish and send-to-artist never leave this page.
//
// Every mock result carries source: "mock" so screens can label it.

const MOCK = '/static/demo/mock/';
export const MEDIA = '/static/demo/';

async function getJSON(url, opts) {
  const r = await fetch(url, opts);
  let body = null;
  try { body = await r.json(); } catch (_) { /* not JSON */ }
  if (!r.ok) {
    const msg = body && typeof body.detail === 'string' ? body.detail : `Eroare ${r.status}`;
    const err = new Error(msg); err.status = r.status; throw err;
  }
  return body;
}

const cache = new Map();
async function mock(file) {
  if (!cache.has(file)) cache.set(file, getJSON(MOCK + file));
  const data = await cache.get(file);
  return {...structuredClone(data), source: 'mock'};
}
const media = path => path ? MEDIA + path.replace(/^\/+/, '') : null;

// ---------------------------------------------------------------- organizer (mock)
export async function getFestival() { return mock('festival.json'); }

export async function getSet(setId) {
  if (setId !== 'bp26-d5-don-toliver') return null;      // demo has one full set
  const s = await mock('set_don_toliver.json');
  s.moments = s.moments.map(m => ({...m, thumb_url: media(m.thumb_url)}));
  return s;
}

export async function getMoment(momentId) {
  if (momentId !== 'gemstone') return null;
  const m = await mock('moment_gemstone.json');
  m.clips = m.clips.map(c => ({...c, thumb_url: media(c.thumb_url)}));
  return m;
}

export async function getEdit(editId) {
  if (editId !== 'demo-ai-v1') return null;
  const e = await mock('edit_sample.json');
  e.video_url = media(e.video_url);
  return e;
}

export async function getStyle(artistId) {
  return artistId === 'don-toliver' ? mock('style_profile_don_toliver.json') : null;
}

// Simulations: nothing is published or sent anywhere.
const pause = ms => new Promise(r => setTimeout(r, ms));
export async function publishEdit(editId, {platforms, caption, schedule}) {
  await pause(700);
  return {status: schedule ? 'scheduled' : 'posted', at: schedule ? '2026-07-13T12:00:00+03:00' : null,
          platforms, caption, simulated: true};
}
export async function sendToArtist(editId, {include, message}) {
  await pause(700);
  return {status: 'sent', include, message, simulated: true};
}

// ---------------------------------------------------------------- fan (mock)
export async function getRewards() { return mock('fan_profile.json'); }

export function getNotifications() {
  return {source: 'mock', items: [
    {text: 'Montajul tău cu Gemstone e gata.', when: 'acum 2 min'},
    {text: '@beachplease a postat un montaj cu unghiul tău. +200 puncte.', when: 'acum 1 h'},
    {text: 'Clipul de la E85 se procesează.', when: 'acum 3 h'},
  ]};
}

// ---------------------------------------------------------------- real backend
export function uploadClip(file, onProgress) {
  // XHR for upload progress; resolves {file, bytes} or rejects with {message, retry}
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest(), form = new FormData();
    form.append('file', file, file.name);
    xhr.open('POST', '/upload');
    xhr.timeout = 10 * 60 * 1000;
    xhr.upload.onprogress = e => { if (e.lengthComputable) onProgress(e.loaded / e.total); };
    xhr.onload = () => {
      let body = null; try { body = JSON.parse(xhr.responseText); } catch (_) {}
      if (xhr.status === 201) return resolve(body);
      reject({message: (body && body.detail) || `eroare ${xhr.status}`, retry: xhr.status >= 500});
    };
    xhr.onerror = () => reject({message: 'fără conexiune', retry: true});
    xhr.ontimeout = () => reject({message: 'a durat prea mult', retry: true});
    xhr.send(form);
  });
}

export const listUploads = () => getJSON('/uploads');
export const listSongs = () => getJSON('/songs');
export function uploadSong(file) {
  const form = new FormData(); form.append('file', file, file.name);
  return getJSON('/songs', {method: 'POST', body: form});
}
export const startMontage = (clips, song) => getJSON('/process', {
  method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({clips, song: song || null})});
export const getJob = id => getJSON('/jobs/' + encodeURIComponent(id));
export async function getLatestJob() {
  try { return await getJSON('/jobs/latest'); } catch (e) { if (e.status === 404) return null; throw e; }
}
export const getPublicUrl = () => getJSON('/public-url').then(r => r.url).catch(() => null);

// Clips this phone uploaded (kept locally so "Clipurile mele" survives a reload).
const MINE_KEY = 'crowdcut.mine';
export function myUploads() {
  try { return JSON.parse(localStorage.getItem(MINE_KEY)) || []; } catch (_) { return []; }
}
export function rememberUpload(entry) {
  const list = myUploads().filter(u => u.file !== entry.file);
  list.unshift(entry);
  localStorage.setItem(MINE_KEY, JSON.stringify(list.slice(0, 30)));
}
