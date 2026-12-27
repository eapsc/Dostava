import json
import ssl
import urllib.request
import certifi

NODES = [
    ("Brčko", 44.902689, 18.832539),# 0: Depot
    ("Orašje", 45.058162, 18.698173),
    ("Odžak", 45.047767, 18.324926),
    ("Gradačac", 44.938597,18.420768),
    ("Špionica",44.744338,18.490300),
    ("Srebrenik", 44.708383,18.490970),
    ("Čelić", 44.752356, 18.824300),
    ("Gračanica", 44.735119,18.310904),
    ("Jelah", 44.686487, 17.949373),
    ("Tešanj", 44.650218,17.982332),
    ("Maglaj", 44.571382,18.096498),
    ("Sižje",44.600959, 18.453726),
    ("Lukovac", 44.567704, 18.544364),
    ("Sarajevo", 43.870227, 18.416809),     
    ("Zenica", 44.210246, 17.931876),
    ("Tuzla", 44.551050, 18.648867),
    ("Ljubače", 44.503349, 18.615878),
    ("Gornje Dubrave", 44.487817, 18.716128),
    ("Živinice", 44.470314, 18.641970),
    ("Banovići", 44.454820, 18.530630),
    ("Zavidovići", 44.452004, 18.130831),
    ("Žepče", 44.441580, 18.027834),
    ("Kladanj", 44.245550, 18.696171),
    ("Ilijaš", 43.980569, 18.249627),
    ("Vogošća", 43.904797, 18.348433),
]

coords_str = ";".join(f"{lon},{lat}" for _, lat, lon in NODES)
url = (
    f"https://router.project-osrm.org/table/v1/driving/{coords_str}"
    "?annotations=distance,duration"
)

req = urllib.request.Request(
    url, headers={"User-Agent": "BiH-HVRPTW-SD-CollegeProject/1.0"}
)
ctx = ssl.create_default_context(cafile=certifi.where())

with urllib.request.urlopen(req, timeout=30, context=ctx) as resp:
    data = json.loads(resp.read().decode("utf-8"))

payload = {
    "nodes": [{"name": n, "lat": lat, "lon": lon} for n, lat, lon in NODES],
    "distance_km": [[round(d / 1000.0, 2) for d in row] for row in data["distances"]],
    "duration_min": [[round(t / 60.0, 1) for t in row] for row in data["durations"]],
}

with open("bih_matrix.json", "w", encoding="utf-8") as f:
    json.dump(payload, f, indent=2, ensure_ascii=False)

print(f"Saved bih_matrix.json with {len(NODES)} nodes.")