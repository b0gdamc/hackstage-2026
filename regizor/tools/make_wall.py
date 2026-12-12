"""Benzi pentru peretele de clipuri: 8 clipuri de fani alăturate (180×320 fiecare), 6 s, fără sunet."""
import subprocess, sys
from pathlib import Path
ev = Path(sys.argv[1]); out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
ye = ["ye_intro/raw/Y29", "ye_clique/raw/Y02", "ye_intro/raw/Y34", "ye_clique/raw/Y13", "ye_intro/raw/Y36",
      "ye_clique/raw/Y20", "ye_intro/raw/Y38", "ye_clique/raw/Y23", "ye_intro/raw/Y40", "ye_clique/raw/Y05"]
apt = [f"apt/raw/A{n:02d}" for n in (1, 3, 4, 5, 6, 7, 8, 10, 11, 14, 15, 16, 17, 18, 20, 21, 22, 23, 24, 25, 26, 27)]
pool = []
for i in range(24):  # alternăm: 2 APT, 1 Ye
    pool.append(ye.pop(0) if i % 3 == 2 and ye else apt.pop(0))
def dur(p):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)]))
for s in range(3):
    clips = pool[s * 8:(s + 1) * 8]
    args, filt = [], []
    for k, c in enumerate(clips):
        p = ev / f"{c}.mp4"
        d = dur(p)
        st = max(0.0, min(d * 0.35, d - 6.2))
        args += ["-ss", f"{st:.2f}", "-t", "6", "-i", str(p)]
        filt.append(f"[{k}:v]scale=180:320:force_original_aspect_ratio=increase,crop=180:320,setsar=1,fps=24,trim=duration=6,setpts=PTS-STARTPTS[v{k}]")
    filt.append("".join(f"[v{k}]" for k in range(8)) + "hstack=inputs=8[o]")
    dst = out / f"strip{s + 1}.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args, "-filter_complex", ";".join(filt), "-map", "[o]", "-an",
                    "-c:v", "libx264", "-preset", "slow", "-crf", "30", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(dst)],
                   stdin=subprocess.DEVNULL, check=True)
    print(dst.name, dst.stat().st_size // 1024, "KB", clips)
