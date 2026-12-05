"""Scarica da OpenStreetMap (Overpass) i POI di Zurigo e i siti candidati per l'hub. Cache in data/."""
import json
import math
import time
import urllib.parse
import urllib.request
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
MIRRORS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
]
ZURICH = 'area["name"="Zürich"]["admin_level"="8"]->.z;'
QUERIES = {
    # uffici postali (incluse agenzie) nel comune di Zurigo
    "post_offices": f'[out:json][timeout:180];{ZURICH}nwr["amenity"="post_office"](area.z);out center tags;',
    # farmacie nel comune di Zurigo
    "pharmacies": f'[out:json][timeout:180];{ZURICH}nwr["amenity"="pharmacy"](area.z);out center tags;',
    # alimentari: supermercati e mercati del fresco nel comune di Zurigo
    "food": f'[out:json][timeout:180];{ZURICH}(nwr["shop"="supermarket"](area.z);'
            f'nwr["amenity"="marketplace"](area.z););out center tags;',
    # cantieri: aree in costruzione + edifici in costruzione
    "construction": f'[out:json][timeout:180];{ZURICH}(nwr["landuse"="construction"](area.z);'
                    f'nwr["building"="construction"](area.z););out center tags;',
    # officine e garage (clienti dei grossisti di ricambi) nel comune di Zurigo
    "garages": '[out:json][timeout:90];nwr["shop"="car_repair"](47.32,8.44,47.44,8.63);out center tags;',  # bbox citta': l'area e' lenta
    # gastronomia: ristoranti, caffe', bar, pub, fast food
    "horeca": '[out:json][timeout:90];nwr["amenity"~"^(restaurant|cafe|bar|pub|fast_food|biergarten)$"]'
              '(47.32,8.44,47.44,8.63);out center tags;',  # bbox citta': l'area va in 504
    # ospedali, case di cura, mense
    "institutions": '[out:json][timeout:90];(nwr["amenity"~"^(hospital|nursing_home|canteen)$"](47.32,8.44,47.44,8.63);'
                    'nwr["social_facility"="nursing_home"](47.32,8.44,47.44,8.63););out center tags;',
    # siti candidati hub: aree industriali di Zurigo e prima cintura (geometria per calcolare la superficie)
    "industrial": '[out:json][timeout:180];way["landuse"="industrial"](47.33,8.42,47.45,8.65);out geom tags;',
}


def _overpass(query):
    last = None
    for attempt in range(2):
        for url in MIRRORS:
            try:
                req = urllib.request.Request(url, data=urllib.parse.urlencode({"data": query}).encode(),
                                             headers={"User-Agent": "cst-hackathon-model"})
                with urllib.request.urlopen(req, timeout=200) as r:
                    return json.load(r)["elements"]
            except Exception as e:  # mirror giù o sovraccarico: prova il prossimo
                last = e
        time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"Overpass non raggiungibile: {last}")


def _area_m2(geom):
    """Shoelace su proiezione equirettangolare locale: errore trascurabile alla scala di un lotto."""
    lat0 = math.radians(sum(p["lat"] for p in geom) / len(geom))
    xy = [(math.radians(p["lon"]) * math.cos(lat0) * 6371000, math.radians(p["lat"]) * 6371000) for p in geom]
    return abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(xy, xy[1:] + xy[:1]))) / 2


def _parse(name, els):
    out = []
    for e in els:
        tags = e.get("tags", {})
        if name == "industrial":
            g = e.get("geometry") or []
            if len(g) < 3:
                continue
            lat, lon = sum(p["lat"] for p in g) / len(g), sum(p["lon"] for p in g) / len(g)
            extra = {"site_m2": round(_area_m2(g))}
        else:
            c = e.get("center") or e
            if "lat" not in c:
                continue
            lat, lon, extra = c["lat"], c["lon"], {}
        out.append({"id": f'{e["type"]}/{e["id"]}', "name": tags.get("name", ""), "lat": lat, "lon": lon, **extra})
    return out


def load(name, refresh=False):
    path = DATA / f"osm_{name}.json"
    if path.exists() and not refresh:
        return json.loads(path.read_text(encoding="utf-8"))
    pois = _parse(name, _overpass(QUERIES[name]))
    DATA.mkdir(exist_ok=True)
    path.write_text(json.dumps(pois, ensure_ascii=False, indent=1), encoding="utf-8")
    return pois


if __name__ == "__main__":
    for n in QUERIES:
        print(n, len(load(n, refresh=True)))
