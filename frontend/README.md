# frontend

`index.html` is the whole web app, served by `backend/main.py` at `/`. Design from the CrowdCut landing prototype (light glass theme).

Screens swap in place (no scroll, no URL change): home, "Cum merge", "Montajul", "Încarcă clipuri"; each has a back button. Mobile menu below 560 px.

- Încarcă clipuri: multiple videos to `POST /upload` one at a time, per-file progress, error and retry; checklist of all server clips (`GET /uploads`, other phones included); optional song (`GET/POST /songs`); "Fă montajul" calls `POST /process` and polls `GET /jobs/{id}`, showing the real stage and errors.
- Montajul: empty until a job is done; then the MP4 (`/jobs/{id}/video`), a timeline per clip from `result.windows` (chosen window vs. other candidates, tap for scores), segment list with mean scores, and clips left out with the reason.
- The hero phone and score card are labelled "Ilustrație": they are decoration, not results.
