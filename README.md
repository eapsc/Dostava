# Problem distribucije robe

Projekat rješava problem usmjeravanja vozila (Heterogeneous Fleet Vehicle Routing Problem with Time Windows and Site Dependencies) za distribuciju robe iz distributivnog centra u Brčkom prema 24 stvarne lokacije marketa „Mega Diskont“ širom Bosne i Hercegovine.

## Struktura repozitorija

lokacije.py — koordinate i nazivi depoa u Brčkom i 24 BiH marketa.
bih_matrix.json — keširane asimetrične OSRM matrice udaljenosti (`km`) i trajanja vožnje (`min`).
data.py — definicija strukture `BiHInstance` i učitavanje instance (`load_bih_instance`).
evaluate.py — nezavisni validator ograničenja (`ValidationReport`).
solver.py — rješavanje pomoću Google OR-Tools i metaheuristike Guided Local Search (GLS).
sa_solver.py — vlastita implementacija simuliranog taljenja.
benchmarks.py — testiranje na Solomon instancama (`C101`, `C201`, `R101`, `R201`, `RC101`, `RC201`).
app.py — interaktivna Streamlit + Folium aplikacija za poređenje algoritama i prikaz ruta na mapi.
DNEVNIK.md — dnevnik ključnih odluka i testiranja.

## Pokretanje

1. Aktivirajte virtuelno okruženje i instalirajte zavisnosti:
   pip install ortools streamlit folium streamlit-folium pandas
2. Pokrenite web aplikaciju:
   streamlit run app.py
3. Pokrenite benchmark evaluaciju:
   python benchmarks.py
