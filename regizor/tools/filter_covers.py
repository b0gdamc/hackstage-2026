"""Triază candidații cu AI după copertă: filmare proprie din public, curată, sau repost/montaj cu text?

Rulare:  python tools/filter_covers.py data/scrape/candidates2.json data/scrape/covers data/scrape/triage.json

Coperțile merg la Claude câte 20, într-o grilă numerotată (o cerere pe grilă). Rezultatul se
salvează pe grilă, ca o rulare repetată să nu mai coste.
"""

from __future__ import annotations

import base64
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipeline.vision import MODEL  # noqa: E402  (încarcă și .env)

TW, TH, COLS, PER = 216, 384, 5, 20

SYSTEM = (
    "Ești curatorul de conținut al unui festival. Primești coperți de clipuri TikTok, numerotate, de la un "
    "concert noaptea pe o scenă mare de festival. Pentru montajul oficial ne trebuie filmări BRUTE, făcute de "
    "un spectator cu telefonul, fără nimic pus peste imagine. Pentru fiecare copertă spune: "
    "text = există text, subtitrare, sticker, emoji, logo/banner adăugat sau watermark peste imagine "
    "(textul de pe ecranele scenei NU contează); "
    "benzi = imaginea e un clip orizontal pus într-un cadru vertical, cu benzi negre/blur sus și jos; "
    "tip = 'public' (filmare proprie, din mulțime, cu telefonul), 'montaj' (editare, colaj, split-screen, "
    "reacție, poze), 'profesionist' (cameră de festival, dronă, unghi de pe scenă), 'altceva' (nu e concert); "
    "calitate 0–10 = cât de bună e imaginea brută pentru un montaj (claritate, lumină, ce se vede). "
    "Motiv în română, maximum 8 cuvinte."
)

SCHEMA = {
    "type": "object",
    "properties": {"coperti": {"type": "array", "items": {
        "type": "object",
        "properties": {
            "nr": {"type": "integer"}, "text": {"type": "boolean"}, "benzi": {"type": "boolean"},
            "tip": {"type": "string", "enum": ["public", "montaj", "profesionist", "altceva"]},
            "calitate": {"type": "integer"}, "motiv": {"type": "string"},
        },
        "required": ["nr", "text", "benzi", "tip", "calitate", "motiv"], "additionalProperties": False}}},
    "required": ["coperti"], "additionalProperties": False,
}


def sheet(paths: list[Path]) -> bytes:
    rows = (len(paths) + COLS - 1) // COLS
    img = np.zeros((rows * TH, COLS * TW, 3), np.uint8)
    for i, p in enumerate(paths):
        f = cv2.imdecode(np.fromfile(str(p), np.uint8), cv2.IMREAD_COLOR) if p.exists() else None
        if f is None:
            continue
        s = min(TW / f.shape[1], TH / f.shape[0])
        f = cv2.resize(f, (max(1, int(f.shape[1] * s)), max(1, int(f.shape[0] * s))))
        r, c = divmod(i, COLS)
        y, x = r * TH + (TH - f.shape[0]) // 2, c * TW + (TW - f.shape[1]) // 2
        img[y:y + f.shape[0], x:x + f.shape[1]] = f
        cv2.rectangle(img, (c * TW, r * TH), (c * TW + 46, r * TH + 34), (0, 0, 200), -1)
        cv2.putText(img, str(i + 1), (c * TW + 5, r * TH + 27), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
    return cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 85])[1].tobytes()


def ask(img: bytes, n: int) -> list[dict]:
    import anthropic

    resp = anthropic.Anthropic().beta.messages.create(
        model=MODEL, max_tokens=4000,
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
        system=SYSTEM,
        messages=[{"role": "user", "content": [
            {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                         "data": base64.standard_b64encode(img).decode()}},
            {"type": "text", "text": f"Sunt {n} coperți, numerotate 1–{n} (pătratul roșu). Evaluează-le pe toate."}]}],
    )
    if resp.stop_reason == "refusal":
        return []
    return json.loads(next(b.text for b in resp.content if b.type == "text"))["coperti"]


def main() -> None:
    cand = json.load(open(sys.argv[1], encoding="utf-8"))
    covers, out = Path(sys.argv[2]), Path(sys.argv[3])
    cache = out.parent / "triage_cache"
    cache.mkdir(exist_ok=True)
    groups = [cand[i:i + PER] for i in range(0, len(cand), PER)]

    def one(gi: int) -> list[dict]:
        g = groups[gi]
        key = cache / f"g{gi:02d}_{'_'.join(c['id'][-4:] for c in g)[:60]}.json"
        if key.exists():
            res = json.loads(key.read_text(encoding="utf-8"))
        else:
            img = sheet([covers / f"{c['id']}.jpg" for c in g])
            (cache / f"g{gi:02d}.jpg").write_bytes(img)
            res = ask(img, len(g))
            key.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
        by = {r["nr"]: r for r in res}
        return [{**c, **{k: v for k, v in by.get(i + 1, {}).items() if k != "nr"}} for i, c in enumerate(g)]

    with ThreadPoolExecutor(4) as ex:
        rows = [r for part in ex.map(one, range(len(groups))) for r in part]
    out.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    clean = [r for r in rows if r.get("tip") == "public" and not r.get("text") and not r.get("benzi")]
    print(f"{len(rows)} triați: {len(clean)} filmări din public curate")


if __name__ == "__main__":
    main()
