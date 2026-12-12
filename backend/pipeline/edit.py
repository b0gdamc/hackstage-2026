"""Edit decisions: cut the shared timeline into windows and pick one angle per window.

Windows follow the song's bars when the official song is known (cuts land on the
beat), else a fixed 2 s grid. Every clip start/end is also a boundary, so each
window is either fully covered by a clip or not at all.

The pick is a small dynamic program: maximize sum(score * window length) minus a
penalty per switch, so the edit only cuts when another angle is clearly better
for a while. Windows nobody filmed are gaps: they are skipped in the montage.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

WINDOW_S = 2.0
FRAME_RATE = 30             # must match render.FPS: edges sit on output frames
SNAP_S = 0.35               # drop beat/grid edges this close to a clip edge
SWITCH_PENALTY = 0.6        # score-seconds an angle change must win back


@dataclass
class Window:
    t0: float
    t1: float
    candidates: dict = field(default_factory=dict)   # file -> metrics dict (with "score")
    chosen: str | None = None

    @property
    def length(self) -> float:
        return self.t1 - self.t0


def beat_grid(song_y: np.ndarray, sr: int, lo: float, hi: float) -> list[float] | None:
    """Bar boundaries (every 4 or 2 beats, about 1.5-3.5 s) between lo and hi, or None."""
    try:
        import librosa
        tempo, beats = librosa.beat.beat_track(y=song_y, sr=sr, units="time")
        tempo = float(np.atleast_1d(tempo)[0])
    except Exception:
        return None
    if not 60 <= tempo <= 200 or len(beats) < 8:
        return None
    period = 60.0 / tempo
    step = 4 if 4 * period <= 3.5 else 2
    marks = [float(b) for b in beats[::step] if lo < b < hi]
    return marks


def _frame(t: float, how=round) -> float:
    """Snap t to the output frame grid; how = round, math.ceil or math.floor."""
    x = t * FRAME_RATE
    if abs(x - round(x)) < 1e-6:      # already on a frame: avoid float ceil/floor jumps
        x = round(x)
    return how(x) / FRAME_RATE


def make_windows(placed: list, lo: float, hi: float, grid: list[float] | None = None,
                 window_s: float = WINDOW_S) -> list[Window]:
    """placed: objects with .file, .start_s, .duration_s on the timeline.

    All edges sit on the output frame grid. Clip edges are rounded inward (start up,
    end down) so a clip always covers the windows it is a candidate for. Grid edges
    closer than SNAP_S to a clip edge are dropped, so no sliver windows appear.
    """
    lo, hi = _frame(lo, math.ceil), _frame(hi, math.floor)
    if grid is None:
        grid = list(np.arange(lo + window_s, hi - window_s / 2, window_s))
    spans = {c.file: (_frame(c.start_s, math.ceil), _frame(c.start_s + c.duration_s, math.floor))
             for c in placed}
    clip_edges = {e for a, b in spans.values() for e in (a, b) if lo < e < hi}
    grid_edges = {_frame(g) for g in grid if lo < g < hi}
    grid_edges = {g for g in grid_edges
                  if all(abs(g - e) >= SNAP_S for e in clip_edges | {lo, hi})}
    edges = sorted({lo, hi} | clip_edges | grid_edges)
    windows = []
    for a, b in zip(edges, edges[1:]):
        if b - a < 0.5 / FRAME_RATE:
            continue
        w = Window(round(a, 4), round(b, 4))
        for f, (s0, s1) in spans.items():
            if s0 <= a + 1e-6 and s1 >= b - 1e-6:
                w.candidates[f] = {}
        windows.append(w)
    return windows


def choose_angles(windows: list[Window], switch_penalty: float = SWITCH_PENALTY) -> None:
    """Fill w.chosen for every window that has candidates (Viterbi over candidate clips)."""
    i = 0
    while i < len(windows):
        if not windows[i].candidates:
            i += 1
            continue
        j = i
        while j < len(windows) and windows[j].candidates:
            j += 1
        _viterbi(windows[i:j], switch_penalty)   # one run of covered windows
        i = j


def _viterbi(run: list[Window], penalty: float) -> None:
    best = {f: m["score"] * run[0].length for f, m in run[0].candidates.items()}
    back: list[dict] = [{}]
    for w in run[1:]:
        new, ptr = {}, {}
        for f, m in w.candidates.items():
            gain = m["score"] * w.length
            options = [(v - (0 if g == f else penalty), g) for g, v in best.items()]
            v, g = max(options)
            new[f], ptr[f] = v + gain, g
        best = new
        back.append(ptr)
    f = max(best, key=best.get)
    for k in range(len(run) - 1, -1, -1):
        run[k].chosen = f
        if k:
            f = back[k][f]


def segments(windows: list[Window], starts: dict) -> list[dict]:
    """Merge consecutive windows with the same clip into segments with source times."""
    segs: list[dict] = []
    for w in windows:
        if w.chosen is None:
            continue
        last = segs[-1] if segs else None
        if last and last["file"] == w.chosen and abs(last["t1"] - w.t0) < 1e-6:
            last["t1"] = w.t1
        else:
            segs.append({"file": w.chosen, "t0": w.t0, "t1": w.t1})
    for s in segs:
        s["src_t0"] = round(s["t0"] - starts[s["file"]], 4)
        s["src_t1"] = round(s["t1"] - starts[s["file"]], 4)
    return segs
