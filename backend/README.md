# backend

Python 3.12. From `backend/`:

```
python -m venv .venv            # on long Windows paths use a short one, e.g. C:\Users\<you>\.venvs\crowdcut
.venv\Scripts\pip install -r requirements.txt
python -m tools.make_test_clips quality   # also: overlap, spread, edge -> samples/synth/<scenario>/
python -m pipeline.sync --song ..\samples\synth\quality\song_official.wav ..\samples\synth\quality\cam1.mp4 ..\samples\synth\quality\cam2.mp4
python -m pipeline.run ..\samples\synth\quality\cam1.mp4 ..\samples\synth\quality\cam2.mp4 ..\samples\synth\quality\cam3.mp4 --song ..\samples\synth\quality\song_official.wav --out ..\renders\cli
python -m pytest tests -q        # 37 tests; they generate their own synthetic clips (about 45 s)
```

`quality` scenario: cam1 sharp and stable, cam2 blurred, cam3 shaky; the montage must use cam1.

ffmpeg is found via `FFMPEG` env var, PATH, or the winget install folder.

## Sync (`pipeline/sync.py`)
- With `--song` (official track): every clip is placed in song time, even clips from different moments that do not overlap each other. Use this in the demo.
- Without it: clips are chained through each other; strict, so a clip that cannot be placed safely is marked `unmatched` instead of being placed wrong.
- Each clip gets a status: `ok`, `unmatched`, `silent`, `no_audio`, `error`.

## Semi-real test (`tools/semi_real_test.py`)
Cuts a real concert recording into "phone" clips at known times (EQ, room echo, noise, 64k AAC) and reports the sync error per clip.
Tested with "Layal Abboud - Maimes Festival, Lebanon - August 8, 2017 (1).ogv" (Wikimedia Commons, CC BY-SA 4.0; not committed).
Result on 12 Dec: song mode worst error 4.6 ms on all 7 clips; chain mode places only clips with 6+ s clear overlap and flags the rest.

## Engine (`pipeline/`)

- `score.py`: per clip, 6 frames/s at 320 px: sharpness (Laplacian variance) and shake (phase correlation).
- `edit.py`: windows on the song's bars (beat tracking) or a 2 s grid, frame-aligned; Viterbi pick per window with a switch penalty; windows nobody filmed are skipped.
- `render.py`: one ffmpeg call, 720x1280 (9:16), H.264 + AAC; audio = official song if given, else each segment's own clip audio.
- `run.py`: `run_pipeline(clip_paths, song=None, out_dir=..., progress=cb) -> dict` (also writes `result.json`); raises `PipelineError` with a Romanian message meant for the user.

## Server

```
cd backend
uvicorn main:app --host 0.0.0.0 --port 8000
```

Open http://localhost:8000. Data folders (repo root, gitignored): `uploads/`, `songs/`, `renders/<job_id>/`.
Env: `CROWDCUT_UPLOAD_DIR`, `CROWDCUT_SONG_DIR`, `CROWDCUT_RENDER_DIR`, `CROWDCUT_MAX_MB` (default 100: Cloudflare tunnels reject bodies over 100 MB), `CROWDCUT_PUBLIC_URL` (override the QR address).
Jobs run one at a time in a background thread. Job state is in memory: a restart forgets jobs (files stay on disk).

### Endpoints

| Method | Path | Request | Response |
|---|---|---|---|
| GET | `/` | | web app (`frontend/index.html`) |
| POST | `/upload` | multipart `file` (mp4/mov/m4v/webm/3gp/mkv, checked by magic bytes) | `201 {id, file, bytes}`; `415` wrong type, `413` too big, `400` empty |
| GET | `/uploads` | | `{clips: [{file, bytes}]}` |
| POST | `/songs` | multipart `file` (wav/mp3/m4a/aac/flac/ogg) | `201 {id, file, bytes}` |
| GET | `/songs` | | `{songs: [{file, bytes}]}` |
| POST | `/process` | JSON `{clips: [file, ...], song: file or null}`, names from `/uploads` and `/songs`, max 12 clips | `202 {job_id, status: "queued"}`; `400` bad name or empty list, `404` unknown file |
| GET | `/jobs/{job_id}` | | job object (below); `404` unknown |
| GET | `/jobs/latest` | | newest job, same shape (used by the fan result screen and the Live screen); `404` none yet |
| GET | `/jobs/{job_id}/video` | | `video/mp4` when done, else `404` |
| GET | `/public-url` | | `{url}`: tunnel address from `tunnel_url.txt`, or `null` |
| GET | `/qr.svg` | | QR code (SVG) of that address; `404` when no tunnel |
| GET | `/health` | | `{ok: true}` |

Clip and song names must match a file the server stored exactly; paths are never accepted.

Job object:

```
{
  "job_id": "3ba635408741", "status": "queued|running|done|error",
  "stage": "queued|sync|analyze|choose|render|done", "progress": 0.0-1.0,
  "clips": [...], "song": "..." or null, "error": "<Romanian message>" or null,
  "video_url": "/jobs/<id>/video",            # only when done
  "result": {                                 # only when done
    "duration_s": 16.97, "reference": "song" or "<anchor clip>", "grid": "beats" or "fixed",
    "clips":    [{file, status: ok|unmatched|silent|no_audio|error, start_s, duration_s, score, message, used_s}],
    "windows":  [{t0, t1, chosen: file or null, scores: {file: {score, sharpness_n, stability_n, sharpness, shake}}}],
    "segments": [{file, t0, t1, src_t0, src_t1}],
    "warnings": [...], "timings": {sync, analyze, choose, render, total}
  }
}
```

`t0`/`t1` are timeline seconds (song time when a song is given); `src_t0`/`src_t1` are seconds inside the clip.
`score`, `sharpness_n`, `stability_n` are 0..1, normalized over the whole job.

### Demo with phones (tunnel + QR)

Two terminals, both in `backend/`:

```
uvicorn main:app --host 127.0.0.1 --port 8000
python -m tools.tunnel
```

`tools/tunnel.py` starts a Cloudflare quick tunnel (no account), prints the public `https://<random>.trycloudflare.com`
address and writes it to `tunnel_url.txt`. On the laptop, open http://localhost:8000 and go to "Încarcă clipuri":
the QR card shows that address (it is shown only on localhost). Phones scan it, upload, and their clips appear in
the list within 4 s; press "Bifează toate", pick the song, "Fă montajul".

- The address changes on every tunnel start. Anyone who has it can upload: stop the tunnel (Ctrl+C) after the demo.
- Max 100 MB per clip through the tunnel: film 15-30 s in 1080p, not 4K.
- Tested 12 Dec: upload, process and video download through the tunnel; 5 MB upload in about 5 s.

### Manual end-to-end check (no phone needed)

```
cd backend
uvicorn main:app --port 8000
# second terminal, from the repo root (after: python -m tools.make_test_clips quality):
curl -F "file=@samples/synth/quality/cam1.mp4" localhost:8000/upload
curl -F "file=@samples/synth/quality/cam2.mp4" localhost:8000/upload
curl -F "file=@samples/synth/quality/cam3.mp4" localhost:8000/upload
curl -F "file=@samples/synth/quality/song_official.wav" localhost:8000/songs
```

Then open http://localhost:8000, go to "Încarcă clipuri", tick the clips, pick the song, press "Fă montajul".
Expected: about 3 s, the "Montajul" screen opens, cam1 is used for 16 s, cam2 (blurred) is never used.

## AI vision (Claude)

`pipeline/vision.py` trimite, pentru fiecare moment filmat de cel puțin 2 telefoane, câte un cadru din fiecare unghi la Claude (`claude-opus-5-5`). Primește note 0–10 pentru artist, public și cadru, plus un motiv. Notele intră 60% în scorul final, restul e claritate și stabilitate.

- Pornit automat când există `ANTHROPIC_API_KEY` (în mediu sau în `.env` din rădăcina repo-ului, după `.env.example`). După `ant auth login`: `CROWDCUT_VISION=on`.
- `CROWDCUT_VISION=off` îl oprește. Testele îl opresc mereu (`tests/conftest.py`) și folosesc un client fals.
- Cache: `renders/.vision_cache/` (alt folder: `CROWDCUT_VISION_CACHE`). Același clip refăcut nu mai costă nimic.
- Dacă API-ul nu răspunde, momentul respectiv se alege doar după claritate și stabilitate, iar rezultatul are un avertisment.
- Rezultatul jobului are `ai: {used, windows, calls, cached}`; ferestrele au `artist`, `public`, `cadru`, `motiv`, `score_cv`.

## Set de rezervă (fără Wi-Fi)

```
python -m tools.demo_set ../samples/synth/quality          # sau folderul cu filmările voastre + piesa
```

Copiază clipurile în `uploads/` și piesa în `songs/` (prefix `demo_`), apoi randează o dată montajul în `renders/demo_backup/crowdcut.mp4`. În tab-ul Live apar imediat, gata de „Fă montajul”. `--no-render` doar copiază.

