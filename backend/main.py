"""CrowdCut web server.

Run from backend/:
    uvicorn main:app --host 0.0.0.0 --port 8000

Routes:
    GET  /                    web app (frontend/index.html)
    POST /upload              one video file per request, saved to uploads/
    GET  /uploads             list of uploaded clips
    POST /songs               optional official song (audio), saved to songs/
    GET  /songs               list of songs
    POST /process             start a montage job from uploaded clip names
    GET  /jobs/latest         the most recent job (same shape as /jobs/{job_id})
    GET  /jobs/{job_id}       job status; result (segments, scores) when done
    GET  /jobs/{job_id}/video the rendered MP4 (only when the job is done)
    GET  /public-url          tunnel address (from tools/tunnel.py) or null
    GET  /qr.svg              QR code of that address
    GET  /health              liveness check
See backend/README.md for the request/response shapes.
"""
from __future__ import annotations

import logging
import os
import re
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parent.parent
FRONTEND_DIR = ROOT / "frontend"
UPLOAD_DIR = Path(os.environ.get("CROWDCUT_UPLOAD_DIR", ROOT / "uploads"))
SONG_DIR = Path(os.environ.get("CROWDCUT_SONG_DIR", ROOT / "songs"))
RENDER_DIR = Path(os.environ.get("CROWDCUT_RENDER_DIR", ROOT / "renders"))
TUNNEL_URL_FILE = Path(os.environ.get("CROWDCUT_TUNNEL_FILE", ROOT / "tunnel_url.txt"))

# Cloudflare tunnels reject request bodies over 100 MB, so that is the default limit.
MAX_BYTES = int(os.environ.get("CROWDCUT_MAX_MB", "100")) * 1024 * 1024
CHUNK = 1024 * 1024
ALLOWED_EXT = {".mp4", ".mov", ".m4v", ".webm", ".3gp", ".mkv"}
SONG_EXT = {".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg"}
MAX_CLIPS_PER_JOB = 12
JOB_ID_RE = re.compile(r"^[0-9a-f]{12}$")
log = logging.getLogger("crowdcut")


def _warmup() -> None:
    try:
        from pipeline.run import warmup
        warmup()
    except Exception:  # warmup is an optimization only
        log.exception("warmup failed")


@asynccontextmanager
async def lifespan(_app):
    threading.Thread(target=_warmup, daemon=True).start()
    yield


app = FastAPI(title="CrowdCut", lifespan=lifespan)


def _safe_stem(name: str) -> str:
    """Short, filesystem-safe version of the original name (for humans only)."""
    stem = Path(name).stem
    stem = re.sub(r"[^A-Za-z0-9_-]+", "-", stem).strip("-")
    return stem[:40] or "clip"


def _looks_like_video(head: bytes) -> bool:
    """Check magic bytes: MP4/MOV/3GP ('ftyp' box), WebM/MKV (EBML)."""
    if len(head) >= 12 and head[4:8] in (b"ftyp", b"moov", b"mdat", b"free", b"wide"):
        return True
    return head[:4] == b"\x1a\x45\xdf\xa3"


def _looks_like_audio(head: bytes) -> bool:
    """WAV, MP3 (ID3 or frame sync), M4A/AAC in MP4, ADTS AAC, FLAC, Ogg."""
    if head[:4] in (b"RIFF", b"fLaC", b"OggS") or head[:3] == b"ID3":
        return True
    if len(head) >= 12 and head[4:8] == b"ftyp":
        return True
    return len(head) >= 2 and head[0] == 0xFF and (head[1] & 0xE0) == 0xE0


async def _save_upload(file: UploadFile, dest_dir: Path, allowed: set, sniff, kind: str) -> JSONResponse:
    ext = Path(file.filename or "").suffix.lower()
    if ext not in allowed:
        raise HTTPException(415, f"Format nesuportat ({ext or 'fără extensie'}). Trimite un {kind}.")
    dest_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%H%M%S")
    clip_id = f"{stamp}-{uuid.uuid4().hex[:8]}"
    dest = dest_dir / f"{clip_id}_{_safe_stem(file.filename or '')}{ext}"
    tmp = dest.with_suffix(dest.suffix + ".part")
    size = 0
    try:
        with tmp.open("wb") as out:
            first = True
            while chunk := await file.read(CHUNK):
                if first:
                    if not sniff(chunk[:16]):
                        raise HTTPException(415, f"Fișierul nu pare un {kind}.")
                    first = False
                size += len(chunk)
                if size > MAX_BYTES:
                    raise HTTPException(413, f"Fișier prea mare (max {MAX_BYTES // (1024 * 1024)} MB).")
                out.write(chunk)
        if size == 0:
            raise HTTPException(400, "Fișier gol.")
        tmp.replace(dest)  # atomic: the pipeline never sees half-written files
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    finally:
        await file.close()
    return JSONResponse({"id": clip_id, "file": dest.name, "bytes": size}, status_code=201)


def _listing(folder: Path, allowed: set) -> list[Path]:
    if not folder.exists():
        return []
    return sorted((p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in allowed),
                  key=lambda p: p.stat().st_mtime)


def _resolve(folder: Path, allowed: set, name: str) -> Path:
    """Map a client-supplied name to a file the server stored. Never trusts paths."""
    if not isinstance(name, str) or Path(name).name != name or name.startswith("."):
        raise HTTPException(400, f"Nume de fișier invalid: {name!r}")
    for p in _listing(folder, allowed):
        if p.name == name:
            return p
    raise HTTPException(404, f"Nu găsesc fișierul încărcat: {name}")


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.post("/upload")
async def upload(file: UploadFile = File(...)) -> JSONResponse:
    return await _save_upload(file, UPLOAD_DIR, ALLOWED_EXT, _looks_like_video, "video")


@app.get("/uploads")
def list_uploads() -> dict:
    return {"clips": [{"file": p.name, "bytes": p.stat().st_size} for p in _listing(UPLOAD_DIR, ALLOWED_EXT)]}


@app.post("/songs")
async def upload_song(file: UploadFile = File(...)) -> JSONResponse:
    return await _save_upload(file, SONG_DIR, SONG_EXT, _looks_like_audio, "fișier audio")


@app.get("/songs")
def list_songs() -> dict:
    return {"songs": [{"file": p.name, "bytes": p.stat().st_size} for p in _listing(SONG_DIR, SONG_EXT)]}


# ---------------------------------------------------------------- montage jobs
# One worker: jobs run one after another (the laptop has one ffmpeg budget).
_executor = ThreadPoolExecutor(max_workers=1)
_jobs: dict[str, dict] = {}
_jobs_lock = threading.Lock()


class ProcessRequest(BaseModel):
    clips: list[str] = Field(..., description="file names returned by POST /upload")
    song: str | None = Field(None, description="file name returned by POST /songs")


def _update(job_id: str, **fields) -> None:
    with _jobs_lock:
        _jobs[job_id].update(fields)


def _strip_paths(text: str, names: dict) -> str:
    for path, name in names.items():
        text = text.replace(path, name)
    return text


def _public_result(result: dict, names: dict) -> dict:
    """Replace server paths with the upload names the client already knows."""
    def n(path):
        return names.get(path, Path(path).name) if path else path
    return {
        "duration_s": result["duration_s"],
        "reference": "song" if result["reference"] == "song" else n(result["reference"]),
        "grid": result["grid"],
        "clips": [{**c, "file": n(c["file"])} for c in result["clips"]],
        "windows": [{**w, "chosen": n(w["chosen"]), "scores": {n(f): m for f, m in w["scores"].items()}}
                    for w in result["windows"]],
        "segments": [{**s, "file": n(s["file"])} for s in result["segments"]],
        "warnings": [_strip_paths(w, names) for w in result["warnings"]],
        "ai": result.get("ai", {"used": False}),
        "timings": result["timings"],
    }


def _run_job(job_id: str, clip_paths: list[str], song: str | None) -> None:
    from pipeline.run import PipelineError, run_pipeline
    names = {p: Path(p).name for p in clip_paths}
    _update(job_id, status="running", stage="sync", progress=0.0)
    try:
        result = run_pipeline(clip_paths, song=song, out_dir=str(RENDER_DIR / job_id),
                              progress=lambda stage, frac: _update(job_id, stage=stage, progress=round(frac, 2)))
        _update(job_id, status="done", stage="done", progress=1.0, result=_public_result(result, names),
                video=result["output"])
    except PipelineError as e:
        _update(job_id, status="error", error=str(e))
    except Exception:
        log.exception("job %s failed", job_id)
        _update(job_id, status="error", error="Montajul a eșuat din cauza unei erori interne. Încearcă din nou.")


@app.post("/process", status_code=202)
def process(req: ProcessRequest) -> dict:
    names = list(dict.fromkeys(req.clips))
    if not names:
        raise HTTPException(400, "Alege cel puțin un clip încărcat.")
    if len(names) > MAX_CLIPS_PER_JOB:
        raise HTTPException(400, f"Maxim {MAX_CLIPS_PER_JOB} clipuri într-un montaj.")
    paths = [str(_resolve(UPLOAD_DIR, ALLOWED_EXT, n)) for n in names]
    song = str(_resolve(SONG_DIR, SONG_EXT, req.song)) if req.song else None
    job_id = uuid.uuid4().hex[:12]
    with _jobs_lock:
        _jobs[job_id] = {"job_id": job_id, "seq": len(_jobs), "status": "queued", "stage": "queued", "progress": 0.0,
                         "clips": names, "song": req.song, "error": None, "result": None,
                         "created": datetime.now().isoformat(timespec="seconds")}
    _executor.submit(_run_job, job_id, paths, song)
    return {"job_id": job_id, "status": "queued"}


def _get_job(job_id: str) -> dict:
    if not JOB_ID_RE.match(job_id):
        raise HTTPException(404, "Job necunoscut.")
    with _jobs_lock:
        job = _jobs.get(job_id)
        if job is None:
            raise HTTPException(404, "Job necunoscut.")
        return dict(job)


@app.get("/jobs/latest")
def latest_job() -> dict:
    """Most recent job (any status), for the live screen and the fan's result page."""
    with _jobs_lock:
        if not _jobs:
            raise HTTPException(404, "Niciun montaj încă.")
        job_id = max(_jobs.values(), key=lambda j: j["seq"])["job_id"]
    return job_status(job_id)


@app.get("/jobs/{job_id}")
def job_status(job_id: str) -> dict:
    job = _get_job(job_id)
    job.pop("video", None)
    if job["status"] == "done":
        job["video_url"] = f"/jobs/{job_id}/video"
    return job


@app.get("/jobs/{job_id}/video")
def job_video(job_id: str) -> FileResponse:
    job = _get_job(job_id)
    if job["status"] != "done" or not job.get("video") or not Path(job["video"]).is_file():
        raise HTTPException(404, "Montajul nu e gata.")
    return FileResponse(job["video"], media_type="video/mp4", filename=f"crowdcut-{job_id}.mp4")


PUBLIC_URL_RE = re.compile(r"^https://[a-z0-9-]+\.trycloudflare\.com$")


def _public_url() -> str | None:
    url = os.environ.get("CROWDCUT_PUBLIC_URL")
    if not url and TUNNEL_URL_FILE.is_file():
        url = TUNNEL_URL_FILE.read_text(encoding="utf-8").strip()
    if url and (PUBLIC_URL_RE.match(url) or os.environ.get("CROWDCUT_PUBLIC_URL") == url):
        return url
    return None


@app.get("/public-url")
def public_url() -> JSONResponse:
    return JSONResponse({"url": _public_url()}, headers={"Cache-Control": "no-store"})


@app.get("/qr.svg")
def qr_svg() -> Response:
    url = _public_url()
    if not url:
        raise HTTPException(404, "Tunelul nu e pornit.")
    import io

    import segno
    buf = io.BytesIO()
    segno.make(url, error="m").save(buf, kind="svg", scale=8, border=2, dark="#211b36", xmldecl=False)
    return Response(buf.getvalue(), media_type="image/svg+xml", headers={"Cache-Control": "no-store"})


@app.get("/")
def index() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/bp")
def bp_mock() -> FileResponse:
    """Macheta site-ului Beach, Please! cu tab-ul CrowdCut (doar CrowdCut e funcțional)."""
    return FileResponse(FRONTEND_DIR / "bp.html")


REGIZOR_DATA = ROOT / "regizor" / "data"
if REGIZOR_DATA.is_dir():  # montajele și editurile regizorului AI (Ye, Bruno Mars), doar citire
    app.mount("/regizor", StaticFiles(directory=REGIZOR_DATA), name="regizor")
app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")
