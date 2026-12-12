# backend

Python 3.12. From `backend/`:

```
python -m venv .venv            # on long Windows paths use a short one, e.g. C:\Users\<you>\.venvs\crowdcut
.venv\Scripts\pip install -r requirements.txt
python -m tools.make_test_clips # 4 synthetic clips + truth.json in samples/synth/
python -m pipeline.sync ..\samples\synth\cam1.mp4 ..\samples\synth\cam2.mp4 ..\samples\synth\cam3.mp4 ..\samples\synth\cam4.mp4
python -m pytest tests -q
```

ffmpeg is found via `FFMPEG` env var, PATH, or the winget install folder.
