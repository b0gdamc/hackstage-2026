"""Randarea: tăiem bucățile alese, le aducem la 9:16 (1080×1920) și le lipim; sunetul îl construim separat.

Sunetul NU sare odată cu imaginea: fiecare telefon are alt microfon, iar un sunet care își schimbă
culoarea la fiecare tăietură sună a amator. Alegem cel mai curat microfon disponibil și schimbăm
sursa doar când acela se termină, cu o trecere lină (crossfade) și volumul egalizat.
"""

from __future__ import annotations

import subprocess
import wave
from pathlib import Path

import numpy as np

from .media import load_audio
from .sync import SyncResult

OUT_W, OUT_H, FPS = 1080, 1920, 30
ASR = 48000
XFADE = 0.08


def render_video(shots: list[dict], sync: SyncResult, paths: dict[str, Path], out: Path) -> None:
    args = ["ffmpeg", "-v", "error", "-y"]
    filt = []
    for i, sh in enumerate(shots):
        local = sh["t0"] - sync.placed[sh["clip"]].start
        args += ["-ss", f"{max(local, 0):.3f}", "-t", f"{sh['t1'] - sh['t0']:.3f}", "-i", str(paths[sh["clip"]])]
        filt.append(
            f"[{i}:v]scale={OUT_W}:{OUT_H}:force_original_aspect_ratio=increase,crop={OUT_W}:{OUT_H},"
            f"fps={FPS},setsar=1,setpts=PTS-STARTPTS[v{i}]"
        )
    filt.append("".join(f"[v{i}]" for i in range(len(shots))) + f"concat=n={len(shots)}:v=1:a=0[v]")
    args += ["-filter_complex", ";".join(filt), "-map", "[v]", "-c:v", "libx264", "-preset", "veryfast",
             "-crf", "20", "-pix_fmt", "yuv420p", "-an", str(out)]
    subprocess.run(args, check=True)


def audio_quality(sync: SyncResult) -> dict[str, float]:
    """Cât de „curat” e microfonul fiecărui clip.
    Corelația dintre două clipuri aliniate scade cu zgomotul AMBELOR microfoane, aproximativ ca un produs:
    corelație(a, b) ≈ q_a · q_b. Logaritmând: log corelație = log q_a + log q_b. Avem câte o ecuație
    pentru fiecare pereche de clipuri care se suprapun, deci aflăm calitatea fiecăruia cu cele mai mici pătrate."""
    names = list(sync.placed)
    idx = {n: i for i, n in enumerate(names)}
    rows, rhs = [], []
    for (a, b), peak in sync.peaks.items():
        if a in idx and b in idx and peak > 0.02:
            r = np.zeros(len(names))
            r[idx[a]] = r[idx[b]] = 1.0
            rows.append(r)
            rhs.append(np.log(peak))
    if not rows:
        return {n: 0.0 for n in names}
    x, *_ = np.linalg.lstsq(np.array(rows), np.array(rhs), rcond=None)
    return {n: float(np.exp(x[idx[n]])) for n in names}


def build_audio(t_lo: float, t_hi: float, sync: SyncResult, paths: dict[str, Path]) -> tuple[np.ndarray, list[dict]]:
    q = audio_quality(sync)
    n = int(round((t_hi - t_lo) * ASR))
    out = np.zeros(n, np.float32)
    weight = np.zeros(n, np.float32)
    tracks = {}
    for name in sync.placed:
        y = load_audio(paths[name], ASR)
        rms = np.sqrt(np.mean(y**2)) + 1e-9
        tracks[name] = y * (0.1 / rms)  # volum egalizat

    # mergem prin timp și ținem sursa cât se poate; la final de sursă, trecem pe cea mai bună disponibilă
    segs: list[dict] = []
    t = t_lo
    while t < t_hi - 1e-3:
        avail = [c for c, p in sync.placed.items() if p.start <= t + 1e-3 and p.start + p.duration > t + 0.05]
        if not avail:
            break
        c = max(avail, key=lambda k: q[k])
        end = min(t_hi, sync.placed[c].start + sync.placed[c].duration)
        segs.append({"clip": c, "t0": round(t, 3), "t1": round(end, 3)})
        t = end
    for s in segs:
        p = sync.placed[s["clip"]]
        a = max(t_lo, s["t0"] - XFADE)
        b = min(t_hi, s["t1"] + XFADE)
        i0, i1 = int((a - t_lo) * ASR), int((b - t_lo) * ASR)
        src0 = int((a - p.start) * ASR)
        y = tracks[s["clip"]]
        seg = y[max(src0, 0): max(src0, 0) + (i1 - i0)]
        if src0 < 0:
            seg = np.concatenate([np.zeros(-src0, np.float32), seg])[: i1 - i0]
        env = np.ones(len(seg), np.float32)
        f = int(2 * XFADE * ASR)
        if s["t0"] > t_lo + 1e-3:
            env[:f] = np.linspace(0, 1, min(f, len(env)))[: len(env[:f])]
        if s["t1"] < t_hi - 1e-3:
            env[-f:] = np.linspace(1, 0, min(f, len(env)))[-len(env[-f:]):]
        out[i0:i0 + len(seg)] += seg * env
        weight[i0:i0 + len(seg)] += env
    out = out / np.maximum(weight, 1e-3)
    out = out / (np.max(np.abs(out)) + 1e-9) * 0.89
    return out, segs


def write_wav(path: Path, y: np.ndarray) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(ASR)
        w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())


def mux(video: Path, audio: Path, out: Path) -> None:
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", str(video), "-i", str(audio), "-c:v", "copy",
         "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out)],
        check=True,
    )
