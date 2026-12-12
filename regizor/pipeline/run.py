"""Pipeline-ul complet pentru un eveniment: clipuri -> sincronizare -> note -> unghiuri -> montaj 9:16.

Rulare:  .venv/Scripts/python -m pipeline.run data/events/test [t_start t_end]
         (opțional: montează doar intervalul dat, în secunde pe linia de timp comună, ex. vârful unei piese)
Rezultat: <eveniment>/out/montaj.mp4 și <eveniment>/out/raport.json (ce a ales AI-ul și de ce).
"""

from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from . import edit, render, vision
from .media import load_audio
from .sync import sync_clips
from .visual import analyze_clip, grab_frame


def run(event_dir: str | Path, log=print, span: tuple[float, float] | None = None) -> dict:
    ev = Path(event_dir)
    out = ev / "out"
    out.mkdir(parents=True, exist_ok=True)
    paths = {p.stem: p for p in sorted((ev / "raw").glob("*.mp4"))}
    timings: dict[str, float] = {}
    t = time.time()

    log(f"1/5 Sincronizez {len(paths)} clipuri după sunet...")
    sync = sync_clips(paths)
    timings["sincronizare"] = time.time() - t
    if len(sync.placed) < 1:
        raise RuntimeError("niciun clip sincronizat")
    for n, why in sync.rejected.items():
        log(f"    {n} respins: {why}")
    if span:  # păstrăm doar clipurile care acoperă cel puțin 2 s din interval
        keep = {n: p for n, p in sync.placed.items()
                if min(p.start + p.duration, span[1]) - max(p.start, span[0]) >= 2.0}
        log(f"    interval {span[0]:.0f}-{span[1]:.0f}s: {len(keep)} din {len(sync.placed)} clipuri îl acoperă")
        sync.placed = keep

    t = time.time()
    log("2/5 Analizez claritatea și tremurul fiecărui cadru...")
    with ThreadPoolExecutor(max_workers=4) as ex:
        frames = dict(zip(sync.placed, ex.map(analyze_clip, [paths[n] for n in sync.placed])))
    t_lo, t_hi = edit.covered_span(sync)
    if span:
        t_lo, t_hi = max(t_lo, span[0]), min(t_hi, span[1])
    ref = max(sync.placed, key=lambda n: sync.placed[n].duration)
    y = load_audio(paths[ref], 11025)
    beat, phase = edit.estimate_beat(y, 11025)
    phase += sync.placed[ref].start
    rms = np.sqrt(np.convolve(y**2, np.ones(1102) / 1102, mode="same"))

    def energy(a: float, b: float) -> float:
        s = sync.placed[ref].start
        i0, i1 = int(max(a - s, 0) * 11025), int(max(b - s, 0) * 11025)
        seg = rms[i0:min(i1, len(rms))]
        return float(seg.mean()) if len(seg) else 0.0

    wins = edit.make_windows(t_lo, t_hi, beat, phase, energy)
    for w in wins:
        for n, p in sync.placed.items():
            s = edit.visual_scores(w, n, p.start, frames[n])
            if s is not None:
                w.scores[n] = s
    timings["analiza_vizuala"] = time.time() - t
    log(f"    tempo ~{60 / beat:.0f} BPM, {len(wins)} ferestre de ~{wins[0].t1 - wins[0].t0:.1f}s")

    t = time.time()
    log("3/5 AI-ul notează unghiurile (artist, public, cadru)...")
    jobs: dict[str, list] = {}
    index: dict[str, list[int]] = {}
    for n, p in sync.placed.items():
        jobs[n], index[n] = [], []
        for w in wins:
            if n in w.scores:
                f = grab_frame(paths[n], (w.t0 + w.t1) / 2 - p.start)
                if f is not None:
                    jobs[n].append(f)
                    index[n].append(w.i)
    ai = vision.score_clips(jobs, out / "ai")
    for n, notes in ai.items():
        for wi, note in zip(index[n], notes):
            wins[wi].scores[n].update({k: note[k] for k in ("artist", "public", "cadru", "motiv", "ai")})
    for w in wins:  # ferestre fără cadru notat: note neutre
        for s in w.scores.values():
            s.setdefault("artist", 5), s.setdefault("public", 5), s.setdefault("cadru", 5)
            s.setdefault("motiv", ""), s.setdefault("ai", False)
    timings["ai"] = time.time() - t

    t = time.time()
    log("4/5 Aleg unghiurile...")
    edit.finalize_scores(wins)
    edit.choose_angles(wins)
    shot_list = edit.shots(wins)
    for sh in shot_list:
        log(f"    {sh['t0']:5.1f}-{sh['t1']:5.1f}s  {sh['clip']}  ({sh['de_ce']})")

    log("5/5 Randez montajul 9:16...")
    render.render_video(shot_list, sync, paths, out / "_video.mp4")
    audio, audio_segs = render.build_audio(t_lo, t_hi, sync, paths)
    render.write_wav(out / "_audio.wav", audio)
    render.mux(out / "_video.mp4", out / "_audio.wav", out / "montaj.mp4")
    (out / "_video.mp4").unlink()
    (out / "_audio.wav").unlink()
    timings["montaj"] = time.time() - t

    report = {
        "clipuri": {n: {"start": p.start, "durata": p.duration, "incredere_sync": p.confidence}
                    for n, p in sync.placed.items()},
        "respinse": sync.rejected,
        "tempo_bpm": round(60 / beat, 1),
        "interval": [round(t_lo, 3), round(t_hi, 3)],
        "ferestre": [{"i": w.i, "t0": round(w.t0, 3), "t1": round(w.t1, 3), "varf": w.peak, "ales": w.chosen,
                      "note": {k: {kk: vv for kk, vv in v.items() if kk not in ("sharp_raw",)}
                               for k, v in w.scores.items()}} for w in wins],
        "cadre": [{**sh, "t0": round(sh["t0"], 3), "t1": round(sh["t1"], 3)} for sh in shot_list],
        "sunet": audio_segs,
        "ai_activ": any(s.get("ai") for w in wins for s in w.scores.values()),
        "timpi_s": {k: round(v, 1) for k, v in timings.items()},
    }
    (out / "raport.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"Gata: {out / 'montaj.mp4'}  (total {sum(timings.values()):.1f}s)")
    return report


if __name__ == "__main__":
    a = sys.argv[1:]
    if "--ritm" in a:  # lent / mediu / rapid
        i = a.index("--ritm")
        edit.set_pace(a[i + 1])
        del a[i:i + 2]
    run(a[0] if a else "data/events/test", span=(float(a[1]), float(a[2])) if len(a) >= 3 else None)
