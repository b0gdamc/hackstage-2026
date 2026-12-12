"""Generate synthetic "phone concert clips" with a known sync truth.

A fake song (drums, bass, random melody) is cut into overlapping 20 s clips.
Each clip gets its own phone-like degradation (EQ, gain, crowd noise,
clipping) and a test-pattern video that burns in CAM n + song time, so a
render can be checked by eye. Truth goes to truth.json.

Run from backend/:  python -m tools.make_test_clips [out_dir]
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import wave

import numpy as np
from scipy import signal

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline.audio import find_bin  # noqa: E402

SR = 22050
SONG_S = 45.0
CLIP_S = 20.0
STARTS = [1.5, 6.37, 11.81, 4.52]  # song time where each cam starts filming
FONT = "C\\:/Windows/Fonts/arial.ttf"


def make_song(rng: np.random.Generator) -> np.ndarray:
    n = int(SONG_S * SR)
    y = np.zeros(n)
    t = np.arange(int(0.4 * SR)) / SR
    kick = np.sin(2 * np.pi * (50 + 80 * np.exp(-t * 30)) * t) * np.exp(-t * 9)
    snare = rng.standard_normal(int(0.2 * SR)) * np.exp(-np.arange(int(0.2 * SR)) / SR * 25)
    hat = rng.standard_normal(int(0.05 * SR)) * np.exp(-np.arange(int(0.05 * SR)) / SR * 90)
    hat = signal.lfilter(*signal.butter(2, 6000, "high", fs=SR), hat)

    def add(sample, at, gain):
        i = int(at * SR)
        j = min(n, i + len(sample))
        if i < n:
            y[i:j] += gain * sample[: j - i]

    beat = 60 / 124
    b = 0.0
    k = 0
    while b < SONG_S:
        add(kick, b, 0.9)
        if k % 2 == 1:
            add(snare, b, 0.5 * rng.uniform(0.7, 1.0))
        add(hat, b, 0.2)
        add(hat, b + beat / 2, 0.15)
        if rng.random() < 0.15:  # random fills break the periodicity
            add(snare, b + beat * 0.75, 0.4)
        b += beat
        k += 1

    at = 0.0  # melody: random notes, random lengths
    while at < SONG_S:
        dur = rng.choice([0.12, 0.24, 0.36, 0.48])
        f = 220 * 2 ** (rng.integers(0, 15) / 12)
        tt = np.arange(int(dur * SR)) / SR
        note = np.sin(2 * np.pi * f * tt) * np.minimum(1, tt * 50) * np.exp(-tt * 4)
        add(note, at, 0.25)
        at += dur + rng.choice([0, 0, 0.12])
    return y / np.abs(y).max() * 0.8


def phone_version(seg: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    hp = signal.butter(2, rng.uniform(120, 300), "high", fs=SR)
    lp = signal.butter(2, rng.uniform(3500, 7000), "low", fs=SR)
    x = signal.lfilter(*lp, signal.lfilter(*hp, seg))
    crowd = signal.lfilter(*signal.butter(2, [300, 3000], "band", fs=SR), rng.standard_normal(len(x)))
    swell = 0.6 + 0.4 * np.sin(2 * np.pi * np.arange(len(x)) / SR * rng.uniform(0.1, 0.4))
    crowd *= swell * (np.std(x) / np.std(crowd)) * rng.uniform(0.5, 1.0)  # SNR about 0-6 dB
    x = (x + crowd) * rng.uniform(1.5, 3.0)
    return np.tanh(x) * 0.9  # phone mic clipping


def write_wav(path: str, x: np.ndarray) -> None:
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())


def make_video(wav: str, out: str, cam: int, start: float) -> None:
    text = (
        f"drawtext=fontfile='{FONT}':text='CAM {cam}':x=20:y=20:fontsize=48:fontcolor=white:box=1:boxcolor=black@0.6,"
        f"drawtext=fontfile='{FONT}':text='song %{{pts\\:hms\\:{start}}}':x=20:y=h-70:fontsize=36:fontcolor=yellow:box=1:boxcolor=black@0.6"
    )
    vf = f"hue=h={cam * 80},{text}"
    cmd = [
        find_bin("ffmpeg"), "-v", "error", "-y",
        "-f", "lavfi", "-i", f"testsrc2=size=640x360:rate=30:duration={CLIP_S}",
        "-i", wav, "-vf", vf,
        "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-shortest", out,
    ]
    subprocess.run(cmd, check=True)


def main(out_dir: str) -> None:
    os.makedirs(out_dir, exist_ok=True)
    rng = np.random.default_rng(7)
    song = make_song(rng)
    write_wav(os.path.join(out_dir, "song_official.wav"), song)
    truth = []
    with tempfile.TemporaryDirectory() as tmp:
        for cam, start in enumerate(STARTS, 1):
            i = int(start * SR)
            seg = phone_version(song[i : i + int(CLIP_S * SR)], rng)
            wav = os.path.join(tmp, f"cam{cam}.wav")
            write_wav(wav, seg)
            name = f"cam{cam}.mp4"
            make_video(wav, os.path.join(out_dir, name), cam, start)
            truth.append({"file": name, "start_s": start})
            print("wrote", name)
    with open(os.path.join(out_dir, "truth.json"), "w") as f:
        json.dump({"clips": truth}, f, indent=2)


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "..", "samples", "synth"))
