"""Record the CrowdCut demo shots from the live page (http://localhost:8000/bp) with Playwright.

One browser context per shot -> one .webm per shot in ./raw/<name>.webm (1920x1080).
A fake cursor follows the mouse so viewers see what is clicked.
Usage: python record.py [shot ...]
"""
import shutil
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = "http://localhost:8000/bp"
HERE = Path(__file__).resolve().parent
OUT = HERE / "raw"
CLIPS = HERE / "clips"
W, H = 1920, 1080

CURSOR_JS = """
(() => {
  const add = () => {
    if (document.getElementById('__cur')) return;
    const c = document.createElement('div'); c.id = '__cur';
    c.style.cssText = 'position:fixed;left:0;top:0;width:26px;height:26px;margin:-13px 0 0 -13px;border-radius:50%;'
      + 'background:rgba(255,255,255,.95);box-shadow:0 0 0 3px rgba(29,242,29,.9),0 6px 18px rgba(0,0,0,.6);'
      + 'z-index:2147483647;pointer-events:none;transition:transform .12s;transform:translate(-100px,-100px)';
    document.documentElement.appendChild(c);
    let x = -100, y = -100, s = 1;
    const put = () => c.style.transform = `translate(${x}px,${y}px) scale(${s})`;
    addEventListener('mousemove', e => { x = e.clientX; y = e.clientY; put(); }, true);
    addEventListener('mousedown', () => { s = .7; put(); }, true);
    addEventListener('mouseup', () => { s = 1; put(); }, true);
  };
  if (document.readyState === 'loading') addEventListener('DOMContentLoaded', add); else add();
  const st = document.createElement('style'); st.textContent = 'html::-webkit-scrollbar{display:none}html{scrollbar-width:none}';
  (document.head || document.documentElement).appendChild(st);
})();
"""


def glide(page, sel_or_xy, steps=28, click=False, pause=0.25):
    if isinstance(sel_or_xy, tuple):
        x, y = sel_or_xy
    else:
        loc = page.locator(sel_or_xy).first
        loc.scroll_into_view_if_needed()
        b = loc.bounding_box()
        x, y = b["x"] + b["width"] / 2, b["y"] + b["height"] / 2
    page.mouse.move(x, y, steps=steps)
    time.sleep(pause)
    if click:
        page.mouse.down(); time.sleep(0.08); page.mouse.up()
        time.sleep(0.15)


def scroll_to(page, y, ms=1100):
    page.evaluate("""([y, ms]) => new Promise(r => {
      const y0 = scrollY, t0 = performance.now();
      const ease = t => t < .5 ? 4*t*t*t : 1 - Math.pow(-2*t + 2, 3) / 2;
      const step = now => { const t = Math.min(1, (now - t0) / ms); scrollTo(0, y0 + (y - y0) * ease(t)); t < 1 ? requestAnimationFrame(step) : r(); };
      requestAnimationFrame(step); })""", [y, ms])


def scroll_el(page, sel, offset=-110, ms=1100):
    y = page.evaluate("([s,o]) => { const e = document.querySelector(s); return e ? e.getBoundingClientRect().top + scrollY + o : scrollY; }", [sel, offset])
    scroll_to(page, y, ms)


def play(page):
    page.evaluate("() => { const v = document.querySelector('#crowdcut-detail video, video'); if (v) { v.muted = true; v.play(); } }")


def shot_home(page):
    page.goto(BASE + "#acasa"); page.wait_for_load_state("load"); time.sleep(1.6)
    glide(page, (960, 620), steps=10)
    time.sleep(0.4)
    glide(page, ".nav a.cc-link", steps=34, click=True)
    time.sleep(2.6)
    scroll_to(page, 640, 1300); time.sleep(1.4)
    scroll_el(page, ".moment", -160, 1300); time.sleep(0.8)
    glide(page, ".moment", steps=30)
    time.sleep(1.6)


def shot_upload(page):
    page.goto(BASE + "#crowdcut/urca"); page.wait_for_load_state("load"); time.sleep(1.4)
    scroll_el(page, "#drop", -140, 1000); time.sleep(0.4)
    glide(page, "#drop", steps=26)
    time.sleep(0.3)
    page.set_input_files("#file", [str(CLIPS / "p1_front.mp4"), str(CLIPS / "p3_noisy.mp4")])
    time.sleep(1.0)
    glide(page, "#handle", steps=22, click=True)
    page.keyboard.type("@ana.in.primul.rand", delay=55)
    time.sleep(0.3)
    glide(page, "#consent", steps=22, click=True)
    time.sleep(0.5)
    glide(page, "#send", steps=22, click=True)
    page.wait_for_selector("#doneTitle", state="visible", timeout=60000)
    time.sleep(0.4)
    scroll_el(page, "#doneTitle", -260, 900)
    time.sleep(2.4)


def shot_moment(page):
    page.goto(BASE + "#crowdcut/apt"); page.wait_for_load_state("load"); time.sleep(0.6)
    page.evaluate("() => { const v = document.querySelector('video'); if (v) { v.muted = true; v.currentTime = 6; v.play(); } }")
    time.sleep(1.2)
    glide(page, (1300, 330), steps=30)
    time.sleep(5.0)
    glide(page, "#dTabs button:has-text('Montaj multi-unghi')", steps=24, click=True)
    play(page); time.sleep(3.2)
    glide(page, "#dTabs button:has-text('Pentru artist')", steps=18, click=True)
    play(page); time.sleep(2.6)
    glide(page, "#dTabs button:has-text('Postare')", steps=18, click=True)
    play(page); time.sleep(1.6)
    scroll_el(page, "#btnPost", -520, 1300); time.sleep(1.8)
    glide(page, "#btnSend", steps=26, click=True)
    time.sleep(3.2)
    page.keyboard.press("Escape"); time.sleep(0.6)
    glide(page, "#btnPost", steps=26, click=True)
    time.sleep(3.4)


def shot_org(page):
    page.goto(BASE + "#crowdcut/organizator"); page.wait_for_load_state("load"); time.sleep(1.6)
    scroll_to(page, 520, 1200); time.sleep(0.6)
    for x in (700, 980, 1240, 1300):
        glide(page, (x, 700), steps=14, pause=0.15)
    time.sleep(0.4)
    glide(page, "button.day >> nth=2", steps=24, click=True)
    time.sleep(2.2)
    glide(page, "text=Bruno Mars × ROSÉ >> nth=0", steps=26, click=True)
    time.sleep(1.2)
    play(page); time.sleep(1.6)
    page.mouse.wheel(0, 380); time.sleep(2.4)


GFX = (HERE / "gfx" / "gfx.html").as_uri()
T0 = {}


def gfx(scene, dur):
    def run(page):
        page.goto(GFX + "?scene=" + scene); page.wait_for_load_state("load")
        page.evaluate("document.fonts.ready.then(() => 1)"); time.sleep(0.8)
        T0[scene] = time.time()
        page.evaluate("go()"); time.sleep(dur)
    return run


SHOTS = {"g_intro": gfx("intro", 6.6), "g_sync": gfx("sync", 5.6), "g_outro": gfx("outro", 7.2), "home": shot_home, "upload": shot_upload, "moment": shot_moment, "org": shot_org}


def main():
    names = sys.argv[1:] or [k for k in SHOTS if not k.startswith('g_')]
    OUT.mkdir(exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", args=["--autoplay-policy=no-user-gesture-required"])
        for name in names:
            tmp = OUT / ("_" + name)
            shutil.rmtree(tmp, ignore_errors=True)
            ctx = browser.new_context(viewport={"width": W, "height": H}, device_scale_factor=1,
                                      record_video_dir=str(tmp), record_video_size={"width": W, "height": H})
            ctx.add_init_script(CURSOR_JS)
            page = ctx.new_page()
            t0 = time.time()
            T0.clear()
            try:
                SHOTS[name](page)
            except Exception as e:  # keep the partial recording for inspection
                print(f"{name}: FAILED {e}", flush=True)
            finally:
                ctx.close()
            vid = next(tmp.glob("*.webm"))
            dst = OUT / f"{name}.webm"
            dst.unlink(missing_ok=True)
            vid.rename(dst)
            shutil.rmtree(tmp, ignore_errors=True)
            off = f" go@{list(T0.values())[0] - t0:.2f}s" if T0 else ""
            print(f"{name}: {dst} ({time.time() - t0:.1f}s){off}", flush=True)
        browser.close()


if __name__ == "__main__":
    main()
