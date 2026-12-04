"""Build customers_base.json (S0 thread; reusable by S1/S2).

Source of locations: OpenStreetMap (public, ODbL) extract of Zurich restaurants/cafes/bakeries/delis, pulled once via
Overpass into the shared scratchpad (amenities.json). Customers, shippers, volumes and windows are ALL
[ASSUMPTION]: a hypothetical cafe/bakery chain and a hypothetical F&V wholesaler are placed on real POI coordinates
so that distances and densities are realistic. No real business is claimed to be a customer.

Run: python build_customers.py [path/to/amenities.json]
"""
import json
import math
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
    "/private/tmp/claude-501/s/715623156870/scratchpad/osm/amenities.json")

# Approximate centroids of the 12 Zurich Kreise [ASSUMPTION: read off the city map, +-500 m]; used only to label
# points with their nearest Kreis and keep Kreise 1-8.
KREISE = {
    1: (47.3720, 8.5410), 2: (47.3480, 8.5300), 3: (47.3690, 8.5110), 4: (47.3770, 8.5240),
    5: (47.3880, 8.5200), 6: (47.3890, 8.5470), 7: (47.3690, 8.5620), 8: (47.3560, 8.5530),
    9: (47.3850, 8.4800), 10: (47.3990, 8.5180), 11: (47.4150, 8.5400), 12: (47.4050, 8.5750),
}


def hav_km(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))


def kreis_of(p):
    return min(KREISE, key=lambda k: hav_km(p, KREISE[k]))


def main():
    rnd = random.Random(2026)
    el = json.load(open(SRC))["elements"]
    pts = []
    for e in el:
        t = e.get("tags", {})
        lat = e.get("lat") or e.get("center", {}).get("lat")
        lon = e.get("lon") or e.get("center", {}).get("lon")
        if lat is None:
            continue
        k = kreis_of((lat, lon))
        if k > 8:
            continue
        kind = t.get("shop") or t.get("amenity")
        addr = " ".join(x for x in (t.get("addr:street"), t.get("addr:housenumber")) if x) or None
        pts.append({"osm_ref": f"{e['type']}/{e['id']}", "lat": round(lat, 6), "lon": round(lon, 6), "kreis": k,
                    "kind": kind, "address": addr})
    pts.sort(key=lambda p: p["osm_ref"])
    by = lambda kind: [p for p in pts if p["kind"] == kind]
    bakeries, restaurants = by("bakery"), by("restaurant")
    shops = [p for p in pts if p["kind"] in ("greengrocer", "deli")]

    # --- Shipper A: cafe/bakery chain, 10 shops spread over Kreise 1-8 (2 in K1, 2 in K4) [ASSUMPTION]
    want = [1, 1, 2, 3, 4, 4, 5, 6, 7, 8]
    cafes, used = [], set()
    for i, k in enumerate(want):
        cand = [p for p in bakeries if p["kreis"] == k and p["osm_ref"] not in used and p["address"]]
        p = rnd.choice(cand)
        used.add(p["osm_ref"])
        cafes.append({**p, "id": f"A{i+1:02d}", "name": f"Cafe-bakery shop {i+1:02d} (hypothetical chain)",
                      "shipper": "A_cafe_bakery_chain", "segment": "cafe_bakery", "eup_per_day": 2.0,
                      "chilled_share": 0.3, "kg_per_eup": 200, "window": [4.5, 7.0]})

    # --- Shipper B: fruit & veg wholesaler, 30 drops: 4 at cafe addresses, 4 food shops, 22 restaurants [ASSUMPTION]
    fv = []
    for j, c in enumerate(cafes[:8:2]):  # partly the same addresses
        fv.append({**{k: c[k] for k in ("osm_ref", "lat", "lon", "kreis", "kind", "address")},
                   "name": f"F&V drop at {c['name']}", "segment": "cafe_bakery", "eup_per_day": 0.5,
                   "window": [4.5, 7.0]})
    for p in rnd.sample(shops, 4):
        fv.append({**p, "name": "Food shop / deli (hypothetical F&V client)", "segment": "food_retail",
                   "eup_per_day": rnd.choice([1.0, 1.5, 2.0]), "window": [5.0, 8.0]})
    rest_b = rnd.sample([r for r in restaurants if r["osm_ref"] not in used], 22)
    for p in rest_b:
        fv.append({**p, "name": "Restaurant (hypothetical F&V client)", "segment": "restaurant",
                   "eup_per_day": rnd.choice([0.5, 0.5, 1.0, 1.0, 1.0, 1.5]), "window": [7.0, 11.0]})
    for j, c in enumerate(fv):
        c.update({"id": f"B{j+1:02d}", "shipper": "B_fruit_veg_wholesaler", "chilled_share": 0.8, "kg_per_eup": 350})

    # --- Shipper C (growth): gastronomy supplies (ambient dry goods/beverages), 50 restaurants, 15 shared with B
    shared = rnd.sample(rest_b, 15)
    others = rnd.sample([r for r in restaurants if r not in rest_b and r["osm_ref"] not in used], 35)
    gs = []
    for j, p in enumerate(shared + others):
        gs.append({**p, "id": f"C{j+1:02d}", "name": "Restaurant (hypothetical gastro-supplies client)",
                   "shipper": "C_gastro_supplies", "segment": "restaurant",
                   "eup_per_day": rnd.choice([0.5, 1.0, 1.0, 1.0, 1.5]), "chilled_share": 0.0, "kg_per_eup": 400,
                   "window": [8.0, 12.0]})

    customers = cafes + fv + gs
    for c in customers:
        c.pop("kind", None)
        c["tag"] = "[ASSUMPTION] hypothetical customer on a real OSM POI location"
    tot = lambda s: round(sum(c["eup_per_day"] for c in customers if c["shipper"].startswith(s)), 1)
    out = {
        "_meta": {
            "what": "Base customer set for Zurich Kreise 1-8, common base scenario (cafe/bakery chain + F&V wholesaler "
                    "+ optional gastro-supplies growth flow). Reusable by S0/S1/S2.",
            "tag": "[ASSUMPTION] all shippers, volumes, windows, chilled shares and weights; coordinates = real OSM POIs "
                   "(OpenStreetMap contributors, ODbL), Overpass extract 2026-12. Kreis = nearest approximate Kreis centroid.",
            "fields": {"eup_per_day": "Euro-pallet equivalents per day (0.5 EUP = 1 roll container)",
                       "window": "[earliest, latest] delivery clock hour", "chilled_share": "share of EUP at 2-8 C",
                       "kg_per_eup": "[ASSUMPTION] README_road: bakery 150-250, F&V 300-400, dry goods/beverages 400-700"},
            "volume_eup_per_day": {"A": tot("A"), "B": tot("B"), "C": tot("C"), "total": tot("")},
            "how_to_use": "scenarios.<name> lists the shippers to include; pass the filtered customers list to "
                          "s0_model.evaluate_location(...). Records with identical osm_ref are the same address "
                          "(merged into one stop by the hub chains, NOT by direct road, where each shipper drives alone).",
            "built_by": "work/02_scenarios/S0/build_customers.py (seed 2026)",
        },
        "scenarios": {
            "1_shipper_20eup": ["A_cafe_bakery_chain"],
            "2_shippers": ["A_cafe_bakery_chain", "B_fruit_veg_wholesaler"],
            "3_shippers_100eup": ["A_cafe_bakery_chain", "B_fruit_veg_wholesaler", "C_gastro_supplies"],
        },
        "customers": customers,
    }
    (HERE / "customers_base.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(out["_meta"]["volume_eup_per_day"], len(customers))


if __name__ == "__main__":
    main()
