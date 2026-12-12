"""Place clips of the same song on one timeline, using their audio.

Two modes:
  * With the official song (recommended): every clip is matched against the
    song, so the timeline is song time. Clips do not need to overlap each
    other: one from the intro and one from the chorus both find their place.
  * Without it: clips are matched against each other and chained (a clip
    can be placed through another clip it overlaps). A clip that overlaps
    no other clip cannot be placed and is marked "unmatched".

Matching method: multi-band spectral flux. Each clip becomes a log-mel
spectrogram with 16 bands; per band we keep only the rises in energy
(onsets), z-scored. Each band is cross-correlated with FFT and the bands are
averaged. Keeping bands separate keeps the melody's identity; a single summed
onset envelope was too periodic (drums) and found wrong lags in testing.

The correlation at each lag is divided by the overlap length, so the score
is a correlation coefficient between 0 and 1 and a big overlap does not win
by itself. Parabolic interpolation around the peak gives sub-frame precision.

Every clip gets a status instead of crashing the whole run:
  ok         placed on the timeline
  unmatched  audio does not match (another song, or no overlap to chain)
  silent     audio track is silent
  no_audio   file has no audio track
  error      file cannot be read

Run:  python -m pipeline.sync [--song song.wav] clip1.mp4 clip2.mp4 ...
"""
from __future__ import annotations

import argparse
import json
import os
from dataclasses import asdict, dataclass, field

import librosa
import numpy as np
from scipy import signal

from .audio import SR, MediaError, NoAudioError, extract_audio

HOP = 128              # feature frame = HOP / SR seconds (about 11.6 ms at 11025 Hz)
N_BANDS = 16
MIN_OVERLAP_S = 3.0    # song mode: ignore alignments sharing less than this
MIN_SCORE = 0.40       # song mode, synthetic tests: right 0.79-0.88, other song 0.24
# Clip-to-clip matching is less reliable: in tests, short (3 s) overlaps of
# clips from different moments scored up to 0.69 at wrong lags. So the
# fallback is strict; a wrong placement is worse than "unmatched".
CHAIN_MIN_OVERLAP_S = 6.0
CHAIN_MIN_SCORE = 0.60
SILENCE_RMS = 1e-4


@dataclass
class SyncedClip:
    file: str
    status: str                     # ok | unmatched | silent | no_audio | error
    start_s: float | None = None    # where the clip starts on the timeline
    duration_s: float = 0.0
    score: float = 0.0              # match quality 0..1; ok clips are >= MIN_SCORE
    message: str = ""


@dataclass
class SyncResult:
    clips: list[SyncedClip]
    reference: str                  # "song" or the file name of the anchor clip
    timeline_s: float               # timeline length (song length in song mode)
    warnings: list[str] = field(default_factory=list)

    @property
    def placed(self) -> list[SyncedClip]:
        return [c for c in self.clips if c.status == "ok"]

    def to_dict(self) -> dict:
        return {
            "reference": self.reference,
            "timeline_s": self.timeline_s,
            "warnings": self.warnings,
            "clips": [asdict(c) for c in self.clips],
        }


def flux_features(y: np.ndarray, sr: int = SR) -> np.ndarray:
    """(N_BANDS, frames) array of per-band onset strength, z-scored per band."""
    mel = librosa.feature.melspectrogram(
        y=y, sr=sr, n_fft=1024, hop_length=HOP, n_mels=N_BANDS, fmin=60, fmax=5000
    )
    log = np.log1p(mel * 100)
    flux = np.maximum(0, np.diff(log, axis=1, prepend=log[:, :1]))
    flux -= flux.mean(axis=1, keepdims=True)
    return flux / (flux.std(axis=1, keepdims=True) + 1e-9)


def match(ref: np.ndarray, x: np.ndarray, sr: int = SR,
          min_overlap_s: float = MIN_OVERLAP_S, relax_short: bool = True) -> tuple[float, float]:
    """Where clip `x` starts in `ref` (seconds, may be negative) and the match score 0..1.

    relax_short: for a clip shorter than 2 * min_overlap_s, accept an overlap
    of half the clip (lets a 2 s clip match the song). Returns score 0 when
    no lag has enough overlap.
    """
    n_ref, n_x = ref.shape[1], x.shape[1]
    corr = signal.fftconvolve(ref, x[:, ::-1], axes=1).sum(axis=0) / N_BANDS
    lags = signal.correlation_lags(n_ref, n_x, mode="full")
    overlap = np.minimum.reduce([lags + n_x, n_ref - lags, np.full_like(lags, min(n_ref, n_x))])
    corr = corr / np.maximum(overlap, 1)
    min_frames = min_overlap_s * sr / HOP
    if relax_short:
        min_frames = min(min_frames, 0.5 * min(n_ref, n_x))
    corr[overlap < min_frames] = 0.0
    if not corr.any():
        return 0.0, 0.0
    i = int(np.argmax(corr))
    frac = 0.0
    if 0 < i < len(corr) - 1:  # parabolic peak interpolation
        a, b, c = corr[i - 1], corr[i], corr[i + 1]
        denom = a - 2 * b + c
        if denom != 0:
            frac = float(np.clip(0.5 * (a - c) / denom, -0.5, 0.5))
    # per-band z-scores come from whole clips, so a perfect match can read slightly above 1
    return float((lags[i] + frac) * HOP / sr), float(np.clip(corr[i], 0.0, 1.0))


def _load(path: str) -> tuple[SyncedClip, np.ndarray | None]:
    """Decode a clip; return its record and features (None if unusable)."""
    try:
        audio = extract_audio(path)
    except NoAudioError as e:
        return SyncedClip(path, "no_audio", message=str(e)), None
    except (MediaError, OSError) as e:
        return SyncedClip(path, "error", message=str(e)), None
    clip = SyncedClip(path, "unmatched", duration_s=round(len(audio) / SR, 4))
    if float(np.sqrt(np.mean(audio**2))) < SILENCE_RMS:
        clip.status, clip.message = "silent", "audio track is silent"
        return clip, None
    return clip, flux_features(audio)


def _sync_to_song(clips, feats, song_path: str, min_score: float) -> SyncResult:
    song_audio = extract_audio(song_path)
    song = flux_features(song_audio)
    song_len = round(len(song_audio) / SR, 4)
    for clip, f in zip(clips, feats):
        if f is None:
            continue
        start, score = match(song, f)
        clip.score = round(score, 3)
        if score >= min_score:
            clip.status, clip.start_s = "ok", round(start, 4)
        else:
            clip.message = f"does not match the song (score {score:.2f} < {min_score})"
    return SyncResult(clips, "song", song_len)


def _sync_chained(clips, feats, min_score: float) -> SyncResult:
    idx = [k for k, f in enumerate(feats) if f is not None]
    if not idx:
        return SyncResult(clips, "", 0.0, ["no clip has usable audio"])
    # pairwise offsets: off[a][b] = start of b in a's time
    off, score = {}, {}
    for i, a in enumerate(idx):
        for b in idx[i + 1:]:
            s, q = match(feats[a], feats[b], min_overlap_s=CHAIN_MIN_OVERLAP_S, relax_short=False)
            off[a, b], off[b, a] = s, -s
            score[a, b] = score[b, a] = q

    # anchor: the clip with the strongest total links (ties: longest)
    def strength(k):
        return sum(q for (a, _), q in score.items() if a == k and q >= min_score)

    anchor = max(idx, key=lambda k: (strength(k), clips[k].duration_s))
    start = {anchor: 0.0}
    best = {anchor: 1.0}
    while True:  # Prim: grow a maximum spanning tree over strong links
        cand = [(q, a, b) for (a, b), q in score.items()
                if a in start and b not in start and q >= min_score]
        if not cand:
            break
        q, a, b = max(cand)
        start[b] = start[a] + off[a, b]
        best[b] = q
    base = min(start.values())
    for k in idx:
        clip = clips[k]
        if k in start:
            clip.status = "ok"
            clip.start_s = round(start[k] - base, 4)
            clip.score = round(best[k], 3)
        else:
            clip.score = round(max((score.get((k, j), 0.0) for j in start), default=0.0), 3)
            clip.message = (f"could not be placed without the official song (needs a clear match "
                            f"over {CHAIN_MIN_OVERLAP_S:.0f}+ s with another clip)")
    placed = [clips[k] for k in start]
    timeline = max(c.start_s + c.duration_s for c in placed)
    warnings = []
    if len(placed) < len(idx):
        warnings.append("Unele clipuri nu au putut fi aliniate între ele. Cu fișierul piesei, fiecare clip e potrivit separat.")
    return SyncResult(clips, os.path.basename(clips[anchor].file), round(timeline, 4), warnings)


def sync_clips(paths: list[str], song: str | None = None, min_score: float | None = None) -> SyncResult:
    if not paths:
        return SyncResult([], "", 0.0, ["no clips"])
    loaded = [_load(p) for p in paths]
    clips = [c for c, _ in loaded]
    feats = [f for _, f in loaded]
    if song:
        return _sync_to_song(clips, feats, song, MIN_SCORE if min_score is None else min_score)
    return _sync_chained(clips, feats, CHAIN_MIN_SCORE if min_score is None else min_score)


def main() -> None:
    ap = argparse.ArgumentParser(description="Sync concert clips by audio.")
    ap.add_argument("clips", nargs="+")
    ap.add_argument("--song", help="official song audio/video (recommended)")
    ap.add_argument("--min-score", type=float, default=None,
                    help=f"default {MIN_SCORE} with --song, {CHAIN_MIN_SCORE} without")
    args = ap.parse_args()
    result = sync_clips(args.clips, song=args.song, min_score=args.min_score)
    out = result.to_dict()
    for c in out["clips"]:
        c["file"] = os.path.basename(c["file"])
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
