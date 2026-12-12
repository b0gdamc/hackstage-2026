"""Visual quality per clip: sharpness and camera shake, sampled a few times per second.

- sharpness: variance of the Laplacian (high = crisp edges, low = blur or darkness)
- shake: global shift between consecutive sampled frames, from phase correlation,
  as a fraction of frame width (high = shaky hand or fast pan)

Frames are decoded once per clip by ffmpeg at low resolution (fast, and ffmpeg
applies phone rotation metadata for us).
"""
from __future__ import annotations

import subprocess
from dataclasses import dataclass

import cv2
import numpy as np

from .audio import MediaError, find_bin

SAMPLE_FPS = 6
SAMPLE_WIDTH = 320


@dataclass
class ClipFrames:
    file: str
    times: np.ndarray      # seconds from clip start, one per sampled frame
    sharpness: np.ndarray  # log1p(Laplacian variance)
    shake: np.ndarray      # shift / width between this frame and the previous one
    thumbs: list           # grayscale frames (kept for the AI stage)


def _parse_pgm_stream(data: bytes) -> list[np.ndarray]:
    frames, i, n = [], 0, len(data)
    while i < n:
        # header: "P5" whitespace width whitespace height whitespace maxval single-whitespace
        fields, j = [], i
        while len(fields) < 4:
            while j < n and data[j:j + 1].isspace():
                j += 1
            k = j
            while k < n and not data[k:k + 1].isspace():
                k += 1
            if k == j:
                return frames
            fields.append(data[j:k])
            j = k
        if fields[0] != b"P5":
            raise MediaError("unexpected frame format from ffmpeg")
        w, h = int(fields[1]), int(fields[2])
        j += 1
        if j + w * h > n:
            break
        frames.append(np.frombuffer(data, np.uint8, w * h, j).reshape(h, w))
        i = j + w * h
    return frames


def read_frames(path: str, fps: int = SAMPLE_FPS, width: int = SAMPLE_WIDTH) -> list[np.ndarray]:
    cmd = [find_bin("ffmpeg"), "-v", "error", "-i", path, "-an",
           "-vf", f"fps={fps},scale={width}:-2,format=gray",
           "-f", "image2pipe", "-vcodec", "pgm", "-"]
    p = subprocess.run(cmd, capture_output=True)
    if p.returncode != 0:
        raise MediaError(f"cannot decode video of {path}: {p.stderr.decode(errors='replace')[-200:]}")
    frames = _parse_pgm_stream(p.stdout)
    if not frames:
        raise MediaError(f"no video frames in {path}")
    return frames


def _shift(a: np.ndarray, b: np.ndarray, win: np.ndarray) -> float:
    (dx, dy), _ = cv2.phaseCorrelate(a, b, win)
    return float(np.hypot(dx, dy)) / a.shape[1]


def analyze_clip(path: str, fps: int = SAMPLE_FPS) -> ClipFrames:
    frames = read_frames(path, fps)
    sharp = np.array([np.log1p(cv2.Laplacian(f, cv2.CV_64F).var()) for f in frames])
    floats = [f.astype(np.float32) for f in frames]
    win = cv2.createHanningWindow(floats[0].shape[::-1], cv2.CV_32F)
    shake = np.zeros(len(frames))
    for k in range(1, len(frames)):
        if floats[k].shape == floats[k - 1].shape:
            shake[k] = _shift(floats[k - 1], floats[k], win)
    if len(frames) > 1:
        shake[0] = shake[1]
    times = (np.arange(len(frames)) + 0.5) / fps
    return ClipFrames(path, times, sharp, shake, frames)


def window_metrics(cf: ClipFrames, t0: float, t1: float, min_half_span: float = 0.25) -> dict:
    """Mean sharpness and shake of the clip between local times t0 and t1."""
    mid, half = (t0 + t1) / 2, max((t1 - t0) / 2, min_half_span)
    m = (cf.times >= mid - half) & (cf.times <= mid + half)
    if not m.any():
        m = np.zeros(len(cf.times), bool)
        m[int(np.argmin(np.abs(cf.times - mid)))] = True
    return {"sharpness": float(cf.sharpness[m].mean()), "shake": float(cf.shake[m].mean())}


def _robust_unit(values: np.ndarray) -> np.ndarray:
    """Map values to 0..1 using the 5th..95th percentile range; flat input gives 0.5."""
    lo, hi = np.percentile(values, [5, 95])
    if hi - lo < 1e-9:
        return np.full_like(values, 0.5, dtype=float)
    return np.clip((values - lo) / (hi - lo), 0.0, 1.0)


WEIGHTS = {"sharpness": 0.5, "stability": 0.5}


def combine(raw: list[dict], weights: dict = WEIGHTS) -> list[dict]:
    """Add normalized sharpness/stability and a total score (0..1) to each raw metric dict."""
    if not raw:
        return raw
    sharp = _robust_unit(np.array([r["sharpness"] for r in raw]))
    # shake: compare on a log scale so tiny jitters do not dominate
    stab = 1.0 - _robust_unit(np.log(np.array([r["shake"] for r in raw]) + 1e-3))
    total = sum(weights.values())
    for r, s, st in zip(raw, sharp, stab):
        r["sharpness_n"] = round(float(s), 3)
        r["stability_n"] = round(float(st), 3)
        r["score"] = round(float((weights["sharpness"] * s + weights["stability"] * st) / total), 3)
    return raw
