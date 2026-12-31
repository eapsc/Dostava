# Dnevnik odluka i testiranja

## 1. Ključne odluke u projektu

1. **Odabir stvarnog skupa podataka i skladišta:**
   - Umjesto isključivo sintetičkih podataka, odabrane su **24 stvarne lokacije marketa „Mega Diskont“** širom BiH sa centralnim depoom u **Brčkom** (`lokacije.py`).
   - Za udaljenosti i trajanja vožnje korišten je javni **OSRM API** (`/table/v1/driving/`) umjesto vazdušne udaljenosti, a asimetrične matrice su keširane u `bih_matrix.json` radi ponovljivosti.

2. **Modeliranje skupa vozila i ograničenja pristupa:**
   - Definisano je **6 vozila u 3 tipa**: `Kamion-1..3` (kapacitet 35, 150 KM, 1.8 KM/km, faktor brzine 1.25), `Kombi-1..2` (kapacitet 24, 75 KM, 1.1 KM/km, faktor brzine 1.05) i `Auto-1` (kapacitet 16, 50 KM, 0.7 KM/km, faktor brzine 0.90).
   - Uvedena su *site-dependent* ograničenja pristupa (npr. za uža mjesta poput Sižja, Špionića, Ljubača i Gornjih Dubrava dozvoljena su samo manja vozila).

3. **Ispravka faktora brzine i funkcije cilja:**
   - Uočeno je i ispravljeno računanje vremena vožnje po vozilu množenjem trajanja iz matrice sa faktorom brzine (`duration_min[u][v] * f`) te dosljedno računanje troška (`fixed_cost + leg_km * cost_per_km`) u `data.py`, `solver.py` i `evaluate.py`.

4. **Nezavisna validacija i dva algoritma:**
   - Svako rješenje oba solvera (**Google OR-Tools + GLS** u `solver.py` i vlastito **Simulirano taljenje** u `sa_solver.py`) prolazi kroz nezavisni validator (`ValidationReport` u `evaluate.py`).

5. **Minimalistički interfejs u `app.py`:**
   - Web aplikacija u Streamlitu i Foliumu namjerno je pojednostavljena na ono što je ključno za demonstraciju: izbor `seed`-a i vremenskog limita, uporedni prikaz algoritama, tabela rasporeda dolazaka i interaktivna mapa ruta.


## 2. Dnevnik testiranja

### Inicijalni test i otklanjanje grešaka (BiH instanca)
- **Početno stanje (prije ispravke faktora brzine):** `seed=42` je dao dopustivo rješenje (`24/24` usluženih marketa, `988.45 km`, `1266.5 min`), dok su *seed*-ovi `101–404` bili nedopustivi zbog kašnjenja.
- **Nakon ispravke (`* f` i funkcije cilja):** oba algoritma postižu **100% dopustivost** na inicijalnim BiH testnim *seed*-ovima.

### Solomon benchmark testiranje (`benchmarks.py`, podskup `15/15` kupaca)
- Testirani su `C101`, `C201`, `R101`, `R201`, `RC101` i `RC201` sa vremenskim limitom od ~15 s po instanci:
  - **OR-Tools + GLS:** `6/6` dopustivo, udaljenosti od `133.36` (`C201`) do `384.89` (`R101`).
  - **Simulirano taljenje:** `6/6` dopustivo, udaljenosti od `133.36` (`C201`) do `384.89` (`R101`).
- *Napomena:* negativan `gap_pct` u CSV-u (`-76.61%` do `-82.85%`) nastaje jer se testirani podskup od **15 kupaca** poredi sa SINTEF BKS vrijednostima za pune Solomon instance (100 kupaca).

### Provjera web aplikacije (`app.py`)
- Dodato mjerenje stvarnog vremena izvršavanja pomoću `time.perf_counter()` i čuvanje u `st.session_state` kako se rezultati ne bi resetovali pri promjeni prikaza mape (`OR-Tools` / `Simulirano taljenje`).
- Provjereno da se na mapi pravilno iscrtavaju skladište u Brčkom (zlatni marker), lokacije marketa i linije ruta po vozilima.
