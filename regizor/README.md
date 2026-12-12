# Regizorul AI (Lucas)

Al doilea motor CrowdCut, făcut separat de `backend/pipeline`. Face trei lucruri în plus:

1. **Filmări reale din mai multe surse.** Clipuri de fani de pe TikTok, găsite și triate cu AI: fără text, stickere sau montaje. Sunt sincronizate pe o singură linie temporală, chiar și pe sunet de stadion.
2. **Montaj multi-unghi** pe momentul ales, cu ritmul în funcție de artist (`--ritm lent|mediu|rapid`).
3. **Regizorul AI** (`pipeline/director.py`), care lucrează în patru pași:
   - caută pe web esteticul artistului;
   - face un profil de stil (grade, fonturi, tranziții permise);
   - planifică editul cu tranziții și blocuri de text;
   - randează două variante: `artist.mp4` (curat, pentru „Trimite artistului”) și `postare.mp4` (cu titlu, credite pentru fani și end card, pentru „Postează pe …”).

   Tipografia și tranzițiile urmează un manual de meserie făcut tot de AI din research (`data/styles/_meserie.json`): ierarhie, zone sigure TikTok/Reels, tracking, umbră și scrim în loc de contur, text pe beat, majoritatea tăieturilor seci. Regulile care se pot verifica sunt impuse în cod (`enforce_craft`).

## Ce e gata pentru UI

| Moment | Montaj multi-unghi | Edit pentru postare | Edit pentru artist |
|---|---|---|---|
| Ye – Homecoming (intrarea, Soldier Field) | `data/events/ye_intro/out/montaj.mp4` | `data/events/ye_intro/out/director/postare.mp4` | `.../director/artist.mp4` |
| Ye – momentul „Clique” | `data/events/ye_clique/out/montaj.mp4` | – | – |
| Bruno Mars × ROSÉ – APT. (SoFi, 13.07.2025) | `data/events/apt/out/montaj.mp4` | `data/events/apt/out/director/postare.mp4` | `.../director/artist.mp4` |

Toate sunt 1080×1920, de câte ~30 s.

Datele pentru ecrane:
- `out/raport.json` conține:
  - `interval` și `tempo_bpm`;
  - `cadre[]`: ce telefon a fost ales, între `t0` și `t1`, și `de_ce`;
  - `ferestre[].note`: nota fiecărui unghi pe fiecare fereastră (`total`, `cadru`, `motiv` etc.). Din ele se face ecranul „ce unghi a ales AI-ul și de ce”.
- `out/ai/*_sheet.jpg` sunt foile de cadre pe care le-a văzut AI-ul, iar `out/ai/*.json` notele lui.
- `out/director/plan.json` conține:
  - `cadre[]`: tranziția și efectul pe fiecare tăietură;
  - `blocuri_randate[]`: textele de pe ecran, cu momentele de intrare și ieșire;
  - `descriere_postare` și `hashtaguri`, pentru ecranul de postare;
  - `mesaj_artist`, pentru ecranul de trimis artistului;
  - `explicatie`: de ce a regizat așa.
- `out/director/cadre.jpg` arată cadrele montajului, numerotate.
- `data/styles/<artist>.json` conține research-ul (notițe plus surse) și profilul de stil: `estetic`, `paleta`, `tipografie`, `tranzitii`. Se poate folosi pentru un ecran „stilul artistului”.
- `credits.json` leagă fiecare clip de handle-ul fanului care l-a filmat.

## Rulare

Totul se rulează din folderul `regizor/`, cu Python 3.11+ și ffmpeg în PATH.

Instalarea și configurarea:

```
pip install -r requirements.txt
cp .env.example .env      # ANTHROPIC_API_KEY (și APIFY_TOKEN doar pentru scraping)
```

Montajul multi-unghi pe intervalul 78–110 s de pe linia temporală:

```
python -m pipeline.run data/events/apt 78 110
```

Regizorul AI (research, stil, plan, randare):

```
python -m pipeline.director data/events/apt --artist "Bruno Mars" --song "APT." \
    --context "with ROSÉ, BLACKPINK Deadline tour, SoFi Stadium LA, July 13 2025"
```

Doar randare din `plan.json` deja salvat, fără apeluri AI (cam 1 minut):

```
python -m pipeline.director data/events/apt --artist "Bruno Mars" --song "APT." --rerender
```

Dacă API-ul nu răspunde (rețea, credit), regizorul folosește un plan de rezervă făcut doar din regulile de meserie, așa că demo-ul nu se blochează.

## De știut

- **Fonturile** se iau din `C:/Windows/Fonts` (Bahnschrift, Segoe UI, Bodoni etc.). Pe Mac sau Linux trebuie schimbat `FONT_DIR` în `pipeline/director.py`.
- **Clipurile APT** din `data/events/apt/raw/` sunt comprimate la 540×960 și tăiate la 70–120 s de pe linia temporală, ca repo-ul să rămână mic: 25 de clipuri, iar 24 de telefoane acoperă momentul montat. Pipeline-ul le resincronizează din sunet. Notele AI din `out/ai` sunt pentru clipurile originale 1080p, așa că o rulare nouă le refă.
- **Clipurile Ye** (`raw/`) sunt cele originale.
- **Proveniență:** sunt filmări publice de fani de pe TikTok. Handle-urile lor apar în `credits.json` și în creditele din `postare.mp4`. Repo-ul trebuie să rămână privat, iar la pitch spunem că în aplicația reală upload-ul e voluntar.
- **Scraping:** `tools/apify_tiktok.py` caută, `tools/filter_covers.py` face triajul AI al copertelor, `tools/fetch_apify_videos.py` descarcă. În `data/scrape/<artist>/` sunt doar candidații, triajul, alegerea și decalajele de sincronizare. Răspunsurile brute Apify nu sunt incluse, pentru că au URL-uri cu token.
