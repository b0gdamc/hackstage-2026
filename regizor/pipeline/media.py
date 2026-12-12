"""Operații cu ffmpeg: durata, extragerea sunetului, normalizarea clipurilor de pe telefon."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import numpy as np


def probe_duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
        check=True, capture_output=True, text=True,
    ).stdout
    return float(json.loads(out)["format"]["duration"])


def load_audio(path: Path, sr: int) -> np.ndarray:
    """Sunetul clipului ca vector numpy mono float32, la frecvența sr."""
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"],
        check=True, capture_output=True,
    ).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0


def normalize(src: Path, dst: Path, height: int = 1280, fps: int = 30) -> Path:
    """Telefoanele scot orice: HEVC, frame rate variabil, rotație în metadate.
    Aducem totul la H.264, 30 fps constant, înălțime fixă, ca restul pipeline-ului să nu aibă surprize.
    ffmpeg aplică automat rotația din metadate la decodare."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", str(src),
         "-vf", f"scale=-2:{height},fps={fps}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", "48000", "-ac", "2", str(dst)],
        check=True,
    )
    return dst
