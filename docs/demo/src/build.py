"""Assemble the CrowdCut demo video from ./raw recordings.

1. Original 120 BPM beat synthesised with numpy (no third-party music) -> music.wav
2. Subtitles as ASS (lower-third tag + line) -> subs.ass
3. ffmpeg: trim / speed / slow push-in per shot, short crossfades, burn subtitles, mux audio -> crowdcut_demo.mp4
"""
import json
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
RAW = HERE / "raw"
FF = sys.argv[1] if len(sys.argv) > 1 else "ffmpeg"
FPS = 30
XF = 0.28  # crossfade length between shots

# (file, start s, end s, speed, push-in amount, transition into this shot)
SHOTS = [
    ("g_intro.webm", 1.08, 7.35, 1.0, 0.00, None),
    ("home.webm", 2.3, 14.6, 1.3, 0.035, "fade"),
    ("upload.webm", 0.9, 13.5, 1.42, 0.035, "slideleft"),
    ("g_sync.webm", 0.90, 6.45, 1.0, 0.0, "fade"),
    ("moment.webm", 2.0, 10.0, 1.2, 0.03, "slideleft"),
    ("moment.webm", 10.0, 17.6, 1.3, 0.03, None),
    ("moment.webm", 17.6, 29.8, 1.45, 0.03, None),
    ("org.webm", 1.0, 16.4, 1.45, 0.035, "slideleft"),
    ("g_outro.webm", 0.93, 8.2, 1.0, 0.0, "fade"),
]

# subtitles: (shot index, from s, to s within the shot's output time, tag, line)
SUBS = [
    (1, 0.3, 4.6, "NOU ÎN BEACH, PLEASE!", "Un tab CrowdCut, direct în site-ul și aplicația festivalului."),
    (1, 5.0, 9.6, "MOMENTE DIN PUBLIC", "Fiecare moment mare, montat din telefoanele fanilor."),
    (2, 0.3, 4.6, "01 · FANUL URCĂ", "Trage clipul, alege show-ul, lasă handle-ul pentru tag."),
    (2, 4.8, 9.0, "UPLOAD REAL", "Acord obligatoriu, progres pe fiecare clip. Ajunge pe server."),
    (4, 0.2, 6.4, "02 · AI-UL ALEGE UNGHIUL", "La fiecare beat: cine e în cadru, cât de clar, cât se rupe sala. Și de ce."),
    (5, 0.1, 5.8, "03 · REGIZORUL AI", "Trei variante: montaj multi-unghi, postare cu titlu și credite, versiune curată pentru artist."),
    (6, 0.2, 8.3, "UN CLICK", "Postează pe @beachplease sau trimite artistului, cu fanii creditați."),
    (7, 0.3, 9.8, "04 · CONSOLA ORGANIZATORULUI", "Unde a explodat sala, pe zile și artiști. Montajele sunt gata de postat."),
]


def dur(s):
    return (s[2] - s[1]) / s[3]


# ------------------------------------------------------------------ timeline
starts, t = [], 0.0
for i, s in enumerate(SHOTS):
    if i and s[5]:
        t -= XF
    starts.append(t)
    t += dur(s)
TOTAL = t
print(f"total {TOTAL:.2f}s", flush=True)


# ------------------------------------------------------------------ music
def synth(total, path, sr=48000):
    bpm = 120.0
    beat = 60 / bpm
    n = int((total + 1.5) * sr)
    out = np.zeros((n, 2))
    tt = np.arange(n) / sr

    def add(sig, at, gain=1.0, pan=0.0):
        i = int(at * sr)
        if i >= n:
            return
        sig = sig[: n - i]
        out[i:i + len(sig), 0] += sig * gain * (1 - max(0, pan))
        out[i:i + len(sig), 1] += sig * gain * (1 + min(0, pan))

    def kick():
        d = 0.42; x = np.arange(int(d * sr)) / sr
        f = 48 + 120 * np.exp(-x * 34)
        ph = 2 * np.pi * np.cumsum(f) / sr
        return np.tanh(2.2 * np.sin(ph) * np.exp(-x * 7.5))

    rng = np.random.default_rng(3)

    def noise(d, decay, hp=True):
        x = rng.standard_normal(int(d * sr))
        if hp:
            x = np.diff(x, prepend=0)
        return x * np.exp(-np.arange(len(x)) / sr * decay)

    def clap():
        c = sum(np.pad(noise(0.25, 22), (int(k * 0.011 * sr), 0))[: int(0.25 * sr)] for k in range(3))
        return 0.35 * c

    def tone(freq, d, kind="saw", decay=3.0, det=0.0):
        x = np.arange(int(d * sr)) / sr
        sig = 0
        for dd in (-det, det) if det else (0,):
            ph = (freq * (1 + dd)) * x
            sig = sig + (2 * (ph % 1) - 1 if kind == "saw" else np.sin(2 * np.pi * ph))
        env = np.minimum(1, x * 200) * np.exp(-x * decay)
        return sig * env

    # A minor: Am - F - C - G (one bar each)
    roots = [55.0, 43.65, 65.41, 49.0]
    chords = [[220, 261.63, 329.63], [174.61, 220, 261.63], [196, 261.63, 329.63], [196, 246.94, 293.66]]
    intro_end = starts[1]  # groove drops when the app appears
    outro_start = starts[-1]
    # intro: risers and hits on the three slams + the logo
    for hit in (0.15, 1.55, 2.95):
        add(kick(), hit, 0.9); add(noise(1.2, 3.0, hp=False) * 0.12, hit, 1.0)
    rise = np.arange(int(1.4 * sr)) / sr
    add(np.sin(2 * np.pi * (200 + 900 * rise ** 2) * rise) * rise / 1.4 * 0.10 + noise(1.4, 0.0) * (rise / 1.4) ** 2 * 0.05, 3.2)
    add(kick(), 4.6, 1.1); add(noise(2.0, 2.0, hp=False) * 0.18, 4.6)
    for k, f in enumerate([220, 261.63, 329.63, 440]):
        add(tone(f, 1.6, "saw", 2.0, 0.006) * 0.05, 4.6, pan=(k - 1.5) * 0.3)
    # groove
    b = intro_end
    k = 0
    while b < outro_start + 2 * beat:
        bar = int((b - intro_end) / (4 * beat)) % 4
        pos = k % 4
        add(kick(), b, 0.95)
        if pos in (1, 3):
            add(clap(), b, 0.9)
        add(noise(0.06, 70) * 0.18, b + beat / 2, pan=0.25)
        if k % 2 == 0:
            add(noise(0.03, 120) * 0.08, b + beat / 4, pan=-0.3)
        # bass: offbeat 8ths
        add(tone(roots[bar], beat / 2 * 0.9, "saw", 6.0) * 0.16, b + beat / 2)
        add(tone(roots[bar] / 2, beat * 0.45, "sine", 5.0) * 0.35, b + beat / 2)
        if pos == 0:
            for j, f in enumerate(chords[bar]):
                add(tone(f, 4 * beat, "saw", 0.9, 0.005) * 0.028, b, pan=(j - 1) * 0.4)
        b += beat; k += 1
    # outro: big hit and tail
    add(kick(), outro_start, 1.1); add(noise(3.0, 1.2, hp=False) * 0.16, outro_start)
    for j, f in enumerate([110, 220, 261.63, 329.63, 440]):
        add(tone(f, 5.0, "saw", 0.7, 0.004) * 0.04, outro_start, pan=(j - 2) * 0.25)
    # sidechain-ish ducking on the groove + master
    duck = np.ones(n)
    b = intro_end
    while b < outro_start:
        i = int(b * sr); L = int(0.22 * sr)
        duck[i:i + L] = np.minimum(duck[i:i + L], 0.55 + 0.45 * np.linspace(0, 1, len(duck[i:i + L])) ** 0.6)
        b += beat
    out *= duck[:, None] ** 0.5
    fade = np.clip((total + 0.2 - tt) / 1.6, 0, 1)
    out *= fade[:, None]
    out = np.tanh(out * 1.3) * 0.85
    out = out[: int(total * sr)]
    pcm = (out * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm.tobytes())


# ------------------------------------------------------------------ subtitles
def ts(x):
    h = int(x // 3600); m = int(x % 3600 // 60); s = x % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def write_ass(path):
    head = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Tag,Bahnschrift SemiBold Condensed,40,&H00071007,&H00071007,&H003FE81F,&H003FE81F,0,0,0,0,100,100,2,0,3,10,0,1,96,96,170,1
Style: Line,Segoe UI Semibold,34,&H00F0F4F2,&H00F0F4F2,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,1,96,96,82,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = []
    for si, a, b, tag, text in SUBS:
        t0 = starts[si] + a; t1 = min(starts[si] + b, starts[si] + dur(SHOTS[si]) - 0.05)
        anim = r"{\fad(140,160)\move(%d,%d,%d,%d,0,220)}"
        tagfx = r"{\fnBahnschrift SemiBold Condensed\fs46\c&H3FE81F&\fsp2}"
        lines.append(f"Dialogue: 0,{ts(t0)},{ts(t1)},Line,,0,0,0,,{anim % (140, 1012, 172, 1012)}{tagfx}{tag}{{\\r\\c&H808080&}}   |   {{\\r}}{text}")
    path.write_text(head + "\n".join(lines) + "\n", encoding="utf-8-sig")


# ------------------------------------------------------------------ video
SX, SY, SW, SH = 160, 34, 1600, 900  # screen frame position


def make_mask(path, r=28):
    import zlib, struct
    y, x = np.mgrid[0:SH, 0:SW]
    cx = np.clip(x, r, SW - 1 - r); cy = np.clip(y, r, SH - 1 - r)
    d = np.sqrt((x - cx) ** 2 + (y - cy) ** 2)
    a = (np.clip(r + 0.5 - d, 0, 1) * 255).astype(np.uint8)
    raw = b"".join(b"\x00" + row.tobytes() for row in a)
    def chunk(t, data): return struct.pack(">I", len(data)) + t + data + struct.pack(">I", zlib.crc32(t + data) & 0xffffffff)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", SW, SH, 8, 0, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
    path.write_bytes(png)


def render():
    music = HERE / "music.wav"
    mask = HERE / "mask.png"
    make_mask(mask)
    synth(TOTAL, music)
    subs = HERE / "subs.ass"
    write_ass(subs)
    args = [FF, "-v", "error", "-y"]
    for f, a, b, sp, push, tr in SHOTS:
        args += ["-ss", f"{a:.3f}", "-t", f"{b - a:.3f}", "-i", str(RAW / f)]
    args += ["-i", str(music)]
    framed = [i for i, sh in enumerate(SHOTS) if sh[4]]
    mask_in = {}
    for i in framed:
        mask_in[i] = len(SHOTS) + 1 + len(mask_in)
        args += ["-loop", "1", "-framerate", str(FPS), "-t", f"{dur(SHOTS[i]) + 0.5:.3f}", "-i", str(mask)]
    parts = []
    for i, (f, a, b, sp, push, tr) in enumerate(SHOTS):
        d = dur(SHOTS[i])
        chain = f"[{i}:v]setpts=(PTS-STARTPTS)/{sp},fps={FPS},format=yuv420p"
        if push:
            chain += (f",scale=w='trunc(1920*(1+{push}*t/{d:.3f})/2)*2':h=-2:eval=frame:flags=bicubic,"
                      f"crop=1920:1080:(iw-1920)/2:(ih-1080)/2")
        if push:
            chain += (f",split[a{i}][b{i}];[a{i}]scale=480:270,boxblur=12:2,eq=brightness=-0.28:saturation=1.3,scale=1920:1080[bg{i}];"
                      f"[b{i}]scale={SW}:{SH}:flags=lanczos,format=rgba[s{i}];[{mask_in[i]}:v]format=gray,trim=duration={d:.3f}[mm{i}];[s{i}][mm{i}]alphamerge[r{i}];"
                      f"[bg{i}][r{i}]overlay={SX}:{SY}:shortest=1,format=yuv420p")
        chain += f",setsar=1,trim=duration={d:.3f},setpts=PTS-STARTPTS,settb=1/{FPS}[v{i}]"
        parts.append(chain)
    cur, cur_d = "v0", dur(SHOTS[0])
    for i in range(1, len(SHOTS)):
        tr = SHOTS[i][5]
        nxt = f"x{i}"
        if tr:
            parts.append(f"[{cur}][v{i}]xfade=transition={tr}:duration={XF}:offset={cur_d - XF:.3f}[{nxt}]")
            cur_d = cur_d - XF + dur(SHOTS[i])
        else:
            parts.append(f"[{cur}][v{i}]concat=n=2:v=1:a=0,settb=1/{FPS}[{nxt}]")
            cur_d += dur(SHOTS[i])
        cur = nxt
    sub_path = str(subs).replace("\\", "/").replace(":", r"\:")
    parts.append(f"[{cur}]subtitles=filename='{sub_path}',fade=t=out:st={TOTAL - 0.6:.3f}:d=0.6[vout]")
    args += ["-filter_complex", ";".join(parts), "-map", "[vout]", "-map", f"{len(SHOTS)}:a",
             "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(FPS),
             "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(HERE / "crowdcut_demo.mp4")]
    subprocess.run(args, check=True)
    print("done", HERE / "crowdcut_demo.mp4")


if __name__ == "__main__":
    render()
