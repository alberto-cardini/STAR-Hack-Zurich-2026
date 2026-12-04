"""One Overpass query around the S1 C point (47.4142, 8.5519) and the area east of it. [OSM]"""
import json, requests, pathlib
H = pathlib.Path(__file__).parent
c = "47.4148,8.5560"
q = (f'[out:json][timeout:90];(way(around:900,{c})["landuse"];way(around:700,{c})["building"];'
     f'way(around:700,{c})["highway"~"motorway|trunk|primary|secondary|tertiary|motorway_link"];'
     f'node(around:3000,{c})["highway"="motorway_junction"];);out tags center;')
r = requests.post("https://overpass-api.de/api/interpreter", data={"data": q}, headers={"User-Agent": "hackathon-student-study/1.0"}, timeout=120)
r.raise_for_status()
json.dump(r.json(), open(H / "osm/overpass_C.json", "w"))
print(len(r.json()["elements"]))
