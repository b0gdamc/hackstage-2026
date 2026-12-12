# Scenariul demo-ului (de adaptat după durata anunțată)

1. **(10 s) Deschiderea:** „CrowdCut: concertul filmat din toate telefoanele publicului, montat automat de AI. Pentru echipele de content de la Beach, Please! și NIBIRU.”
2. **(20 s) Problema:** la orice show sunt mii de clipuri, toate pierdute prin telefoane, iar echipa de filmare nu poate fi peste tot.
3. **(60–90 s) Live:**
   - Pornim 20 de secunde dintr-o piesă pe boxă.
   - Rugăm 3–4 jurați să filmeze cu telefonul lor.
   - Ei scanează QR-ul și încarcă clipurile.
   - Pe ecran: clipurile se sincronizează, AI-ul notează unghiurile și apare clipul final 9:16.
4. **(20 s) De ce a ales AI-ul fiecare unghi:** arătăm notele.
5. **(15 s) Limita și pasul următor:** „Azi merge pe câteva clipuri. Pentru un festival întreg, procesarea se mută în cloud și se integrează în aplicația NIBIRU.”
6. **Final:** fraza de deschidere repetată.

**Planul B:** dacă pică Wi-Fi-ul sau upload-ul, rulăm pe setul filmat dinainte în sală. Planul C e înregistrarea de 60 de secunde.

## Pe laptop, înainte de scenă (5 minute)

1. Serverul, din `backend/`: `uvicorn main:app --host 127.0.0.1 --port 8000`
2. Tunelul, al doilea terminal, din `backend/`: `python -m tools.tunnel`
3. Setul de rezervă, dacă nu e deja încărcat: `python -m tools.demo_set <folder cu clipuri și piesă>`
4. Deschide http://localhost:8000/?rol=organizator, tab-ul „Live · QR”. QR-ul de pe ecran e mereu cel corect (adresa tunelului se schimbă la fiecare pornire).
5. Verifică în rezultat eticheta „Notat de AI”. Dacă lipsește, cheia Anthropic nu e în `.env`.

## Pe scenă, cu aplicația (4 minute)

| Timp | Ce arăți | Ce spui |
|---|---|---|
| 0:00 | Pagina de spectator pe ecranul mare | „CrowdCut: concertul filmat din toate telefoanele publicului, montat automat de AI.” |
| 0:20 | Tab-ul Festival: harta reacției, vârful de la Gemstone | „Organizatorul vede unde a explodat sala și deschide momentul.” (date demo, marcate) |
| 0:50 | Tab-ul Live: QR | Jurații filmează 20 s din piesa de pe boxă și urcă clipurile. |
| 1:50 | „Fă montajul” | Statusul live: sincronizez, AI-ul se uită la cadre, randez. |
| 2:30 | Rezultatul: video 9:16 + timeline | Click pe un cadru: „AI-ul a ales unghiul ăsta pentru că…” (motivul și notele). |
| 3:15 | Telefonul unui jurat: „Montajul tău” | „Fanul vede cât din montaj e unghiul lui și îl distribuie cu credit.” |
| 3:40 | Încheiere | Limita (câteva clipuri pe un laptop; la scară se mută în cloud) și fraza de deschidere. |

Durata montajului pe 4 clipuri de ~20 s: aproximativ 20 s, din care ~15 s AI-ul (prima rulare). A doua rulare pe aceleași clipuri e instantă (cache).

