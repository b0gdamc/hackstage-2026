"""Render the montage with one ffmpeg call.

Each segment is cut from its clip, scaled and center-cropped to 9:16, forced to
exactly round(length * FPS) frames, and concatenated. Audio is the official song
over the same timeline range when we have it (clean sound, continuous across
cuts), else the segment's own clip audio.

Timestamps: sync measured offsets from each clip's first audio sample, so video
and audio cuts are both shifted by the audio stream's start_time.
"""
from __future__ import annotations

import json
import os
import subprocess
import tempfile

from .audio import MediaError, find_bin

FPS = 30
OUT_W, OUT_H = 720, 1280
AUDIO_SR = 48000


def audio_start_time(path: str) -> float:
    p = subprocess.run([find_bin("ffprobe"), "-v", "error", "-select_streams", "a:0",
                        "-show_entries", "stream=start_time", "-of", "json", path],
                       capture_output=True, text=True)
    try:
        return float(json.loads(p.stdout)["streams"][0]["start_time"])
    except (KeyError, IndexError, ValueError, TypeError, json.JSONDecodeError):
        return 0.0


def build_filter(segs: list[dict], inputs: dict, song_idx: int | None, a_offset: dict) -> str:
    """inputs: file -> ffmpeg input index. Returns the filter_complex script."""
    uses: dict[str, int] = {}
    for s in segs:
        uses[s["file"]] = uses.get(s["file"], 0) + 1
    lines, vlabels, alabels = [], {}, {}
    for f, n in uses.items():
        i = inputs[f]
        lines.append(f"[{i}:v]split={n}" + "".join(f"[v{i}_{k}]" for k in range(n)))
        vlabels[f] = [f"v{i}_{k}" for k in range(n)]
        if song_idx is None:
            lines.append(f"[{i}:a]asplit={n}" + "".join(f"[a{i}_{k}]" for k in range(n)))
            alabels[f] = [f"a{i}_{k}" for k in range(n)]
    if song_idx is not None:
        lines.append(f"[{song_idx}:a]asplit={len(segs)}" + "".join(f"[as{k}]" for k in range(len(segs))))

    concat_in = []
    for k, s in enumerate(segs):
        f = s["file"]
        n_frames = max(1, round((s["t1"] - s["t0"]) * FPS))
        dur = n_frames / FPS
        vs = s["src_t0"] + a_offset[f]
        lines.append(
            f"[{vlabels[f].pop(0)}]trim=start={vs:.4f}:duration={dur + 0.2:.4f},setpts=PTS-STARTPTS,"
            f"fps={FPS},scale={OUT_W}:{OUT_H}:force_original_aspect_ratio=increase,crop={OUT_W}:{OUT_H},"
            f"setsar=1,format=yuv420p,tpad=stop_mode=clone:stop_duration=1,trim=end_frame={n_frames}[sv{k}]")
        if song_idx is not None:
            src, a0 = f"as{k}", s["t0"]
        else:
            src, a0 = alabels[f].pop(0), vs
        lines.append(
            f"[{src}]atrim=start={max(a0, 0):.4f}:duration={dur:.4f},asetpts=PTS-STARTPTS,"
            f"aresample={AUDIO_SR},aformat=channel_layouts=stereo,apad=whole_dur={dur:.4f},"
            f"atrim=duration={dur:.4f}[sa{k}]")
        concat_in.append(f"[sv{k}][sa{k}]")
    lines.append("".join(concat_in) + f"concat=n={len(segs)}:v=1:a=1[outv][outa]")
    return ";\n".join(lines)


def render(segs: list[dict], clip_paths: dict, out_path: str, song: str | None = None) -> str:
    """segs: from edit.segments(); clip_paths: segment 'file' -> path on disk."""
    if not segs:
        raise MediaError("nothing to render: no segment was chosen")
    files = list(dict.fromkeys(s["file"] for s in segs))
    inputs = {f: i for i, f in enumerate(files)}
    a_offset = {f: audio_start_time(clip_paths[f]) for f in files}
    song_idx = len(files) if song else None

    cmd = [find_bin("ffmpeg"), "-v", "error", "-y"]
    for f in files:
        cmd += ["-i", clip_paths[f]]
    if song:
        cmd += ["-i", song]
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as fh:
        fh.write(build_filter(segs, inputs, song_idx, a_offset))
        script = fh.name
    try:
        cmd += ["-/filter_complex", script, "-map", "[outv]", "-map", "[outa]",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-r", str(FPS),
                "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out_path]
        p = subprocess.run(cmd, capture_output=True, text=True)
        if p.returncode != 0:
            raise MediaError(f"ffmpeg render failed: {p.stderr[-500:]}")
    finally:
        os.unlink(script)
    return out_path
