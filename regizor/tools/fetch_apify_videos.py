"""Descarcă videourile din key-value store-ul Apify, cu reîncercări.

Rulare:  python tools/fetch_apify_videos.py data/scrape/dl_urls.txt data/events/gemstone/src
Fiecare linie din listă: <cheie> <url>. Tokenul vine din APIFY_TOKEN (în .env).
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path


def is_video(f: Path) -> bool:
    if not f.exists() or f.stat().st_size == 0:
        return False
    r = subprocess.run(["ffprobe", "-v", "error", str(f)], capture_output=True, stdin=subprocess.DEVNULL)
    return r.returncode == 0


def main(list_path: str, out_dir: str) -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from apify_tiktok import token
    tok = os.environ.get("APIFY_TOKEN") or token()
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    ok = fail = 0
    for line in Path(list_path).read_text().splitlines():
        if not line.strip():
            continue
        key, url = line.split()
        f = out / f"{key}.mp4"
        if is_video(f):
            ok += 1
            continue
        for attempt in range(4):
            try:
                req = urllib.request.Request(url, headers={"Authorization": "Bearer " + tok})
                with urllib.request.urlopen(req, timeout=60) as r, open(f, "wb") as w:
                    while chunk := r.read(1 << 16):
                        w.write(chunk)
                if is_video(f):
                    break
            except Exception as e:  # rețeaua din sală e instabilă: încercăm din nou
                print(key, "încercarea", attempt + 1, type(e).__name__, flush=True)
                time.sleep(3)
        if is_video(f):
            ok += 1
            print(key, "ok", f.stat().st_size // 1024, "KB", flush=True)
        else:
            fail += 1
            print(key, "EȘUAT", flush=True)
    print("GATA ok", ok, "eșuate", fail, flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
