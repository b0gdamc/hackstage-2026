# CrowdCut — context pentru Claude Code

Proiect pentru **Hackstage** (hackathon de vibe coding de 24h, entertainment), București, HALO Events (Romexpo), 12–13 decembrie 2026.
Organizator: Global Records Group (Global Records, Beach, Please!, NIBIRU, Selly Media Network, WBT, The Drop, Honua, Vidra).
Challenge ales: **Live & Festivals**.

Răspunde în română. Lucas e student la Calculatoare (UPB). Explică pas cu pas, câte un concept pe rând.

## Ideea (exact ce am trimis la înscriere)

> Vreau sa fac CrowdCut. La orice concert toata lumea filmeaza aceeasi piesa, fiecare din alt unghi, dar clipurile raman pierdute prin telefoane. Ideea e simpla: fanii isi urca filmarile, aplicatia le sincronizeaza dupa sunet, iar AI-ul alege la fiecare moment cel mai bun unghi (clar, nemiscat, cu artistul in cadru, cand se rupe publicul) si scoate un clip vertical gata de TikTok/Reels. E pentru echipele de content de la Beach, Please! si NIBIRU si pentru artisti: clipuri din fiecare show, vazute din public, fara sa mai trimiti echipa de filmare.

Fraza de spus la demo: **„Concertul, filmat din toate telefoanele publicului, montat automat de AI.”**

## Reguli Hackstage (nu le încălca)

- Tot codul proiectului se scrie **în timpul hackathonului**. Ideile, research-ul și planul pot fi pregătite dinainte.
- **Folosirea AI e obligatorie.** AI-ul trebuie să fie în produs, nu doar decor (Marius Iordache, CTO Bible Chat, e în juriu și se prinde imediat).
- Librăriile și framework-urile open-source sunt permise.
- La final proiectul trebuie să fie gata de jurizare. Doar finaliștii urcă pe scenă, cu demo live. Criteriile și durata demo-ului nu sunt publicate, așa că întreabă la kickoff.

## Principii de construcție

1. **Un singur flux care merge cap-coadă** bate zece funcții făcute pe jumătate. Construiește pentru demo, nu pentru scalare.
2. Tot ce nu apare în demo poate fi hardcodat (fără conturi, login sau bază de date complexă).
3. Demo-ul nu are voie să se blocheze: clipuri scurte (15–30 s), apeluri lente puse în cache, set de rezervă înregistrat dinainte.
4. Jurații participă: filmează cu telefoanele lor, scanează un cod QR, încarcă și văd rezultatul pe ecran.

## Arhitectura propusă (de validat la start)

Fluxul complet:

1. **Upload (web, pe mobil).** O pagină simplă deschisă prin QR, unde utilizatorul încarcă un video. Rulează pe laptop, expusă pe internet printr-un tunel (cloudflared sau ngrok).
2. **Extragerea sunetului.** Cu ffmpeg, mono, frecvență de eșantionare mică.
3. **Sincronizare.** Se calculează decalajul fiecărui clip față de o referință prin corelație încrucișată calculată cu FFT. Pe spectrul audio sau pe anvelopa onseturilor e mai robust decât pe semnalul brut. Rezultatul e o linie temporală comună.
4. **Segmentare.** Linia temporală se împarte în ferestre de 1,5–3 s, ideal aliniate pe beat (librosa beat tracking).
5. **Notarea fiecărui clip în fiecare fereastră:**
   - claritate (varianța laplacianului, cu OpenCV);
   - stabilitate (optical flow, sau diferența dintre cadre);
   - **model AI de vision** pe 1–2 cadre din fereastră: artistul e în cadru? cât de animat e publicul? (notă 0–10);
   - momentul de vârf al piesei, ca bonus (energia audio).
6. **Alegerea unghiului.** Cel mai bun clip din fiecare fereastră, cu o durată minimă de cadru, ca să nu taie prea des.
7. **Randare.** ffmpeg: decupare, crop vertical 9:16 (opțional urmărind subiectul), concatenare, sunetul de pe cel mai bun track audio.
8. **Pagina de rezultat.** Clipul final plus „ce unghi a ales AI-ul și de ce” (vizibil pentru juriu).

Stack sugerat: Python (FastAPI), ffmpeg, numpy/scipy, librosa, OpenCV, un API de vision (Claude, Gemini sau ce aveți), plus o pagină HTML simplă pentru upload. Cine construiește poate schimba stack-ul dacă știe altul mai bine.

## Riscuri cunoscute

- Wi-Fi-ul din sală e slab pentru upload video → clipuri scurte, compresie, set de rezervă.
- Sincronizarea poate da greș pe clipuri cu mult zgomot → testați devreme cu clipuri reale filmate în sală.
- Timpul de procesare → ținta e sub 2 minute pentru 3–4 clipuri de 20 s.
- Drepturile pe muzică și acordul fanilor: la pitch, menționează că Global Records e și label, și organizator de festival, și că upload-ul se face voluntar (aplicația NIBIRU există deja).

## Vezi și

- `PLAN.md`: timeline-ul de 24 de ore
- `CHECKLIST.md`: listele de evidență (bifează pe măsură ce le faci)
- `docs/JURIU.md`: cine judecă și ce îi interesează
- `docs/DEMO.md`: scenariul demo-ului
