# CrowdCut

Concertul filmat din toate telefoanele publicului, montat automat de AI.

Proiect construit la Hackstage 2026 (București, 12–13 decembrie), challenge-ul Live & Festivals.

## Ce face
1. Fanii scanează un QR și urcă clipurile filmate la concert.
2. Clipurile se sincronizează după sunet (corelație FFT pe 16 benzi de frecvență), pe piesa oficială.
3. Pentru fiecare moment (ferestre pe beat), fiecare unghi primește note:
   - claritate și stabilitate (OpenCV);
   - artist în cadru, public animat și calitatea cadrului (Claude vision, 0–10), plus un motiv scurt.
4. Se alege cel mai bun unghi pe fiecare moment, fără tăieturi prea dese, și se randează un clip vertical 9:16 cu sunetul piesei.
5. Pagina arată montajul și „de ce a ales AI-ul unghiul ăsta”.

Pornire, teste și contractul API: [`backend/README.md`](backend/README.md).
Regizorul AI și montajele din filmări reale de fani (Ye, Bruno Mars): [`regizor/README.md`](regizor/README.md). Interfața: [`frontend/README.md`](frontend/README.md).

**Video de demo** (1:08): [`docs/demo/crowdcut_demo.mp4`](docs/demo/crowdcut_demo.mp4). Trece prin upload, apoi prin consola organizatorului (ziua 3, Bruno Mars × ROSÉ), arată montajul AI și butoanele „Postează” și „Trimite artistului”.

## Echipa
- Bogdan (b0gdamc): motorul (sincronizare, notare AI, montaj)
- Lucas (LucasBondaret8): aplicația (upload, rezultat, QR) și demo-ul

Planul de lucru: [`PLAN-2-PERSOANE.md`](PLAN-2-PERSOANE.md)

## Unelte AI și biblioteci folosite
Cerință din regulament: biblioteci, componente open-source, unelte AI și ce părți sunt generate sau asistate de AI.

**AI în produs**
- Claude vision (`claude-opus-5-5`, API Anthropic, SDK `anthropic`): notează cadrele din fiecare moment (artist, public, cadru) și scrie motivul alegerii. Cod: `backend/pipeline/vision.py`. Răspunsurile sunt puse în cache pe disc. Fără cheie, motorul merge doar pe claritate și stabilitate.

**AI la dezvoltare**
- Claude Code (Claude Opus 5.5): a scris cea mai mare parte a codului (backend, frontend, teste), la cererea echipei, care a decis funcțiile, a verificat și a testat.

**Biblioteci open-source**
- Python: FastAPI, Uvicorn, NumPy, SciPy, librosa, OpenCV, segno (QR), pytest.
- Unelte: ffmpeg (audio, cadre, randare), cloudflared (tunel public pentru demo).
- Video-ul de demo: HyperFrames (HTML randat în video), Playwright (înregistrarea site-ului), GSAP (animații).
- Fonturi: Montserrat și Anton (Google Fonts).

**Conținut**
- Filmarea de test cu licență liberă: Layal Abboud, Maimes Festival 2017, de pe Wikimedia Commons (folosită doar local, la teste; nu e în repo).
- `frontend/demo/media/montaj_demo.mp4`: imagini generate cu AI, artist fictiv; marcat ca atare în aplicație.
- `docs/demo/crowdcut_demo.mp4`: înregistrare reală a machetei, montată cu Claude Code în HyperFrames. Sunetul din scena cu montajul e piesa APT. (Bruno Mars × ROSÉ), cu drepturi, folosită doar pentru jurizare.
- Interfața imită stilul aplicației Beach, Please! doar ca machetă de demo; nu folosește logo-ul sau materialele lor.
