# CrowdCut: planul pe 24h, pentru 2 persoane

## Context
- Ideea din `crowdcut.zip`: fanii urcă clipurile filmate la concert, aplicația le sincronizează după sunet, AI-ul alege cel mai bun unghi și scoate un clip vertical 9:16.
- Challenge: Live & Festivals
- Lucrul începe pe 12 decembrie la 10:00.
- **Predarea e pe 13 decembrie la 10:00.**
- Demo-urile încep pe 13 decembrie la 11:00.
- Criteriile sunt cunoscute:
  - Impact 30%
  - Funcționalitate 25%
  - Originalitate 20%
  - Aplicabilitate 15%
  - Prezentare 10%
- Demo: 4 minute plus 3 minute de întrebări.
- Repo: github.com/b0gdamc/hackstage-2026 (privat). Lucas e invitat.
- Pe laptop:
  - există: Python 3.12;
  - lipsesc: ffmpeg și cloudflared.

## Roluri
- **Bogdan (cu Claude): motorul**
  - sincronizarea, notarea AI, montajul video
  - fișiere: `backend/pipeline/`
- **Lucas: aplicația și demo-ul**
  - pagina de upload, pagina de rezultat, QR, tunelul, clipurile de test, pitch-ul
  - fișiere: `frontend/`, `docs/`
- Fiecare lucrează în folderul lui, ca să nu vă suprascrieți.
- Commit și push des, la fiecare pas care merge.

## Etapa 0: 10:00–10:45, start (amândoi)
- Copiez în repo planul din zip (`CLAUDE.md`, `PLAN.md`, `CHECKLIST.md`, `docs/`, `.gitignore`), fără cod.
- Instalez ffmpeg și cloudflared (winget).
- Creez structura:
  - `backend/` (FastAPI)
  - `frontend/` (HTML simplu)
  - `samples/`
- Lucas: acceptă invitația, apoi face `git clone`.
- Lucas: filmează 4 clipuri de 20 s cu aceeași piesă din 4 unghiuri, în sală.

## Etapa 1: 10:45–14:00, piesele separat
- **Bogdan**
  - Extrage audio cu ffmpeg (mono, 8–16 kHz).
  - Sincronizează 2 clipuri prin corelație FFT pe anvelopa onseturilor.
  - Gata când 2 clipuri sunt sincronizate corect.
- **Lucas**
  - Face pagina de upload pentru mobil (un buton și o bară de progres).
  - Face endpoint-ul FastAPI `POST /upload`, care salvează în `uploads/`.
  - Gata când un clip urcat de pe telefon ajunge pe laptop.

## Etapa 2: 14:00–17:00, primul clip cap-coadă (MILESTONE 1)
- **Bogdan**
  - Sincronizează 3–4 clipuri.
  - Împarte în ferestre de 2 s.
  - Dă note simple: claritate (laplacian) și stabilitate (diferența dintre cadre).
  - Randează cu ffmpeg (concat).
- **Lucas**
  - Face endpoint-ul `POST /process`, care pornește motorul.
  - Face pagina de rezultat care redă clipul final.
- **Amândoi:** leagă upload, montaj și rezultat. Commit „milestone 1”.

## Etapa 3: 17:00–21:00, AI-ul (cea mai importantă etapă pentru juriu)
- **Bogdan**
  - Folosește Claude vision pe 1–2 cadre din fereastră: artistul e în cadru și cât de animat e publicul (nota 0–10).
  - Pune cache pe răspunsuri.
  - Alege unghiul cu o durată minimă de cadru.
  - Face crop 9:16.
  - Folosește sunetul de pe cel mai bun track.
- **Lucas**
  - Pe pagina de rezultat, afișează „De ce a ales AI-ul unghiul ăsta”: timeline colorat pe clipuri, cu notele.
  - Adaugă un status live („sincronizez…”, „AI notează…”).

## Etapa 4: 21:00–00:00, telefonul juriului
- **Lucas**
  - Expune pagina pe internet cu tunel cloudflared.
  - Generează un QR pe ecran.
  - Testează de pe date mobile, nu de pe Wi-Fi.
- **Bogdan**
  - Ținta: sub 2 minute pentru 4 clipuri de 20 s.
  - Comprimă clipurile la upload.
  - Repară bug-urile.

## Etapa 5: 00:00–04:00, somn pe rând
- Bogdan doarme 00–02, Lucas doarme 02–04.
- Cine e treaz testează și repară doar bug-uri. Nu adaugă funcții noi.

## Etapa 6: 04:00–07:00, test real
- Amândoi filmați aceeași piesă din 4 unghiuri și rulați totul de 3 ori la rând.
- Bogdan repară sincronizarea pe clipurile cu zgomot.
- Lucas face design curat și titlul „CrowdCut”.

## Etapa 7: 07:00–09:00, FREEZE, după care nimic nou
- **Bogdan**
  - Pregătește setul de rezervă: clipuri plus rezultat deja randat.
  - Scrie README-ul, inclusiv lista de unelte AI și ce a fost generat cu AI (obligatoriu din regulament).
- **Lucas**
  - Înregistrează 60 s de ecran ca rezervă.
  - Face slide-urile, max 4.

## Etapa 8: 09:00–10:00, predarea
- Push final.
- Dați acces de citire pe repo juriului și organizatorului.
- Trimiteți link-ul **înainte de 10:00**.
- Repetați pitch-ul de 3 ori, pe cronometru (4 minute).

## Funcții extra (decise pe 12 decembrie)
- **Sunetul oficial:** montajul folosește audio-ul oficial al piesei, sincronizat, nu sunetul de pe telefon (Bogdan, Etapa 3).
- **Rezultat progresiv:** statusul și notele apar în timp ce AI-ul lucrează, nu doar la final (Lucas, Etapa 3).
- **Stiluri de montaj din aceleași clipuri** (după Etapa 3, înainte de freeze):
  - „Hype”: tăieturi dese, publicul în cadru
  - „Artist”: doar artistul în cadru
  - „Fan POV”: tăieturi rare, cadre lungi
  - Bogdan: ponderi diferite la notare pentru fiecare stil.
  - Lucas: butoane pentru stil pe pagina de rezultat.
- **Doar dacă rămâne timp:**
  - subtitrare automată cu versurile;
  - credit pentru fani pe clip („filmat de @x, @y”);
  - highlight automat (cele mai bune 10 s).

## Dacă rămâneți fără timp, păstrați în ordinea asta
- 1. Sincronizarea și montajul care merg
- 2. Notarea AI vizibilă pe ecran
- 3. Upload-ul de pe telefon prin QR
- 4. Crop inteligent, design (opțional)

## Verificare
- După fiecare etapă: 4 clipuri din `samples/` dau un clip final 9:16 redat pe pagină.
- Final: un telefon pe date mobile scanează QR-ul, urcă clipul și vede rezultatul în sub 2 minute.
- Rulează de 3 ori la rând fără erori.
