"""Whole pipeline: clips in, vertical montage + explanation out.

This is the integration point for the web app (POST /process):

    from pipeline.run import run_pipeline, PipelineError
    result = run_pipeline(paths, song="song.wav", out_dir="renders/job1",
                          progress=lambda stage, frac: ...)

`progress(stage, frac)` is called with stage in
    "sync", "analyze", "vision", "choose", "render", "done"
and frac in 0..1 (overall), so the page can show a live status.

The returned dict (also written to out_dir/result.json) is:
{
  "output": "<abs path to crowdcut.mp4>",
  "duration_s": 21.3,
  "reference": "song" | "<anchor clip>",
  "grid": "beats" | "fixed",
  "clips":    [{file, status, start_s, duration_s, score, message, used_s}],
  "windows":  [{t0, t1, chosen, scores: {file: {score, sharpness_n, stability_n, sharpness, shake,
                                               artist?, public?, cadru?, motiv?, score_cv?}}}],
  "ai":       {used, windows, calls, cached}   # AI vision notes (pipeline/vision.py)
  "segments": [{file, t0, t1, src_t0, src_t1}],
  "warnings": [...],
  "timings":  {sync, analyze, choose, render, total}   # seconds
}
Times t0/t1 are on the shared timeline (song time when the song is given).
Windows with chosen = null are moments nobody filmed; they are skipped.
"""
from __future__ import annotations

import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict

from . import edit, score, vision
from .audio import SR, MediaError, extract_audio
from .render import render
from .sync import sync_clips


class PipelineError(RuntimeError):
    """Nothing usable to render; the message (Romanian) is shown to the user as is."""


def _noop(stage: str, frac: float) -> None:
    pass


def warmup() -> None:
    """Compile librosa's numba code (about 4 s cold) so the first real job is fast."""
    import numpy as np
    edit.beat_grid(np.random.default_rng(0).standard_normal(SR * 10).astype("float32") * 0.1, SR, 0, 10)


def run_pipeline(clip_paths: list[str], song: str | None = None, out_dir: str = "renders/job",
                 progress=_noop, switch_penalty: float = edit.SWITCH_PENALTY) -> dict:
    t_start = time.perf_counter()
    timings: dict[str, float] = {}

    def lap(name: str, since: float) -> float:
        now = time.perf_counter()
        timings[name] = round(now - since, 2)
        return now

    if len(set(clip_paths)) != len(clip_paths):
        raise PipelineError("Același clip a fost ales de două ori.")
    by_name = {p: p for p in clip_paths}   # sync keys clips by the path it was given

    # 1. sync
    progress("sync", 0.0)
    sync = sync_clips(clip_paths, song=song)
    warnings = list(sync.warnings)
    placed = sync.placed
    if not placed:
        if all(c.status == "error" for c in sync.clips):
            raise PipelineError("Niciun fișier nu a putut fi citit ca video.")
        if song:
            raise PipelineError("Niciun clip nu se potrivește cu piesa. Verifică dacă în filmări se aude piesa.")
        raise PipelineError("Niciun clip nu a putut fi aliniat. Verifică dacă clipurile au sunet și sunt din aceeași piesă.")
    t = lap("sync", t_start)

    # 2. analyze video of placed clips (ffmpeg decodes run in parallel)
    progress("analyze", 0.25)
    frames: dict[str, score.ClipFrames] = {}
    with ThreadPoolExecutor(max_workers=min(4, len(placed))) as pool:
        futures = {c.file: pool.submit(score.analyze_clip, by_name[c.file]) for c in placed}
        for f, fut in futures.items():
            try:
                frames[f] = fut.result()
            except MediaError as e:
                warnings.append(f"{f}: imaginea nu poate fi citită, clipul a fost sărit.")
    usable = [c for c in placed if c.file in frames]
    if not usable:
        raise PipelineError("Clipurile aliniate nu au o imagine care să poată fi citită.")
    t = lap("analyze", t)

    # 3. windows + scores + choice
    progress("choose", 0.55)
    lo = min(c.start_s for c in usable)
    hi = max(c.start_s + c.duration_s for c in usable)
    grid, grid_kind = None, "fixed"
    if song:
        lo, hi = max(lo, 0.0), min(hi, sync.timeline_s)   # song audio exists only inside the song
        grid = edit.beat_grid(extract_audio(song, SR), SR, lo, hi)
        grid_kind = "beats" if grid else "fixed"
    if hi - lo < 0.5:
        raise PipelineError("Clipurile se suprapun cu piesa mai puțin de o jumătate de secundă.")
    windows = edit.make_windows(usable, lo, hi, grid)
    starts = {c.file: c.start_s for c in usable}
    raw = []
    for w in windows:
        for f in w.candidates:
            m = score.window_metrics(frames[f], w.t0 - starts[f], w.t1 - starts[f])
            w.candidates[f] = m
            raw.append(m)
    score.combine(raw)
    progress("vision", 0.6)
    ai = vision.score_windows(windows, by_name, starts, warnings)
    edit.choose_angles(windows, switch_penalty)
    segs = edit.segments(windows, starts)
    t = lap("choose", t)

    # 4. render
    progress("render", 0.65)
    out_path = os.path.abspath(os.path.join(out_dir, "crowdcut.mp4"))
    render(segs, by_name, out_path, song=song)
    t = lap("render", t)
    timings["total"] = round(time.perf_counter() - t_start, 2)

    used = {}
    for s in segs:
        used[s["file"]] = used.get(s["file"], 0.0) + s["t1"] - s["t0"]
    clips = [{**asdict(c), "used_s": round(used.get(c.file, 0.0), 2)} for c in sync.clips]
    result = {
        "output": out_path,
        "duration_s": round(sum(s["t1"] - s["t0"] for s in segs), 2),
        "reference": sync.reference,
        "grid": grid_kind,
        "clips": clips,
        "windows": [{"t0": w.t0, "t1": w.t1, "chosen": w.chosen,
                     "scores": {f: {k: round(v, 4) if isinstance(v, float) else v for k, v in m.items()}
                                for f, m in w.candidates.items()}}
                    for w in windows],
        "segments": segs,
        "warnings": warnings,
        "ai": ai,
        "timings": timings,
    }
    with open(os.path.join(out_dir, "result.json"), "w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=2)
    progress("done", 1.0)
    return result


def main() -> None:
    import argparse
    ap = argparse.ArgumentParser(description="CrowdCut: clips -> vertical montage")
    ap.add_argument("clips", nargs="+")
    ap.add_argument("--song")
    ap.add_argument("--out", default="renders/cli")
    a = ap.parse_args()
    r = run_pipeline(a.clips, song=a.song, out_dir=a.out,
                     progress=lambda s, f: print(f"[{f:4.0%}] {s}", flush=True))
    print(json.dumps({k: r[k] for k in ("output", "duration_s", "grid", "segments", "warnings", "timings")},
                     indent=2))


if __name__ == "__main__":
    main()
