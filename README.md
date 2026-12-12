# CrowdCut

**Concertul, filmat din toate telefoanele publicului, montat automat de AI.**

Hackstage 2026 (București, 12–13 decembrie) · challenge **Live & Festivals** · echipa: Bogdan și Lucas

[![Video de demo CrowdCut, 1:08](docs/demo/thumbnail.jpg)](https://cdn.jsdelivr.net/gh/b0gdamc/hackstage-2026@c4c3579f87162bfa4a83513a7bd60c0df21efa0f/docs/demo/video-demo.mp4)

▶ **[Vezi video-ul de demo (1:08)](https://cdn.jsdelivr.net/gh/b0gdamc/hackstage-2026@c4c3579f87162bfa4a83513a7bd60c0df21efa0f/docs/demo/video-demo.mp4)**: upload de fan, consola organizatorului (ziua 3, Bruno Mars × ROSÉ), montajul AI și butoanele „Postează” / „Trimite artistului”. Fișierul e și în repo: [`docs/demo/video-demo.mp4`](docs/demo/video-demo.mp4).

---

## Pe scurt

**Problema.** La orice concert, mii de oameni filmează aceeași piesă din unghiuri diferite. Clipurile rămân pierdute prin telefoane.

**Soluția.** Fanii își urcă filmările. CrowdCut le sincronizează după sunet, iar AI-ul alege la fiecare moment cel mai bun unghi. Rezultatul e un clip vertical gata de TikTok/Reels, montat în stilul artistului, cu credit pentru fiecare fan care a filmat.

**Pentru cine.** Echipele de content ale festivalurilor (Beach, Please!, NIBIRU) și artiștii: clipuri din fiecare show, văzute din public, fără o echipă de filmare.

## Cum funcționează

```
 Fanii urcă clipuri ──► Sincronizare după sunet ──► AI-ul notează fiecare unghi ──► Alege cel mai bun ──► Regizorul AI montează
   (pagină mobilă,        (corelație FFT pe 16          (claritate, stabilitate,        unghi pe fiecare      vertical 9:16, în stilul
    cu acord)              benzi, pe piesa oficială)     artist în cadru, public)        beat                  artistului, cu credite
```

1. **Upload.** Fanul trage clipul în pagină, alege show-ul, își lasă handle-ul și bifează acordul.
2. **Sincronizare.** Fiecare clip e pus pe linia temporală a piesei, după sunet (eroare sub 5 ms la testele noastre).
3. **Notare.** Pe fiecare fereastră de pe beat, fiecare unghi primește note:
   - claritate și stabilitate, cu OpenCV;
   - artist în cadru, public și calitatea cadrului, cu Claude vision (0–10), plus motivul alegerii.
4. **Alegere.** Pe fiecare fereastră e ales cel mai bun unghi, fără tăieturi prea dese.
5. **Regizorul AI.** Caută pe web estetica artistului, face un profil de stil și planifică editul (tranziții, text pe beat). Randează două variante: una curată, pentru artist, și una pentru postare, cu titlu și credite.
6. **Organizatorul** vede tot festivalul: clipuri urcate oră cu oră, zilele, artiștii și montajele gata de postare. Dintr-un click le postează pe contul festivalului sau le trimite artistului.

## Unde e AI-ul

| Pas | Ce face AI-ul | Cod |
|---|---|---|
| Notarea unghiurilor | Claude vision se uită la cadrele fiecărui telefon: artistul e în cadru? cât de animat e publicul? e un cadru bun? Notă 0–10 și motivul. | `backend/pipeline/vision.py`, `regizor/pipeline/vision.py` |
| Stilul artistului | Claude cu web search caută estetica artistului și scrie un profil de stil: paletă, tipografie, tranziții. | `regizor/pipeline/director.py`, `regizor/data/styles/` |
| Planul de montaj | Claude planifică tăieturile, tranzițiile și textele, apoi scrie descrierea postării și mesajul pentru artist. | `regizor/pipeline/director.py` → `out/director/plan.json` |
| Triajul filmărilor | Claude elimină clipurile cu text, stickere sau montaje (la clipurile publice de test). | `regizor/tools/filter_covers.py` |

Fără cheie API, motorul merge doar pe claritate și stabilitate, iar regizorul folosește un plan de rezervă. Demo-ul nu se blochează.

## Ce vezi în aplicație

Macheta **Beach, Please! × CrowdCut** (`/bp`): site-ul festivalului, reconstruit ca decor, cu un tab nou **CrowdCut**.

| Pagina | Ce arată | Real sau demo |
|---|---|---|
| `#crowdcut` | Ce e CrowdCut și momentele montate din public (Bruno Mars × ROSÉ „APT.”, Ye) | Montaje reale, din filmări de fani |
| `#crowdcut/<moment>` | Montajul, „de ce unghiul ăsta” sincronizat cu video-ul, stilul artistului, creditele fanilor | Real (`regizor/data/`) |
| `#crowdcut/urca` | Upload pentru fan, cu acord obligatoriu și progres | **Upload real** (`POST /upload`) |
| `#crowdcut/organizator` | Clipuri pe ore și zile, artiștii zilei, apoi „Postează pe @beachplease” și „Trimite artistului” | Cifrele sunt demo; montajele din ziua 3 sunt reale. Postarea și trimiterea sunt simulări. |

Mai sunt și aplicația CrowdCut separată (`/`, cu fan și organizator) și ecranul Live cu QR (upload de pe telefoane și montaj pe loc).

## Pornire rapidă

Ai nevoie de Python 3.12 și ffmpeg.

```
cd backend
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000
```

Deschide http://localhost:8000/bp. Cheia Claude (`ANTHROPIC_API_KEY`) se pune în `.env` (vezi `.env.example`) și e opțională pentru demo.

Detalii:
- [`backend/README.md`](backend/README.md): motorul, testele (37) și API-ul;
- [`regizor/README.md`](regizor/README.md): regizorul AI și montajele din filmări reale;
- [`frontend/README.md`](frontend/README.md): interfața și macheta `/bp`.

## Structura repo-ului

| Folder | Ce conține |
|---|---|
| `backend/` | Serverul FastAPI și motorul: sincronizare, notare (OpenCV + Claude vision), alegerea unghiurilor, randare 9:16, teste |
| `regizor/` | Regizorul AI: montaj multi-unghi pe filmări reale de fani, research de stil, plan de edit, randare, plus datele momentelor (APT, Ye) |
| `frontend/` | Interfața: macheta Beach, Please! × CrowdCut (`bp.html`, `bp/`) și aplicația CrowdCut (`index.html`, `app/`) |
| `docs/` | Video-ul de demo, scenariul demo-ului și notițe despre juriu |
| `samples/` | Instrucțiuni pentru clipurile de test |

## Echipa
- **Bogdan** (b0gdamc): motorul (sincronizare, notare AI, montaj)
- **Lucas** (LucasBondaret8): aplicația, regizorul AI și demo-ul

Planul de lucru: [`PLAN-2-PERSOANE.md`](PLAN-2-PERSOANE.md)

## Unelte AI și biblioteci folosite
Cerință din regulament: biblioteci, componente open-source, unelte AI și ce părți sunt generate sau asistate de AI.

**AI în produs**
- Claude (`claude-opus-5-5`, API Anthropic, SDK `anthropic`):
  - vision pentru notarea cadrelor;
  - web search pentru stilul artistului;
  - planul de montaj și textele.

  Detalii în tabelul „Unde e AI-ul”. Răspunsurile sunt puse în cache pe disc.

**AI la dezvoltare**
- Claude Code (Claude Opus 5.5) a scris cea mai mare parte a codului (backend, frontend, regizor, teste) și a montat video-ul de demo. A lucrat la cererea echipei: noi am decis funcțiile, am verificat și am testat.

**Biblioteci open-source**
- Python: FastAPI, Uvicorn, NumPy, SciPy, librosa, OpenCV, segno (QR), pytest.
- Unelte: ffmpeg (audio, cadre, randare), cloudflared (tunel public pentru demo).
- Video-ul de demo: Playwright (înregistrarea site-ului), HyperFrames și GSAP (montaj și animații).
- Fonturi:
  - Geist și League Gothic (OFL), în macheta `/bp` și în video;
  - Montserrat și Anton (Google Fonts), în aplicația CrowdCut.

**Conținut și drepturi**
- Filmările de concert din `regizor/data/` sunt filmări publice de fani de pe TikTok, folosite doar ca demo. Handle-urile fanilor apar în `credits.json` și în creditele montajelor. În aplicația reală, upload-ul se face voluntar, cu acord.
- În scena cu montajul, video-ul de demo conține piesa „APT.” (ROSÉ & Bruno Mars). E folosită doar pentru jurizare.
- Filmarea de test cu licență liberă: Layal Abboud, Maimes Festival 2017, de pe Wikimedia Commons (folosită doar local, la teste; nu e în repo).
- `frontend/demo/media/montaj_demo.mp4` conține imagini generate cu AI, cu un artist fictiv, și e marcat ca atare în aplicație.
- Macheta imită stilul site-ului Beach, Please! doar ca decor de demo. E marcată „machetă de concept” și nu folosește codul, logo-ul sau fonturile lor licențiate.
