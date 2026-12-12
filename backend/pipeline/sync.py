"""Align clips of the same song on one timeline, using their audio.

Method: multi-band spectral flux. Each clip becomes a log-mel spectrogram
with 16 bands; per band we keep only the rises in energy (onsets). Each band
is cross-correlated against the reference clip with FFT and the bands are
summed. Keeping bands separate keeps the melody's identity; a single summed
onset envelope was too periodic (drums) and found wrong lags in testing.

The correlation at each lag is divided by the overlap length, so a big
overlap does not win by itself. Parabolic interpolation around the peak
gives sub-frame precision.

Run:  python -m pipeline.sync clip1.mp4 clip2.mp4 ...
"""
from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass

import librosa
import numpy as np
from scipy import signal

from .audio import SR, extract_audio

HOP = 128  # feature frame = HOP / SR seconds (about 11.6 ms at 11025 Hz)
N_BANDS = 16
MIN_OVERLAP_S = 3.0  # ignore alignments where the clips share less than this


@dataclass
class SyncedClip:
    file: str
    start_s: float      # where the clip starts on the shared timeline
    duration_s: float
    confidence: float   # correlation peak in std-devs above the mean; below ~5 is suspect


def flux_features(y: np.ndarray, sr: int = SR) -> np.ndarray:
    """(N_BANDS, frames) array of per-band onset strength, z-scored per band."""
    mel = librosa.feature.melspectrogram(
        y=y, sr=sr, n_fft=1024, hop_length=HOP, n_mels=N_BANDS, fmin=60, fmax=5000
    )
    log = np.log1p(mel * 100)
    flux = np.maximum(0, np.diff(log, axis=1, prepend=log[:, :1]))
    flux -= flux.mean(axis=1, keepdims=True)
    return flux / (flux.std(axis=1, keepdims=True) + 1e-9)


def offset_seconds(ref: np.ndarray, x: np.ndarray, sr: int = SR) -> tuple[float, float]:
    """Time in the reference where clip `x` starts, and a confidence score."""
    n_ref, n_x = ref.shape[1], x.shape[1]
    corr = signal.fftconvolve(ref, x[:, ::-1], axes=1).sum(axis=0)
    lags = signal.correlation_lags(n_ref, n_x, mode="full")
    overlap = np.minimum.reduce([lags + n_x, n_ref - lags, np.full_like(lags, min(n_ref, n_x))])
    corr = corr / np.maximum(overlap, 1)
    min_frames = min(MIN_OVERLAP_S * sr / HOP, 0.5 * min(n_ref, n_x))
    corr[overlap < min_frames] = 0.0
    i = int(np.argmax(corr))
    frac = 0.0
    if 0 < i < len(corr) - 1:  # parabolic peak interpolation
        a, b, c = corr[i - 1], corr[i], corr[i + 1]
        denom = a - 2 * b + c
        if denom != 0:
            frac = 0.5 * (a - c) / denom
    confidence = float((corr[i] - corr.mean()) / (corr.std() or 1.0))
    return (lags[i] + frac) * HOP / sr, confidence


def sync_clips(paths: list[str]) -> list[SyncedClip]:
    if not paths:
        return []
    audios = [extract_audio(p) for p in paths]
    envs = [flux_features(a) for a in audios]
    durations = [len(a) / SR for a in audios]
    ref = int(np.argmax(durations))  # longest clip is the reference

    starts, confs = [], []
    for k, env in enumerate(envs):
        if k == ref:
            starts.append(0.0)
            confs.append(float("inf"))
            continue
        s, c = offset_seconds(envs[ref], env)
        starts.append(s)
        confs.append(c)

    base = min(starts)  # shift so the earliest clip starts at 0
    return [
        SyncedClip(
            file=p,
            start_s=round(s - base, 4),
            duration_s=round(d, 4),
            confidence=round(c, 2) if np.isfinite(c) else 99.0,
        )
        for p, s, d, c in zip(paths, starts, durations, confs)
    ]


def timeline_length(clips: list[SyncedClip]) -> float:
    return max((c.start_s + c.duration_s for c in clips), default=0.0)


if __name__ == "__main__":
    result = sync_clips(sys.argv[1:])
    print(json.dumps(
        {"clips": [asdict(c) | {"file": os.path.basename(c.file)} for c in result],
         "timeline_s": round(timeline_length(result), 3)},
        indent=2,
    ))
