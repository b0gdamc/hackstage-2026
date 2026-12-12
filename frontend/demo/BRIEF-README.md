# CrowdCut: brief pentru UI

Pachet pentru cine construiește interfața. Începe cu fișierul ăsta, apoi:

| Fișier | Ce găsești |
| --- | --- |
| `ECRANE.md` | fiecare ecran, pe roluri: ce arată, ce butoane are, ce text apare |
| `API.md` | contractul cu backend-ul: endpoint-uri și forma JSON-urilor |
| `DESIGN.md` | look & feel, componente, ton |
| `mock/` | date de test pe care UI-ul le poate folosi imediat, fără backend |
| `media/` | un montaj 9:16 demo și cadre de test |

## Ce e CrowdCut, într-o frază

**Publicul devine echipa de filmare a festivalului.** Fanii își urcă filmările de la concert. Aplicația le sincronizează după sunet, AI-ul alege cel mai bun unghi la fiecare moment și montează un clip vertical în stilul vizual al artistului. Organizatorul primește conținut din fiecare set, gata de postat, plus harta momentelor în care publicul s-a rupt.

Fraza de demo: **„Concertul, filmat din toate telefoanele publicului, montat automat de AI.”**

## Unde trăiește

Ca o **secțiune nouă în aplicația Beach, Please!** existentă. Restul aplicației (lineup, program, hartă, bilete) îl imităm doar cât să pară aplicația reală: ecrane statice, fără funcționalitate. Toată munca merge în secțiunea CrowdCut.

> Pentru demo, aspectul aplicației Beach, Please! îl copiem după capturi de ecran din aplicația reală. E o machetă pentru pitch-ul în fața celor de la Global Records, care dețin brandul. Nu o publicăm nicăieri ca aplicație reală.

## Două roluri

Același cont, alt rol. În demo comuți dintr-un switch în profil sau dintr-un buton ascuns.

### Spectator (fanul)
Dă 20 de secunde filmate și primește înapoi ceva mult mai bun:
1. **Încarcă** un clip: cameră sau galerie, cu acord explicit.
2. **„Clipul tău, upgradat”:** piesa întreagă din mai multe unghiuri, cu unghiul lui ca cadru principal și **sunet de studio** în loc de sunetul de telefon.
3. **Credit:** când unghiul lui intră în montajul oficial, primește notificare și apare tag-uit („filmat de @fan”).
4. **Recompense:** puncte în aplicație, clasamentul „cameraman-ul serii”, acces mai devreme la bilete, reduceri la merch, tragere la sorți pentru meet & greet.

### Organizator (echipa festivalului)
1. **Alege ziua**, apoi vede **artiștii** din ziua aceea, cu câte clipuri au venit de la public.
2. **Click pe artist:** vede **harta reacției**, adică linia de timp a setului cu vârfurile unde publicul s-a rupt și numele pieselor.
3. **Click pe un vârf sau o piesă** (demo: Gemstone): vede clipurile sincronizate din toate unghiurile și **montajul făcut automat de AI în stilul artistului**, cu explicația fiecărei tăieturi.
4. **Acțiuni:** **„Postează pe @beachplease”** și **„Trimite artistului”**. Plus descărcare.
5. Mai târziu: biblioteca de momente și raportul pentru sponsori. La pitch le prezentăm doar ca pași următori.

## Fluxul de demo pe scenă (prioritatea 1)

1. Pe ecranul mare: **organizator → ziua 5 (12 iulie 2026) → Don Toliver**.
2. Se vede harta reacției, cu vârful la **Gemstone**, pe care Don a cântat-o de 4 ori.
3. Click pe Gemstone: grila cu 20 de clipuri sincronizate, apoi montajul în stilul *OCTANE*, apoi „de ce a ales AI-ul fiecare unghi”.
4. **„Postează pe @beachplease”**: previzualizare cu descrierea scrisă de AI.
5. Momentul live: pe ecran apare **un cod QR**. Jurații filmează, încarcă de pe telefon (rolul spectator) și clipurile lor apar pe ecranul mare în câteva zeci de secunde.

## Ce e real și ce e mock

- **Real:** sincronizarea a 20 de clipuri cu Gemstone filmate de fani la Beach, Please! 2026, numărul de telefoane pe fiecare 10 s (`mock/moment_gemstone.json`), un montaj 9:16 cu explicațiile AI-ului (`mock/edit_sample.json`, `media/montaj_demo.mp4`, făcut din clipuri generate cu AI).
- **Mock:** lineup-ul complet pe zile, harta reacției pe tot setul de ~75 min, recompensele, profilul fanului. Sunt marcate cu `"_mock": true`.

## Prioritate pentru 24 h

1. Ecranele de organizator din fluxul de demo: zi → artist → hartă → moment → montaj → postează.
2. Upload de pe telefon prin QR (spectator), cu progres și ecran de „gata”.
3. Ecranul „clipul tău, upgradat” pentru spectator.
4. Restul (recompense, clasament, bibliotecă) e static sau mock.

## Tehnic, sugestie

- **Web app mobile-first**, ca să meargă direct din QR, fără App Store. React + Vite (+ Tailwind) sau ce știi tu mai bine.
- Organizatorul vede același app pe laptop sau proiector. Ecranele de organizator trebuie să arate bine și la 1280 px lățime.
- Backend-ul e Python (FastAPI) și servește aceleași rute ca în `API.md`. Până e gata, UI-ul citește din `mock/`.
