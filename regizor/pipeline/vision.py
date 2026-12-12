"""Notarea cu AI: Claude se uită la cadre din fiecare clip și dă note pentru ce nu poate măsura OpenCV.

Pentru fiecare clip facem O SINGURĂ cerere: o „foaie de contact” (grilă) cu câte un cadru din fiecare
fereastră de timp, numerotate. Claude întoarce un JSON fix (structured outputs), cu note 0–10:
  - artist: se vede artistul? cât de bine încadrat?
  - public: cât de dezlănțuit e publicul care se vede?
  - cadru: arată bine, ca o filmare pe care ai posta-o?
plus un motiv scurt în română, pe care îl arătăm juriului.

Clipurile se notează în paralel, iar rezultatele se salvează (cache) lângă clip, ca o a doua rulare
a demo-ului să nu mai aștepte și să nu mai coste nimic.
Fără cheie de API, pipeline-ul merge mai departe cu note neutre (și o spune clar în raport).
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

MODEL = "claude-opus-5-5"


def _load_dotenv() -> None:
    """Citește .env din rădăcina proiectului (ignorat de git), fără dependențe în plus."""
    env = Path(__file__).resolve().parents[1] / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"'))


_load_dotenv()
TILE_W = 216

SYSTEM = (
    "Ești regizorul unei transmisii live de concert. Primești cadre filmate de fani cu telefonul, "
    "numerotate. Pentru fiecare cadru dai note de la 0 la 10, cinstit și diferențiat (folosește toată scala): "
    "artist = cât de bine se vede artistul de pe scenă (0 = deloc, 10 = clar, mare, bine încadrat); "
    "public = cât de multă energie are publicul vizibil (0 = nu se vede public, 10 = mulțime dezlănțuită); "
    "cadru = cât de bine arată ca imagine pentru un clip de TikTok (compoziție, lumină, claritate). "
    "Dacă peste imagine e text, sticker, emoji, watermark sau o interfață de aplicație puse de cel care a "
    "postat, cadru e cel mult 3, oricât de bun ar fi restul: montajul oficial are nevoie de imagine curată. "
    "Benzile negre (un clip orizontal pus într-un cadru vertical) scad și ele nota de cadru. "
    "Motivul e în română, maximum 10 cuvinte, concret (ce se vede), fără să repeți notele."
)

SCHEMA = {
    "type": "object",
    "properties": {
        "cadre": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "nr": {"type": "integer"},
                    "artist": {"type": "integer"},
                    "public": {"type": "integer"},
                    "cadru": {"type": "integer"},
                    "motiv": {"type": "string"},
                },
                "required": ["nr", "artist", "public", "cadru", "motiv"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["cadre"],
    "additionalProperties": False,
}


def have_credentials() -> bool:
    """Cheie în mediu sau profil salvat de `ant auth login` (pe care SDK-ul îl citește singur)."""
    if os.environ.get("CROWDCUT_NO_AI"):
        return False
    if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        return True
    return (Path.home() / ".config" / "anthropic").exists()


def contact_sheet(frames: list[np.ndarray]) -> bytes:
    cols = min(5, len(frames))
    rows = (len(frames) + cols - 1) // cols
    th = int(TILE_W * frames[0].shape[0] / frames[0].shape[1])
    sheet = np.zeros((rows * th, cols * TILE_W, 3), np.uint8)
    for i, f in enumerate(frames):
        f = cv2.resize(f, (TILE_W, th))
        cv2.rectangle(f, (0, 0), (44, 34), (0, 0, 0), -1)
        cv2.putText(f, str(i + 1), (6, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
        r, c = divmod(i, cols)
        sheet[r * th:(r + 1) * th, c * TILE_W:(c + 1) * TILE_W] = f
    ok, buf = cv2.imencode(".jpg", sheet, [cv2.IMWRITE_JPEG_QUALITY, 85])
    return buf.tobytes()


def _neutral(n: int, why: str) -> list[dict]:
    return [{"nr": i + 1, "artist": 5, "public": 5, "cadru": 5, "motiv": why, "ai": False} for i in range(n)]


def score_sheet(sheet: bytes, n: int) -> list[dict]:
    import anthropic

    client = anthropic.Anthropic()
    resp = client.beta.messages.create(
        model=MODEL,
        max_tokens=4000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",  # dacă un clasificator de siguranță refuză din greșeală, API-ul reîncearcă pe alt model
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
        system=SYSTEM,
        messages=[{
            "role": "user",
            "content": [
                {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                             "data": base64.standard_b64encode(sheet).decode()}},
                {"type": "text", "text": f"Sunt {n} cadre, numerotate 1–{n}. Notează-le pe toate."},
            ],
        }],
    )
    if resp.stop_reason == "refusal":
        return _neutral(n, "AI-ul a refuzat cadrul")
    text = next(b.text for b in resp.content if b.type == "text")
    by_nr = {c["nr"]: c for c in json.loads(text)["cadre"]}
    out = []
    for i in range(n):
        c = by_nr.get(i + 1) or {"artist": 5, "public": 5, "cadru": 5, "motiv": "lipsă în răspuns"}
        out.append({
            "nr": i + 1,
            "artist": int(np.clip(c["artist"], 0, 10)),
            "public": int(np.clip(c["public"], 0, 10)),
            "cadru": int(np.clip(c["cadru"], 0, 10)),
            "motiv": c["motiv"],
            "ai": True,
        })
    return out


def score_clips(jobs: dict[str, list[np.ndarray]], cache_dir: Path) -> dict[str, list[dict]]:
    """jobs: clip -> cadrele de notat (câte unul pe fereastră). Întoarce clip -> note pe fereastră."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    use_ai = have_credentials()

    def one(name: str) -> tuple[str, list[dict]]:
        frames = jobs[name]
        if not frames:
            return name, []
        sheet = contact_sheet(frames)
        (cache_dir / f"{name}_sheet.jpg").write_bytes(sheet)
        key = hashlib.sha1(sheet + MODEL.encode()).hexdigest()[:16]
        cached = cache_dir / f"{name}_{key}.json"
        if cached.exists():
            return name, json.loads(cached.read_text(encoding="utf-8"))
        if not use_ai:
            return name, _neutral(len(frames), "fără AI (lipsește cheia API)")
        try:
            res = score_sheet(sheet, len(frames))
        except Exception as e:  # demo-ul nu are voie să cadă din cauza rețelei
            print(f"  [AI] {name}: eroare {type(e).__name__}: {e}")
            return name, _neutral(len(frames), "AI indisponibil momentan")
        cached.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        return name, res

    with ThreadPoolExecutor(max_workers=8) as ex:
        return dict(ex.map(one, jobs))
