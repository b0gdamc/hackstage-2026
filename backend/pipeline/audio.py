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


class NoAudioError(ValueError):
    """The file has no audio stream (or it decodes to nothing)."""


class MediaError(ValueError):
    """ffmpeg could not read the file (missing, corrupt, not a media file)."""


def has_audio_stream(path: str) -> bool:
    cmd = [
        find_bin("ffprobe"), "-v", "error", "-select_streams", "a",
        "-show_entries", "stream=index", "-of", "csv=p=0", path,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise MediaError(f"cannot read {os.path.basename(path)}: {res.stderr.strip()[:200]}")
    return bool(res.stdout.strip())


def extract_audio(path: str, sr: int = SR) -> np.ndarray:
    """Decode the audio track of `path` to a mono float32 array at `sr` Hz."""
    if not os.path.isfile(path):
        raise MediaError(f"file not found: {path}")
    if not has_audio_stream(path):
        raise NoAudioError(f"no audio track in {os.path.basename(path)}")
    cmd = [
        find_bin("ffmpeg"), "-v", "error", "-i", path,
        "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-",
    ]
    res = subprocess.run(cmd, capture_output=True)
    if res.returncode != 0:
        raise MediaError(f"cannot decode {os.path.basename(path)}: {res.stderr.decode(errors='replace').strip()[:200]}")
    audio = np.frombuffer(res.stdout, dtype=np.float32)
    if audio.size == 0:
        raise NoAudioError(f"empty audio track in {os.path.basename(path)}")
    return audio


def duration(path: str) -> float:
    cmd = [
        find_bin("ffprobe"), "-v", "error", "-show_entries", "format=duration",
        "-of", "default=nw=1:nk=1", path,
    ]
    return float(subprocess.run(cmd, capture_output=True, check=True, text=True).stdout.strip())
