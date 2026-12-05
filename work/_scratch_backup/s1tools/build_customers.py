"""Build customers_base.json for S1 from an OSM Overpass dump (path passed as argv[1])."""
import json, math, random, sys
src, out = sys.argv[1], sys.argv[2]
d = json.load(open(src))
random.seed(42)

def hav(a, b):
    R = 6371.0
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2-la1)/2)**2 + math.cos(la1)*math.cos(la2)*math.sin((lo2-lo1)/2)**2
    return 2*R*math.asin(math.sqrt(h))

# rough Kreis assignment by nearest Kreis centroid [ASSUMPTION, label only]
KREIS = {1: (47.3717, 8.5423), 2: (47.3560, 8.5280), 3: (47.3700, 8.5100), 4: (47.3780, 8.5230),
         5: (47.3880, 8.5200), 6: (47.3880, 8.5450), 7: (47.3700, 8.5650), 8: (47.3560, 8.5550)}
def kreis(p):
    return min(KREIS, key=lambda k: hav(p, KREIS[k]))

def pts(kind):
    r = []
    for e in d["elements"]:
        t = e["tags"]
        if (t.get("shop") == kind or t.get("amenity") == kind) and "lat" in e:
            r.append(e)
    return r

def street(e):
    t = e["tags"]
    s = t.get("addr:street")
    return f'{s} {t.get("addr:housenumber","")}'.strip() if s else None

def spread(cands, k, seed_pt=(47.3745, 8.5400), min_km=0.0, exclude=()):
    """farthest-point sampling for a spread-out set (deterministic)."""
    chosen = []
    pool = [c for c in cands if c["id"] not in exclude]
    pool.sort(key=lambda e: hav(seed_pt, (e["lat"], e["lon"])))
    chosen.append(pool.pop(0))
    while len(chosen) < k and pool:
        best = max(pool, key=lambda e: min(hav((e["lat"], e["lon"]), (c["lat"], c["lon"])) for c in chosen))
        pool.remove(best); chosen.append(best)
    return chosen

bakeries = [e for e in pts("bakery") if street(e)]
cafes = spread(bakeries, 10)
rest = [e for e in pts("restaurant") if street(e)]
delis = [e for e in pts("deli") + pts("greengrocer") + pts("butcher") if street(e)]
fv_rest = spread(rest, 16, seed_pt=(47.3800, 8.5300))
fv_shops = spread(delis, 6, seed_pt=(47.3700, 8.5300))
used = {e["id"] for e in fv_rest}
gastro_new = spread(rest, 12, seed_pt=(47.3650, 8.5450), exclude=used)
gastro_shared = fv_rest[:8]

C = []
def add(e, i, shipper, segment, eup, chilled, window, w_kg, site=None, note=""):
    p = (e["lat"], e["lon"])
    C.append({"name": f"{shipper}-{segment}-{i:02d} (Kreis {kreis(p)}, near {street(e)})",
              "lat": round(e["lat"], 6), "lon": round(e["lon"], 6),
              "eup_per_day": eup, "chilled_share": chilled, "window": window,
              "shipper": shipper, "segment": segment, "eup_weight_kg": w_kg,
              "site_id": site or f"osm{e['id']}", "osm_node": e["id"], "kreis": kreis(p),
              "note": note})

for i, e in enumerate(cafes, 1):
    add(e, i, "CAFE", "cafe_bakery_shop", 2.0, 0.3, "05:00-07:00", 200,
        note="[ASSUMPTION] chain shop placed on a real OSM bakery location; 2 EUP/day before 07:00 (handbook example); "
             "30 % chilled (dairy, sandwiches); 200 kg/EUP (bread is bulky/light).")
for i, e in enumerate(cafes[:4], 1):   # wholesaler partly supplies the same addresses
    add(e, i, "FV", "cafe_shop_same_address", 0.5, 1.0, "05:00-07:00", 300, site=f"osm{e['id']}",
        note="[ASSUMPTION] F&V wholesaler also supplies 4 of the café shops (same address -> bundled stop).")
for i, e in enumerate(fv_rest, 1):
    add(e, i, "FV", "restaurant", 0.5 if i % 4 else 1.0, 1.0, "06:00-10:00", 300,
        note="[ASSUMPTION] 1-2 roll containers (0.5-1 EUP) of chilled fruit & vegetables, before lunch prep.")
for i, e in enumerate(fv_shops, 1):
    add(e, i, "FV", "deli_grocer", 1.0, 1.0, "05:30-08:00", 300,
        note="[ASSUMPTION] small food shop, chilled F&V before opening.")
for i, e in enumerate(gastro_shared + gastro_new, 1):
    add(e, i, "GASTRO", "restaurant", 1.0 if i % 3 else 0.5, 0.0, "08:00-11:00", 350,
        site=f"osm{e['id']}",
        note="[ASSUMPTION] optional growth flow: ambient beverages/dry goods; 8 of 20 at the same restaurants as F&V.")

meta = {"_meta": {
    "label": "[ASSUMPTION] plausible base customer set for S1, Zurich Kreise 1-8. Coordinates are real OSM nodes "
             "(shop=bakery / amenity=restaurant / shop=deli|greengrocer|butcher, Overpass API, (c) OpenStreetMap contributors, ODbL), "
             "names anonymised; volumes, windows, weights and chilled shares are our assumptions.",
    "shippers": {"CAFE": "café/bakery chain, 10 shops x 2 EUP before 07:00 (handbook example)",
                 "FV": "fruit & vegetable wholesaler, chilled, small drops, 4 shared addresses with CAFE",
                 "GASTRO": "optional 3rd shipper: gastronomy supplies (ambient), 8 shared addresses with FV"},
    "units": "eup_per_day in EUP (0.5 = one roll container; 1 CST container = 1 EUP or 2 roll containers [CST])",
    "kreis": "approximate, nearest Kreis centroid"}}
tot = {}
for c in C:
    tot[c["shipper"]] = tot.get(c["shipper"], 0) + c["eup_per_day"]
meta["_meta"]["eup_per_day_by_shipper"] = tot
json.dump({**meta, "customers": C}, open(out, "w"), indent=1, ensure_ascii=False)
print(tot, len(C))
