"""CrowdCut web server.

Run from backend/:
    uvicorn main:app --host 0.0.0.0 --port 8000

Routes:
    GET  /            upload page (frontend/index.html)
    POST /upload      one video file per request, saved to uploads/
    GET  /uploads     list of uploaded clips (for the operator / next stages)
    GET  /health      liveness check
"""
from __future__ import annotations

import os
import re
import uuid
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parent.parent
FRONTEND_DIR = ROOT / "frontend"
UPLOAD_DIR = Path(os.environ.get("CROWDCUT_UPLOAD_DIR", ROOT / "uploads"))

MAX_BYTES = int(os.environ.get("CROWDCUT_MAX_MB", "300")) * 1024 * 1024
CHUNK = 1024 * 1024
ALLOWED_EXT = {".mp4", ".mov", ".m4v", ".webm", ".3gp", ".mkv"}

app = FastAPI(title="CrowdCut")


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


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.post("/upload")
async def upload(file: UploadFile = File(...)) -> JSONResponse:
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXT:
        raise HTTPException(415, f"Format nesuportat ({ext or 'fără extensie'}). Trimite un video.")

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%H%M%S")
    clip_id = f"{stamp}-{uuid.uuid4().hex[:8]}"
    dest = UPLOAD_DIR / f"{clip_id}_{_safe_stem(file.filename or '')}{ext}"
    tmp = dest.with_suffix(dest.suffix + ".part")

    size = 0
    try:
        with tmp.open("wb") as out:
            first = True
            while chunk := await file.read(CHUNK):
                if first:
                    if not _looks_like_video(chunk[:16]):
                        raise HTTPException(415, "Fișierul nu pare un video.")
                    first = False
                size += len(chunk)
                if size > MAX_BYTES:
                    raise HTTPException(413, f"Clip prea mare (max {MAX_BYTES // (1024 * 1024)} MB).")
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


@app.get("/uploads")
def list_uploads() -> dict:
    if not UPLOAD_DIR.exists():
        return {"clips": []}
    clips = sorted(
        (p for p in UPLOAD_DIR.iterdir() if p.is_file() and p.suffix.lower() in ALLOWED_EXT),
        key=lambda p: p.stat().st_mtime,
    )
    return {"clips": [{"file": p.name, "bytes": p.stat().st_size} for p in clips]}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html")


app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")
