"""Backup demo set: load clips (and the song) from a folder straight into the server's folders.

If the venue Wi-Fi dies, nobody needs to upload from a phone: run this on the laptop, open
the Live tab, press "Fă montajul". It also renders the montage once, so a finished MP4 is
ready even before the demo starts.

    python -m tools.demo_set ../samples/synth/quality            # copy + render once
    python -m tools.demo_set D:/filmari-sala --song D:/piesa.mp3 --no-render

Videos: .mp4 .mov .m4v .webm .3gp .mkv. Audio in the folder (.wav .mp3 .m4a .flac .ogg .aac)
is taken as the song unless --song is given. Files keep their names, with a "demo_" prefix,
so they are easy to spot and delete.
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VIDEO = {".mp4", ".mov", ".m4v", ".webm", ".3gp", ".mkv"}
AUDIO = {".wav", ".mp3", ".m4a", ".flac", ".ogg", ".aac"}


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")   # Windows console: Romanian diacritics
    ap = argparse.ArgumentParser(description="Load a backup demo set into the server folders.")
    ap.add_argument("folder")
    ap.add_argument("--song")
    ap.add_argument("--no-render", action="store_true")
    a = ap.parse_args()

    src = Path(a.folder)
    clips = sorted(p for p in src.iterdir() if p.suffix.lower() in VIDEO)
    if not clips:
        print(f"Niciun video în {src}", file=sys.stderr)
        return 1
    song = Path(a.song) if a.song else next((p for p in sorted(src.iterdir()) if p.suffix.lower() in AUDIO), None)

    uploads, songs = ROOT / "uploads", ROOT / "songs"
    uploads.mkdir(exist_ok=True)
    songs.mkdir(exist_ok=True)
    copied = []
    for p in clips:
        dst = uploads / f"demo_{p.name}"
        shutil.copy2(p, dst)
        copied.append(dst)
        print("clip ", dst.name)
    song_dst = None
    if song:
        song_dst = songs / f"demo_{song.name}"
        shutil.copy2(song, song_dst)
        print("piesă", song_dst.name)

    if a.no_render:
        return 0
    from pipeline.run import run_pipeline
    out = ROOT / "renders" / "demo_backup"
    out.mkdir(parents=True, exist_ok=True)
    r = run_pipeline([str(p) for p in copied], song=str(song_dst) if song_dst else None, out_dir=str(out),
                     progress=lambda s, f: print(f"[{f:4.0%}] {s}", flush=True))
    print(f"Montaj de rezervă: {r['output']} ({r['duration_s']} s, AI: {r['ai']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
