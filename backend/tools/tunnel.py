"""Expose the local server on the internet with a Cloudflare quick tunnel (no account).

Run from backend/ while the server runs on port 8000:
    python -m tools.tunnel            # or: python -m tools.tunnel 8000

It prints the public https://....trycloudflare.com address and writes it to
tunnel_url.txt in the repo root, where the server reads it for the QR code.
Ctrl+C stops the tunnel and removes the file. The address changes every run.

Anyone with the address can open the page and upload: stop the tunnel after the demo.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
URL_FILE = ROOT / "tunnel_url.txt"
URL_RE = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com")


def find_cloudflared() -> str:
    for cand in (os.environ.get("CLOUDFLARED"), shutil.which("cloudflared"),
                 r"C:\Program Files (x86)\cloudflared\cloudflared.exe",
                 r"C:\Program Files\cloudflared\cloudflared.exe"):
        if cand and Path(cand).is_file():
            return cand
    sys.exit("cloudflared not found: install it (winget install Cloudflare.cloudflared) or set CLOUDFLARED")


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    cmd = [find_cloudflared(), "tunnel", "--no-autoupdate", "--url", f"http://localhost:{port}"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    url = None
    try:
        for line in proc.stdout:
            if url is None and (m := URL_RE.search(line)):
                url = m.group(0)
                URL_FILE.write_text(url, encoding="utf-8")
                print(f"\nPUBLIC URL: {url}\n(QR code: open http://localhost:{port} on the laptop)\n", flush=True)
            elif "ERR" in line:
                print(line.rstrip(), flush=True)
        sys.exit(f"cloudflared exited with code {proc.wait()}")
    except KeyboardInterrupt:
        proc.terminate()
    finally:
        URL_FILE.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
