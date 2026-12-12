"""Descarcă coperțile (o imagine mică) pentru candidații din data/scrape/candidates2.json."""
import json, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

cand = json.load(open(sys.argv[1], encoding="utf-8"))
out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)

def one(c):
    p = out / f"{c['id']}.jpg"
    if p.exists() and p.stat().st_size > 1000:
        return True
    try:
        req = urllib.request.Request(c["cover"], headers={"User-Agent": "Mozilla/5.0", "Referer": "https://www.tiktok.com/"})
        with urllib.request.urlopen(req, timeout=30) as r:
            p.write_bytes(r.read())
        return True
    except Exception:
        return False

with ThreadPoolExecutor(8) as ex:
    ok = list(ex.map(one, cand))
print(f"coperți: {sum(ok)}/{len(ok)}")
