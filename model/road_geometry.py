"""Geometria stradale dei giri per la mappa di out/story.html, dal server pubblico OSRM (senza chiave).
Legge i giri da out/story_data.json (deposito -> fermate in ordine -> deposito) e salva ogni percorso in
data/road_geometry.json, una volta sola: la pagina li usa al posto delle linee dritte.
Si inviano solo coordinate pubbliche: hub, uscita A1 e punti OpenStreetMap.
Uso: python model/road_geometry.py   poi   python model/story_data.py --html"""
import json
import math
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data" / "road_geometry.json"
URL = "https://router.project-osrm.org/route/v1/driving/{}?overview=full&geometries=geojson"
GAP_S = 1.1          # server dimostrativo: al massimo una richiesta al secondo
MIN_STEP_M = 25      # punti piu' vicini di cosi' non servono alla scala della citta'


def key(latlon):
    return ";".join(f"{lat:.5f},{lon:.5f}" for lat, lon in latlon)


def thin(coords):
    """[[lon, lat], ...] di OSRM -> [[lat, lon], ...] a 5 decimali, senza i punti a meno di MIN_STEP_M."""
    out = []
    for lon, lat in coords:
        p = [round(lat, 5), round(lon, 5)]
        if out and math.hypot((p[0] - out[-1][0]) * 111_000, (p[1] - out[-1][1]) * 75_000) < MIN_STEP_M:
            continue
        out.append(p)
    if out[-1] != [round(coords[-1][1], 5), round(coords[-1][0], 5)]:
        out.append([round(coords[-1][1], 5), round(coords[-1][0], 5)])
    return out


def fetch(latlon):
    req = urllib.request.Request(URL.format(";".join(f"{lon:.6f},{lat:.6f}" for lat, lon in latlon)),
                                 headers={"User-Agent": "cst-route-map/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        js = json.load(r)
    if js.get("code") != "Ok":
        raise RuntimeError(js.get("code"))
    return thin(js["routes"][0]["geometry"]["coordinates"])


def tours(data):
    """Tutti i giri della pagina come sequenze [deposito, fermate..., deposito]."""
    base = next(c for c in data["cases"] if c["kind"] == "base")
    hub, exit_ = (base["hub"]["lat"], base["hub"]["lon"]), tuple(data["consts"]["city_entry"])
    for k, r in base["res"].items():
        for key_, depot in (("routes_cst", hub), ("routes_road", exit_)):
            for route in r.get(key_, []) if isinstance(r, dict) else []:
                yield [depot, *[(s[0], s[1]) for s in route[5]], depot]
    for r in (data.get("twin") or {}).get("res", {}).values():   # digital twin: picco di domanda dallo stesso hub
        for route in r["routes_cst"]:
            yield [hub, *[(s[0], s[1]) for s in route[5]], hub]
    for h in data.get("hub_tours", []):   # gli altri due hub della mappa: solo giri CST
        for r in h["res"].values():
            for route in r["routes_cst"]:
                yield [(h["lat"], h["lon"]), *[(s[0], s[1]) for s in route[5]], (h["lat"], h["lon"])]


def main():
    data = json.loads((ROOT / "out" / "story_data.json").read_text(encoding="utf-8"))
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    todo = {key(t): t for t in tours(data) if key(t) not in cache}
    print(f"{len(cache)} giri gia' in cache, {len(todo)} da scaricare")
    for i, (k, t) in enumerate(todo.items(), 1):
        for attempt in range(3):
            try:
                cache[k] = fetch(t)
                break
            except Exception as e:   # rete o limite del server: riprova, poi lascia la linea dritta
                print(f"  giro {i}: {e}, nuovo tentativo")
                time.sleep(5 * (attempt + 1))
        if i % 10 == 0 or i == len(todo):
            CACHE.write_text(json.dumps(cache), encoding="utf-8")   # salva spesso: un'interruzione non perde nulla
            print(f"[{i}/{len(todo)}]", flush=True)
        time.sleep(GAP_S)
    CACHE.write_text(json.dumps(cache), encoding="utf-8")
    print(f"Scritto {CACHE} ({len(cache)} giri)")


if __name__ == "__main__":
    main()
