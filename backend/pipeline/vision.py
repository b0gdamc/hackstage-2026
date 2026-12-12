"""AI vision scores: Claude looks at one frame per candidate clip in each window.

For every window where more than one phone filmed, one frame per candidate (taken at
the window middle) is sent in a single request. Claude returns, per clip, 0-10 notes for
  artist  - is the performer visible and well framed
  public  - how energetic the crowd looks
  cadru   - how good the shot is for a vertical TikTok/Reels clip
plus a short Romanian reason ("motiv"). The notes are blended into the OpenCV score
before the angle choice, so the AI really changes which angle wins.

Switched on when ANTHROPIC_API_KEY (or ANTHROPIC_AUTH_TOKEN) is set, or CROWDCUT_VISION=on
(e.g. after `ant auth login`). CROWDCUT_VISION=off always disables it (tests do this).
Answers are cached on disk by (file, size, mtime, frame time), so re-running a montage
on the same clips costs nothing and is fast.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .audio import find_bin

MODEL = "claude-opus-5-5"
AI_WEIGHT = 0.6            # share of the final score that comes from the AI notes
MAX_WORKERS = 4            # parallel requests (one per window)
FRAME_WIDTH = 512
ROOT = Path(__file__).resolve().parents[2]
CACHE_DIR = Path(os.environ.get("CROWDCUT_VISION_CACHE", ROOT / "renders" / ".vision_cache"))

SYSTEM = (
    "Ești editorul video al unui festival. Primești câte un cadru din mai multe telefoane care au filmat "
    "același moment al unui concert. Pentru fiecare cadru dai note de la 0 la 10: "
    "artist (artistul se vede clar și e bine încadrat; 0 dacă nu apare), "
    "public (cât de animat e publicul: mâini sus, sărituri, lumini), "
    "cadru (cât de bun e cadrul pentru un clip vertical TikTok: compoziție, lumină, claritate). "
    "Motivul e o propoziție scurtă în română, concretă, despre ce se vede (max 12 cuvinte). "
    "Fii consecvent între cadre: comparația contează."
)

SCHEMA = {
    "type": "object",
    "properties": {
        "clips": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "label": {"type": "string"},
                    "artist": {"type": "integer"},
                    "public": {"type": "integer"},
                    "cadru": {"type": "integer"},
                    "motiv": {"type": "string"},
                },
                "required": ["label", "artist", "public", "cadru", "motiv"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["clips"],
    "additionalProperties": False,
}


def _load_dotenv() -> None:
    """Read KEY=value lines from the repo .env into the environment (never overrides)."""
    env = ROOT / ".env"
    if not env.is_file():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip().strip('"').strip("'")
        if k and v and k not in os.environ:
            os.environ[k] = v


def enabled() -> bool:
    _load_dotenv()
    flag = os.environ.get("CROWDCUT_VISION", "").lower()
    if flag == "off":
        return False
    return flag == "on" or bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"))


def grab_frame(path: str, t: float) -> bytes:
    """One JPEG frame at t seconds (source time)."""
    cmd = [find_bin("ffmpeg"), "-v", "error", "-ss", f"{max(t, 0):.3f}", "-i", path, "-frames:v", "1",
           "-vf", f"scale={FRAME_WIDTH}:-2", "-q:v", "5", "-f", "image2pipe", "-vcodec", "mjpeg", "-"]
    out = subprocess.run(cmd, capture_output=True, timeout=30)
    if out.returncode or not out.stdout:
        raise RuntimeError(f"no frame at {t:.2f}s in {os.path.basename(path)}")
    return out.stdout


def _cache_key(path: str, t: float) -> str:
    st = os.stat(path)
    raw = f"{MODEL}|{os.path.abspath(path)}|{st.st_size}|{int(st.st_mtime)}|{t:.2f}"
    return hashlib.sha1(raw.encode()).hexdigest()


def _cache_get(key: str):
    try:
        return json.loads((CACHE_DIR / f"{key}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _cache_put(key: str, value: dict) -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    (CACHE_DIR / f"{key}.json").write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def _clamp(v) -> float:
    try:
        return max(0.0, min(10.0, float(v)))
    except (TypeError, ValueError):
        return 0.0


def ask_claude(client, frames: list[tuple[str, bytes]]) -> dict[str, dict]:
    """frames: [(label, jpeg)] -> {label: {artist, public, cadru, motiv}}"""
    content = []
    for label, jpg in frames:
        content.append({"type": "text", "text": f"Cadrul {label}:"})
        content.append({"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                                    "data": base64.standard_b64encode(jpg).decode()}})
    content.append({"type": "text", "text": f"Notează cadrele {', '.join(l for l, _ in frames)}."})
    resp = client.beta.messages.create(
        model=MODEL,
        max_tokens=4000,
        system=SYSTEM,
        messages=[{"role": "user", "content": content}],
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    )
    if resp.stop_reason == "refusal":
        raise RuntimeError("AI-ul a refuzat cadrele")
    text = next((b.text for b in resp.content if b.type == "text"), "")
    data = json.loads(text)
    return {c["label"]: {"artist": _clamp(c["artist"]), "public": _clamp(c["public"]),
                         "cadru": _clamp(c["cadru"]), "motiv": str(c["motiv"]).strip(" \"«»\x27")[:160]}
            for c in data.get("clips", [])}


def score_windows(windows, paths: dict, starts: dict, warnings: list, client=None) -> dict:
    """Add AI notes to window candidates in place and blend them into "score".

    windows: edit.Window list after score.combine(); paths: file key -> path on disk;
    starts: file key -> clip start on the shared timeline.
    Returns {"used": bool, "windows": n, "calls": n, "cached": n}.
    """
    stats = {"used": False, "windows": 0, "calls": 0, "cached": 0}
    todo = [w for w in windows if len(w.candidates) > 1]
    if not todo or not enabled():
        return stats
    if client is None:
        import anthropic
        client = anthropic.Anthropic(max_retries=2, timeout=60)

    def one(w) -> tuple[dict[str, dict], bool]:
        mid = (w.t0 + w.t1) / 2
        files = sorted(w.candidates)
        labels = {f: chr(ord("A") + i) for i, f in enumerate(files)}
        notes, missing = {}, []
        for f in files:
            src_t = round(mid - starts[f], 2)
            hit = _cache_get(_cache_key(paths[f], src_t))
            if hit:
                notes[f] = hit
            else:
                missing.append((f, src_t))
        if not missing:
            return notes, False
        frames = [(labels[f], grab_frame(paths[f], t)) for f, t in missing]
        got = ask_claude(client, frames)
        for f, t in missing:
            n = got.get(labels[f])
            if n:
                _cache_put(_cache_key(paths[f], t), n)
                notes[f] = n
        return notes, True

    errors = []
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        for w, fut in [(w, pool.submit(one, w)) for w in todo]:
            try:
                notes, called = fut.result()
            except Exception as e:  # network, auth, refusal: keep the OpenCV choice for this window
                errors.append(e)
                continue
            stats["calls" if called else "cached"] += 1
            for f, n in notes.items():
                m = w.candidates[f]
                ai = (n["artist"] + n["public"] + n["cadru"]) / 30.0
                m.update(artist=n["artist"], public=n["public"], cadru=n["cadru"], motiv=str(n["motiv"]).strip(" \"«»\x27"),
                         score_cv=m["score"], score=round((1 - AI_WEIGHT) * m["score"] + AI_WEIGHT * ai, 3))
            if notes:
                stats["windows"] += 1
    stats["used"] = stats["windows"] > 0
    if errors:
        name = type(errors[0]).__name__
        if "Authentication" in name or "Permission" in name:
            warnings.append("AI vision oprit: cheia Anthropic lipsește sau nu e validă. "
                            "Montajul folosește doar claritate și stabilitate.")
        else:
            warnings.append(f"AI vision nu a mers pe {len(errors)} din {len(todo)} momente ({name}); "
                            "acolo am ales după claritate și stabilitate.")
    return stats
