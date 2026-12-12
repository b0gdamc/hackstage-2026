"""ffmpeg helpers: locate the binaries and pull mono audio out of a video."""
from __future__ import annotations

import glob
import os
import shutil
import subprocess
from functools import lru_cache

import numpy as np

SR = 11025  # sample rate used for sync; enough for onsets, cheap to correlate


@lru_cache(maxsize=None)
def find_bin(name: str) -> str:
    """FFMPEG/FFPROBE env var, then PATH, then the winget install folder
    (winget updates PATH only for new shells)."""
    env = os.environ.get(name.upper())
    if env and os.path.exists(env):
        return env
    on_path = shutil.which(name)
    if on_path:
        return on_path
    base = os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WinGet\Packages")
    hits = glob.glob(os.path.join(base, "Gyan.FFmpeg*", "*", "bin", f"{name}.exe"))
    if hits:
        return hits[0]
    raise FileNotFoundError(f"{name} not found. Install ffmpeg or set {name.upper()}.")


def extract_audio(path: str, sr: int = SR) -> np.ndarray:
    """Decode the audio track of `path` to a mono float32 array at `sr` Hz."""
    cmd = [
        find_bin("ffmpeg"), "-v", "error", "-i", path,
        "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-",
    ]
    out = subprocess.run(cmd, capture_output=True, check=True).stdout
    audio = np.frombuffer(out, dtype=np.float32)
    if audio.size == 0:
        raise ValueError(f"no audio track in {path}")
    return audio


def duration(path: str) -> float:
    cmd = [
        find_bin("ffprobe"), "-v", "error", "-show_entries", "format=duration",
        "-of", "default=nw=1:nk=1", path,
    ]
    return float(subprocess.run(cmd, capture_output=True, check=True, text=True).stdout.strip())
