"""Semi-real sync test: cut one real concert recording into "phone" clips.

The source recording's audio is the reference (stands in for the official
track / soundboard feed). Each clip is a cut at a known time, re-processed
with ffmpeg like a different phone in a different spot: EQ, gain, echo
(room), extra crowd noise, compression, low-bitrate AAC. Then sync runs in
song mode and chain mode and the error per clip is printed.

Run from backend/:  python -m tools.semi_real_test <recording> [out_dir]
"""
from __future__ import annotations

import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline.audio import duration, find_bin  # noqa: E402
from pipeline.sync import sync_clips  # noqa: E402

# (name, position in the recording 0..1, length s, audio filter chain)
PHONES = [
    ("p1_front", 0.13, 18, "highpass=f=200,lowpass=f=6000,volume=2.5,alimiter=limit=0.7"),
    ("p2_back_room", 0.31, 22, "highpass=f=300,lowpass=f=4000,aecho=0.8:0.7:60|180:0.35|0.25,volume=1.8"),
    ("p3_noisy", 0.52, 16, "highpass=f=150,lowpass=f=7000,acompressor=threshold=0.1:ratio=8,volume=3"),
    ("p4_far", 0.71, 20, "highpass=f=400,lowpass=f=3500,aecho=0.8:0.8:90|240:0.4|0.3,volume=1.5"),
]
SPREAD = [  # short clips from different moments, no overlap with each other
    ("s1", 0.05, 6, "highpass=f=200,lowpass=f=5000,volume=2"),
    ("s2", 0.40, 6, "highpass=f=250,lowpass=f=4500,aecho=0.8:0.6:70:0.3"),
    ("s3", 0.80, 6, "highpass=f=180,lowpass=f=6000,volume=2.5"),
]


def cut(src: str, wav: str, out: str, start: float, length: float, af: str) -> None:
    """Video from `src`, audio from the decoded `wav` (sample-accurate trim).

    Trimming the audio of the .ogv directly came out 112 ms early (vorbis
    timestamps), which made the test, not the sync, look wrong.
    """
    noise = "anoisesrc=color=pink:amplitude=0.08:sample_rate=44100"
    cmd = [
        find_bin("ffmpeg"), "-v", "error", "-y", "-i", src, "-i", wav,
        "-f", "lavfi", "-t", f"{length}", "-i", noise,
        "-filter_complex",
        f"[0:v]trim=start={start:.3f}:duration={length},setpts=PTS-STARTPTS[v];"
        f"[1:a]atrim=start={start:.3f}:duration={length},asetpts=PTS-STARTPTS,{af}[a];[a][2:a]amix=inputs=2:duration=first:weights=1 0.6[out]",
        "-map", "[v]", "-map", "[out]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "30",
        "-c:a", "aac", "-b:a", "64k", "-ac", "1", out,
    ]
    subprocess.run(cmd, check=True)


def run(src: str, wav: str, out_dir: str, plan) -> list[tuple[str, float]]:
    total = duration(wav)
    truth = []
    for name, frac, length, af in plan:
        start = round(frac * (total - length), 3)
        path = os.path.join(out_dir, f"{name}.mp4")
        cut(src, wav, path, start, length, af)
        truth.append((path, start))
    return truth


def report(title, truth, result, relative):
    by = {c.file: c for c in result.clips}
    base = 0.0
    if relative:  # chain mode: timeline 0 = earliest placed clip
        placed = [(p, s) for p, s in truth if by[p].status == "ok"]
        base = min(s for _, s in placed) if placed else 0.0
    print(f"\n== {title} (reference: {result.reference})")
    worst = 0.0
    for path, start in truth:
        c = by[path]
        if c.status == "ok":
            err = abs(c.start_s - (start - base))
            worst = max(worst, err)
            print(f"  {os.path.basename(path):16} ok   start {c.start_s:8.3f}  true {start - base:8.3f}  "
                  f"err {err * 1000:6.1f} ms  score {c.score:.2f}")
        else:
            print(f"  {os.path.basename(path):16} {c.status:9} score {c.score:.2f}  {c.message}")
    if result.warnings:
        print("  warnings:", result.warnings)
    print(f"  worst error: {worst * 1000:.1f} ms")


def main(src: str, out_dir: str) -> None:
    os.makedirs(out_dir, exist_ok=True)
    song = os.path.join(out_dir, "reference.wav")  # decoded once: the reference and the cut source
    subprocess.run([find_bin("ffmpeg"), "-v", "error", "-y", "-i", src, "-vn", "-ac", "1", "-ar", "44100", song],
                   check=True)
    for title, plan in [("overlapping phones", PHONES), ("different moments", SPREAD)]:
        truth = run(src, song, out_dir, plan)
        paths = [p for p, _ in truth]
        report(f"{title}, song mode", truth, sync_clips(paths, song=song), relative=False)
        report(f"{title}, chain mode", truth, sync_clips(paths), relative=True)


if __name__ == "__main__":
    src = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(src)), "cuts")
    main(src, out)
