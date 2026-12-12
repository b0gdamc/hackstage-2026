"""Rulează scraper-ul TikTok de pe Apify (clockworks/tiktok-scraper) și salvează rezultatele.

Rulare:  python tools/apify_tiktok.py input.json out.json [--max-usd 0.5]

Tokenul vine din .env (APIFY_TOKEN) și nu se afișează niciodată. Apify taxează pe rezultat
(~0,0037 $) și pe video descărcat (~0,0013 $); --max-usd e plafonul rulării (minimul Apify e 0,5).
"""

from __future__ import annotations

import json
import os
import sys
import urllib.request
from pathlib import Path

ACTOR = "clockworks~tiktok-scraper"


def token() -> str:
    env = Path(__file__).resolve().parents[1] / ".env"
    for line in env.read_text(encoding="utf-8").splitlines():
        if line.startswith("APIFY_TOKEN="):
            t = line.split("=", 1)[1].strip().strip('"')
            if not t.startswith("apify_api_"):
                sys.exit("APIFY_TOKEN din .env nu arată ca un token Apify (trebuie să înceapă cu apify_api_).")
            return t
    sys.exit("Lipsește APIFY_TOKEN din .env")


def main() -> None:
    args = sys.argv[1:]
    max_usd = 0.5
    if "--max-usd" in args:
        i = args.index("--max-usd")
        max_usd = float(args[i + 1])
        del args[i:i + 2]
    inp, out = Path(args[0]), Path(args[1])
    url = (f"https://api.apify.com/v2/acts/{ACTOR}/run-sync-get-dataset-items"
           f"?maxTotalChargeUsd={max(max_usd, 0.5)}&timeout=290")
    req = urllib.request.Request(url, data=inp.read_bytes(), method="POST",
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {token()}"})
    with urllib.request.urlopen(req, timeout=330) as r:
        data = json.loads(r.read())
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{out.name}: {len(data)} rezultate")


if __name__ == "__main__":
    main()
