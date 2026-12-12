"""End-to-end montage tests on synthetic clips: picks, frame accuracy, audio, format.

Run from backend/:  python -m pytest tests -q
"""
import json
import os
import subprocess
import sys

import numpy as np
import pytest

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND)

from pipeline import edit  # noqa: E402
from pipeline.audio import SR, extract_audio, find_bin  # noqa: E402
from pipeline.render import FPS, OUT_H, OUT_W  # noqa: E402
from pipeline.run import PipelineError, run_pipeline  # noqa: E402
from tools import make_test_clips  # noqa: E402

VF = f"scale={OUT_W}:{OUT_H}:force_original_aspect_ratio=increase,crop={OUT_W}:{OUT_H},scale=90:160,format=gray"


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    cache = {}

    def get(name):
        if name not in cache:
            src = tmp_path_factory.mktemp(name)
            truth = make_test_clips.main(str(src), name)
            paths = [str(src / c["file"]) for c in truth["clips"]]
            out = tmp_path_factory.mktemp(name + "_out")
            res = run_pipeline(paths, song=str(src / truth["song"]), out_dir=str(out))
            cache[name] = (src, truth, res)
        return cache[name]

    return get


def probe(path):
    p = subprocess.run([find_bin("ffprobe"), "-v", "error", "-show_entries",
                        "stream=codec_type,width,height:format=duration", "-of", "json", path],
                       capture_output=True, text=True, check=True)
    return json.loads(p.stdout)


def frame_at(path, t, vf=VF):
    p = subprocess.run([find_bin("ffmpeg"), "-v", "error", "-ss", f"{t:.4f}", "-i", path, "-frames:v", "1",
                        "-vf", vf, "-f", "rawvideo", "-"], capture_output=True, check=True)
    return np.frombuffer(p.stdout, np.uint8).astype(float)


def test_quality_picks_sharp_stable_clip(made):
    _, _, res = made("quality")
    used = {os.path.basename(c["file"]): c["used_s"] for c in res["clips"]}
    assert used["cam2.mp4"] == 0                           # blurred: never used
    assert used["cam1.mp4"] >= 0.85 * res["duration_s"]    # sharp + stable: almost all
    # cam3 (shaky) only where it is the only clip left (after cam1 ends)
    for s in res["segments"]:
        if s["file"].endswith("cam3.mp4"):
            assert s["t0"] >= 2.0 + 16 - 2 / FPS  # cam1 end, floored to a frame


def test_output_format_and_length(made):
    _, _, res = made("overlap")
    info = probe(res["output"])
    kinds = {s["codec_type"]: s for s in info["streams"]}
    assert kinds["video"]["width"] == OUT_W and kinds["video"]["height"] == OUT_H
    assert "audio" in kinds
    assert abs(float(info["format"]["duration"]) - res["duration_s"]) < 0.1


@pytest.mark.parametrize("name", ["overlap", "spread"])
def test_every_segment_shows_the_right_frame(made, name):
    """The frame at output time T must be the chosen clip's frame at its source time."""
    _, _, res = made(name)
    out_t = 0.0
    for s in res["segments"]:
        length = s["t1"] - s["t0"]
        probe_t = min(0.5, length / 2)
        got = frame_at(res["output"], out_t + probe_t)
        errs = {}
        for shift in range(-3, 4):
            ref = frame_at(s["file"], s["src_t0"] + probe_t + shift / FPS)
            errs[shift] = float(np.mean((got - ref) ** 2))
        best = min(errs, key=errs.get)
        assert abs(best) <= 1, f"{s['file']} off by {best} frames: {errs}"
        out_t += length


def test_audio_is_the_song_in_place(made):
    """Each piece of output audio must line up with the song at the same timeline time."""
    src, truth, res = made("spread")
    song = extract_audio(str(src / truth["song"]), SR)
    out = extract_audio(res["output"], SR)
    out_t = 0.0
    for s in res["segments"]:
        n = int((s["t1"] - s["t0"] - 1.0) * SR)
        a = out[int((out_t + 0.5) * SR):][:n]
        best, best_lag = -1, None
        for lag in range(-200, 201, 2):   # +-18 ms
            i = int((s["t0"] + 0.5) * SR) + lag
            b = song[i:i + n]
            c = float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9))
            if c > best:
                best, best_lag = c, lag
        assert best > 0.9 and abs(best_lag) / SR < 0.012, (s, best, best_lag)
        out_t += s["t1"] - s["t0"]


def test_gaps_are_skipped(made):
    _, _, res = made("spread")
    assert len(res["segments"]) == 4
    assert any(w["chosen"] is None for w in res["windows"])
    assert abs(res["duration_s"] - 4 * 6) < 4 * 2 / FPS + 1e-6


class C:
    def __init__(self, file, start_s, duration_s):
        self.file, self.start_s, self.duration_s = file, start_s, duration_s


def test_windows_have_no_slivers_and_full_coverage():
    clips = [C("a", 1.4993, 10.0), C("b", 2.987, 8.0)]
    grid = [3.0, 4.9, 6.8, 8.7]           # 3.0 is 13 ms from b's start: must be dropped
    ws = edit.make_windows(clips, 1.4993, 11.4993, grid)
    for w in ws:
        assert w.length >= 0.3
        for f in w.candidates:
            c = next(c for c in clips if c.file == f)
            assert c.start_s <= w.t0 + 1e-9 and c.start_s + c.duration_s >= w.t1 - 1e-9
        assert abs(w.t0 * FPS - round(w.t0 * FPS)) < 1e-3


def test_switch_penalty_avoids_flicker():
    ws = [edit.Window(i * 2.0, i * 2.0 + 2) for i in range(6)]
    for i, w in enumerate(ws):   # b slightly better every other window
        w.candidates = {"a": {"score": 0.6}, "b": {"score": 0.65 if i % 2 else 0.55}}
    edit.choose_angles(ws)
    assert len({w.chosen for w in ws}) == 1


def test_no_placed_clip_raises(tmp_path):
    bad = tmp_path / "x.mp4"
    bad.write_bytes(b"junk")
    with pytest.raises(PipelineError):
        run_pipeline([str(bad)], out_dir=str(tmp_path / "out"))
