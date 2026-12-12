# backend

Python 3.12. From `backend/`:

```
python -m venv .venv            # on long Windows paths use a short one, e.g. C:\Users\<you>\.venvs\crowdcut
.venv\Scripts\pip install -r requirements.txt
python -m tools.make_test_clips overlap   # also: spread, edge -> samples/synth/<scenario>/
python -m pipeline.sync --song ..\samples\synth\overlap\song_official.wav ..\samples\synth\overlap\cam1.mp4 ..\samples\synth\overlap\cam2.mp4
python -m pytest tests -q
```

ffmpeg is found via `FFMPEG` env var, PATH, or the winget install folder.

## Sync (`pipeline/sync.py`)
- With `--song` (official track): every clip is placed in song time, even clips from different moments that do not overlap each other. Use this in the demo.
- Without it: clips are chained through each other; strict, so a clip that cannot be placed safely is marked `unmatched` instead of being placed wrong.
- Each clip gets a status: `ok`, `unmatched`, `silent`, `no_audio`, `error`.

## Semi-real test (`tools/semi_real_test.py`)
Cuts a real concert recording into "phone" clips at known times (EQ, room echo, noise, 64k AAC) and reports the sync error per clip.
Tested with "Layal Abboud - Maimes Festival, Lebanon - August 8, 2017 (1).ogv" (Wikimedia Commons, CC BY-SA 4.0; not committed).
Result on 12 Dec: song mode worst error 4.6 ms on all 7 clips; chain mode places only clips with 6+ s clear overlap and flags the rest.

## Server (upload)

```
cd backend
uvicorn main:app --host 0.0.0.0 --port 8000
```

- `GET /`: upload page (`frontend/index.html`)
- `POST /upload`: one video per request (mp4/mov/m4v/webm/3gp/mkv, max 300 MB, checked by magic bytes). Saved atomically to `uploads/<time>-<id>_<name>.<ext>`.
- `GET /uploads`: list of clips received
- Env: `CROWDCUT_UPLOAD_DIR`, `CROWDCUT_MAX_MB`
