"""Rulează sincronizarea pe un eveniment și, dacă există truth.json, măsoară eroarea.

Rulare:  .venv/Scripts/python -m tools.check_sync data/events/test
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from pipeline.sync import sync_clips


def main(event_dir: str) -> int:
    ev = Path(event_dir)
    paths = {p.stem: p for p in sorted((ev / "raw").glob("*.mp4"))}
    t = time.time()
    res = sync_clips(paths)
    print(f"Sincronizare: {len(paths)} clipuri în {time.time() - t:.1f}s, linie temporală {res.timeline_length:.1f}s\n")
    for n, p in sorted(res.placed.items(), key=lambda kv: kv[1].start):
        print(f"  {n}: start {p.start:7.3f}s  durată {p.duration:5.1f}s  încredere {p.confidence:.2f}")
    for n, why in res.rejected.items():
        print(f"  {n}: RESPINS ({why})")

    truth_file = ev / "truth.json"
    if not truth_file.exists():
        return 0
    truth = json.loads(truth_file.read_text())
    ok = True
    # linia temporală începe la primul clip, deci comparăm relativ la cel mai devreme clip adevărat
    t0 = min(v for v in truth.values() if v is not None)
    print("\nComparație cu adevărul:")
    for n, real in truth.items():
        if real is None:
            good = n in res.rejected
            print(f"  {n}: trebuia respins -> {'OK' if good else 'GREȘIT, a fost plasat'}")
        else:
            got = res.placed.get(n)
            if got is None:
                good = False
                print(f"  {n}: trebuia plasat la {real - t0:.3f}s -> GREȘIT, a fost respins")
            else:
                err_ms = (got.start - (real - t0)) * 1000
                good = abs(err_ms) <= 34  # sub un cadru video la 30 fps
                print(f"  {n}: eroare {err_ms:+6.1f} ms -> {'OK' if good else 'GREȘIT'}")
        ok &= good
    print("\nREZULTAT:", "TOATE OK" if ok else "PROBLEME")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "data/events/test"))
