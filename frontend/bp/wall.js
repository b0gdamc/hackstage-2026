// Peretele de clipuri din spatele titlului CrowdCut: filmări reale de fani (APT, Ye) care curg spre dreapta.
// 3 benzi video (8 clipuri alăturate fiecare, regizor/data/wall), desenate în canvas: 3 decodări, oricâte rânduri.
const SRC = [1, 2, 3].map(i => `/regizor/wall/strip${i}.mp4`);
const TILES = 8, GAP = 10, SPEED = [34, 22, 46, 28]; // px/s, diferit pe rânduri

export function mountWall(host) {
  if (!host || host.dataset.wall) return;
  host.dataset.wall = '1';
  const cv = document.createElement('canvas');
  cv.className = 'wall';
  cv.setAttribute('aria-hidden', 'true');
  host.prepend(cv);
  const ctx = cv.getContext('2d');
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const vids = SRC.map(src => {
    const v = document.createElement('video');
    Object.assign(v, { src, muted: true, loop: true, playsInline: true, preload: 'auto' });
    return v;
  });
  let W = 0, H = 0, dpr = 1, rowH = 0, raf = 0, last = 0, on = false;
  const off = [0, 400, 150, 650, 300, 520];

  const size = () => {
    dpr = Math.min(devicePixelRatio || 1, 1.5);
    W = cv.clientWidth; H = cv.clientHeight;
    cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr);
    rowH = Math.max(150, Math.min(240, H / 3.4));
  };
  const frame = t => {
    const dt = last ? Math.min(0.1, (t - last) / 1000) : 0;
    last = t;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, W, H);
    const tw = rowH * 9 / 16, period = TILES * (tw + GAP);
    const rows = Math.ceil(H / (rowH + GAP)) + 1;
    for (let r = 0; r < rows; r++) {
      const v = vids[r % 3];
      if (v.readyState < 2) continue;
      const sw = v.videoWidth / TILES, sh = v.videoHeight;
      if (!still) off[r % off.length] += SPEED[r % SPEED.length] * dt;
      const y = r * (rowH + GAP) - rowH * 0.35;
      let x = (off[r % off.length] % period) - period;
      for (let k = 0; x < W; k++, x += tw + GAP) {
        if (x + tw < 0) continue;
        const i = (k + r * 3) % TILES;
        ctx.save();
        ctx.beginPath(); ctx.roundRect(x, y, tw, rowH, 14); ctx.clip();
        ctx.drawImage(v, i * sw, 0, sw, sh, x, y, tw, rowH);
        ctx.restore();
      }
    }
    if (on) raf = requestAnimationFrame(frame);
  };
  const start = () => {
    if (on) return;
    on = true; last = 0; size();
    vids.forEach(v => v.play().catch(() => {}));
    raf = requestAnimationFrame(frame);
  };
  const stop = () => { on = false; cancelAnimationFrame(raf); vids.forEach(v => v.pause()); };
  new IntersectionObserver(([e]) => (e.isIntersecting ? start() : stop())).observe(host);
  new ResizeObserver(() => on && size()).observe(cv);
  document.addEventListener('visibilitychange', () => (document.hidden ? stop() : host.offsetParent && start()));
}
