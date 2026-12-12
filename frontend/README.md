# frontend

CrowdCut app UI, served by `backend/main.py` at `/`. Own look in the festival palette (black, neon green, magenta for AI): full-width web layout on desktop, vertical app with a bottom tab bar on phones. No build step, no dependencies: plain ES modules.

- `index.html`: shell with the **Spectator / Organizator** switch. Phones (< 760 px) open the spectator side, laptops the organizer side; `?rol=spectator` or `?rol=organizator` forces one. The choice is remembered.
- `app/services.js`: the only place that decides real vs. demo data (see below).
- `app/organizer.js`: organizer flow, desktop first (min. 1280 px).
- `app/fan.js`: spectator flow, mobile first.
- `app/ui.js`, `app/styles.css`: DOM helpers (text only, no HTML injection) and the light glass theme.
- `demo/`: data and media from the UI brief (`mock/*.json`, `media/montaj_demo.mp4`, `media/thumbs/`).
- `classic.html`: the previous single-page app (upload + montage), kept working at `/static/classic.html`.

## Organizer flow
Festival → Ziua 5 → Don Toliver → reaction heatmap (bar per minute, magenta = peak, song labels, hover/tap for minute details) → Gemstone → three zones: synced angle grid with one shared time slider, AI montage with cut line + scored windows + "de ce" card (artist, public, cadru, claritate, stabilitate), artist style profile. Actions: "Postează pe @beachplease" and "Trimite artistului" open a preview and a confirmation; **both are simulations, nothing leaves the page**. "Descarcă" downloads the demo MP4.

Tab **Live · QR** is fully real: QR for the tunnel URL, clips arriving from phones (`GET /uploads`, refreshed every 4 s), optional song, "Fă montajul" (`POST /process`, polls `GET /jobs/{id}`), then the MP4 and a per-clip timeline with the real sharpness/stability scores.

## Spectator flow
Acasă → Încarcă (camera or gallery, concert picker, **mandatory consent checkbox** before "Trimite") → per-file progress, error and "Reîncearcă" → "Montajul tău": processing steps from the real job (`GET /jobs/latest`, polled every 2 s) → personal result: the MP4, "Unghiul tău apare de N ori", a timeline with the fan's segments in magenta, download and share. Clips uploaded from this phone are remembered in `localStorage` (`crowdcut.mine`).

## Real vs. demo
| Real (backend routes) | Demo data (`demo/mock`, labelled on screen) |
| --- | --- |
| upload, clip list, songs, montage job, status, MP4, QR, tunnel URL | festival lineup, set heatmap (Gemstone peak is real), Gemstone angle positions (real sync of 20 fan clips, authors anonymised), demo edit + "de ce" scores, style profile (format example), points, notifications, live banner |

- The brief's `/api/...` routes do not exist; `services.js` maps each screen to an existing route or to a mock file.
- `media/montaj_demo.mp4` is shown with "Imagini generate cu AI · artist fictiv" everywhere it appears.
- Consent is required in the UI before upload; the demo server does not store it yet (said on screen).
- Artist/public/cadru scores exist only in the demo edit. The live montage shows sharpness and stability only, until AI vision scoring is added.

## Macheta Beach, Please! × CrowdCut (`/bp`)
`bp.html` + `bp/`: site-ul Beach, Please! reconstruit ca decor (bara de sus, hero, line-up, pass-uri, VIP, FAQ), cu un tab nou **CrowdCut** în meniu. Doar tab-ul CrowdCut funcționează; restul arată un toast „machetă”. Nu folosește codul, logo-ul sau imaginile lor, e marcată „machetă de concept” și `noindex`.

- Acasă: hero cu montajul nostru APT în tentă verde, plus o bandă „NOU · CrowdCut”.
- `#crowdcut`: ce e CrowdCut, cum funcționează, momentele montate (Bruno Mars APT., Ye Homecoming, Ye Clique) din `regizor/data` (servit de backend la `/regizor`).
- `#crowdcut/<moment>`: player cu Montaj multi-unghi / Postare @beachplease / Pentru artist, linia de timp cu telefonul ales și „de ce unghiul ăsta” sincronizat cu video, stilul artistului, descrierea postării, mesajul pentru artist, creditele fanilor. „Postează” și „Trimite artistului” sunt simulări.
- `#crowdcut/urca` (fan): zonă mare cu „+” / drag & drop, alegerea show-ului, handle pentru tag, acord obligatoriu, apoi **upload real** (`POST /upload`, cu progres). Lângă: ce câștigă fanul (tag de la @beachplease, ajunge la artist, puncte).
- `#crowdcut/organizator`: clipuri urcate pe ore pe toată lățimea (5 zile), cutii pe zile cu creșterea față de ziua anterioară, artiștii zilei, apoi pagina artistului cu „Postează pe @beachplease” și „Trimite artistului” (popup cu emailul echipei, mesajul AI editabil și atașamentele). Cifrele sunt **date demo**; în Ziua 3, Ye și Bruno Mars × ROSÉ au montajele reale din `regizor/`.
- Module: `bp/core.js` (date comune), `bp/detail.js` (player, „de ce”, popup-uri), `bp/upload.js`, `bp/org.js`, `bp/bp.js` (decor și rutare).
- Fonturi: textul e Geist (Vercel, OFL), exact ca pe site-ul lor. Titlurile lor sunt ABC Gravity (Dinamo, comercial, nu se copiază), așa că folosim League Gothic (OFL) la wdth 90 cu un contur de 0,02em, care îi potrivește lățimea și grosimea. Ambele sunt în `bp/fonts/`, cu licențele.
- Fundalul de sus din tab-ul CrowdCut e un perete de clipuri reale ale fanilor (APT, Ye) care curge spre dreapta: `bp/wall.js` desenează în canvas 3 benzi video din `regizor/data/wall/` (generate cu `python regizor/tools/make_wall.py regizor/data/events regizor/data/wall`).
