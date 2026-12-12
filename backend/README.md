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
