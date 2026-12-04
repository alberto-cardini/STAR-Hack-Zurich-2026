"""Build customers_base.json for S2 from one OpenStreetMap Overpass extract (public data).

Usage: python build_customers.py <overpass_json>   (extract: amenity restaurant|cafe, shop bakery|greengrocer|deli,
bbox 47.33,8.47,47.43,8.60, fetched once on 2026-12-04).
Locations are REAL OSM points of the right business type, but the businesses are NOT real customers:
names are generic labels, volumes/windows are [ASSUMPTION]. Deterministic (no randomness).
"""
import json, math, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Kreis anchor points (neighbourhood centres, approx., [ASSUMPTION] from map reading)
ANCHORS = {
    "K1 Altstadt/Bahnhofstrasse": (1, 47.3717, 8.5395), "K1 Niederdorf": (1, 47.3735, 8.5440),
    "K2 Enge": (2, 47.3640, 8.5310), "K2 Wollishofen": (2, 47.3450, 8.5300),
    "K3 Wiedikon": (3, 47.3710, 8.5180), "K3 Friesenberg/Binz": (3, 47.3640, 8.5100),
    "K4 Langstrasse": (4, 47.3785, 8.5260), "K4 Hard": (4, 47.3840, 8.5120),
    "K5 Industriequartier": (5, 47.3870, 8.5200), "K5 Escher-Wyss": (5, 47.3905, 8.5145),
    "K6 Unterstrass": (6, 47.3880, 8.5430), "K6 Oberstrass": (6, 47.3850, 8.5500),
    "K7 Hottingen": (7, 47.3700, 8.5560), "K7 Witikon": (7, 47.3590, 8.5900),
    "K8 Seefeld": (8, 47.3570, 8.5520), "K8 Riesbach": (8, 47.3620, 8.5480),
    "K9 Altstetten": (9, 47.3880, 8.4870), "K9 Albisrieden": (9, 47.3770, 8.4880),
    "K10 Wipkingen": (10, 47.3940, 8.5290), "K10 Hoengg": (10, 47.4030, 8.4970),
    "K11 Oerlikon": (11, 47.4110, 8.5440), "K11 Seebach": (11, 47.4230, 8.5450), "K11 Affoltern": (11, 47.4190, 8.5100),
    "K12 Schwamendingen": (12, 47.4050, 8.5710), "K12 Saatlen": (12, 47.4110, 8.5620),
}
CAFE_ANCHORS = ["K1 Altstadt/Bahnhofstrasse", "K1 Niederdorf", "K4 Langstrasse", "K5 Industriequartier",
                "K6 Unterstrass", "K8 Seefeld", "K2 Enge", "K3 Wiedikon", "K11 Oerlikon", "K7 Hottingen"]
# F&V: 30 restaurants/shops, spread over all 12 Kreise (more where gastronomy is dense)
FV_PLAN = ["K1 Altstadt/Bahnhofstrasse"] * 3 + ["K1 Niederdorf"] * 2 + ["K2 Enge", "K2 Wollishofen", "K3 Wiedikon",
           "K3 Friesenberg/Binz", "K4 Langstrasse", "K4 Langstrasse", "K4 Hard", "K5 Industriequartier", "K5 Escher-Wyss",
           "K6 Unterstrass", "K6 Oberstrass", "K7 Hottingen", "K7 Witikon", "K8 Seefeld", "K8 Riesbach", "K9 Altstetten",
           "K9 Albisrieden", "K10 Wipkingen", "K10 Hoengg", "K11 Oerlikon", "K11 Seebach", "K11 Affoltern",
           "K12 Schwamendingen", "K12 Saatlen", "K11 Oerlikon"]
FV_SHARED_CAFES = [0, 2, 5, 8]          # café shops that also get F&V (same address, handbook: "partly the same addresses")
GASTRO_ON_FV = list(range(0, 30, 2))    # every 2nd F&V restaurant also gets gastro supplies (15)
GASTRO_EXTRA = ["K1 Niederdorf", "K4 Langstrasse", "K5 Escher-Wyss", "K8 Seefeld", "K9 Altstetten", "K10 Wipkingen",
                "K11 Oerlikon", "K12 Schwamendingen"]


def hav(a, b, c, d):
    r = 6371.0
    p1, p2 = math.radians(a), math.radians(c)
    dp, dl = p2 - p1, math.radians(d - b)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def main(src):
    els = json.load(open(src))["elements"]
    pts = [(e["id"], e["lat"], e["lon"], e["tags"].get("amenity") or e["tags"].get("shop")) for e in els]
    used = set()

    def pick(anchor, kinds):
        k, la, lo = ANCHORS[anchor]
        best = sorted((hav(la, lo, p[1], p[2]), p) for p in pts if p[3] in kinds and p[0] not in used)[0][1]
        used.add(best[0])
        return k, best

    cust = []
    for i, a in enumerate(CAFE_ANCHORS):
        k, p = pick(a, {"bakery", "cafe"})
        cust.append({"name": f"CAFE-{i + 1:02d} bakery-cafe shop ({a})", "lat": round(p[1], 6), "lon": round(p[2], 6),
                     "kreis": k, "segment": "cafe_bakery_shop", "osm_node": p[0], "window": "pre07",
                     "flows": {"cafe_chain": {"eup": 2.0, "chilled_share": 0.3}}})
    for j in FV_SHARED_CAFES:
        cust[j]["flows"]["fv_wholesaler"] = {"eup": 0.5, "chilled_share": 1.0}
    fv_sizes = [1.0, 0.5, 0.5, 1.0, 0.5, 0.5, 1.5, 0.5]   # restaurant F&V drops (1-3 roll containers) [ASSUMPTION]
    fv = []
    for i, a in enumerate(FV_PLAN):
        kinds = {"greengrocer", "deli"} if i in (6, 21) else {"restaurant"}
        k, p = pick(a, kinds)
        seg = "food_shop" if i in (6, 21) else "restaurant"
        c = {"name": f"FV-{i + 1:02d} {seg} ({a})", "lat": round(p[1], 6), "lon": round(p[2], 6), "kreis": k,
             "segment": seg, "osm_node": p[0], "window": "early",
             "flows": {"fv_wholesaler": {"eup": 1.5 if seg == "food_shop" else fv_sizes[i % len(fv_sizes)], "chilled_share": 1.0}}}
        fv.append(c)
    for j in GASTRO_ON_FV:
        fv[j]["flows"]["gastro_supplier"] = {"eup": 0.5 if j % 4 else 1.0, "chilled_share": 0.0}
    cust += fv
    for i, a in enumerate(GASTRO_EXTRA):
        k, p = pick(a, {"restaurant"})
        cust.append({"name": f"GS-{i + 1:02d} restaurant ({a})", "lat": round(p[1], 6), "lon": round(p[2], 6), "kreis": k,
                     "segment": "restaurant", "osm_node": p[0], "window": "morning",
                     "flows": {"gastro_supplier": {"eup": 0.5 if i % 2 else 1.0, "chilled_share": 0.0}}})
    for c in cust:  # aggregate fields required by the model interface
        e = sum(f["eup"] for f in c["flows"].values())
        c["eup_per_day"] = round(e, 3)
        c["chilled_share"] = round(sum(f["eup"] * f["chilled_share"] for f in c["flows"].values()) / e, 3)
        c["tag"] = "[ASSUMPTION] location = real OSM node of that business type; customer role, volume, window invented"
    meta = {"_meta": {
        "source": "OpenStreetMap via Overpass API (ODbL), one query 2026-12-04; Kreis anchors from map reading",
        "tag": "[ASSUMPTION] all volumes, windows, chilled shares, shipper memberships",
        "shippers": {
            "cafe_chain": "Shipper 1: bakery-cafe chain, 10 shops, 2 EUP/shop/day (handbook example), 30 % chilled, delivered before 07:00",
            "fv_wholesaler": "Shipper 2: fruit & veg wholesaler, 30 restaurants/shops + 4 cafe shops (same address), 0.5-1.5 EUP (1-3 roll containers), 100 % chilled, 06:00-10:00",
            "gastro_supplier": "Shipper 3 (growth flow): gastronomy dry goods/beverages, 15 of the F&V restaurants + 8 more, 0.5-1 EUP, ambient, 08:00-11:30 (06-10 where bundled with F&V)"},
        "windows": {"pre07": "04:30-07:00 (key/night drop allowed from 04:30)", "early": "06:00-10:00", "morning": "08:00-11:30"},
        "weights": "300 kg/EUP default (road model); a roll container = 0.5 EUP",
        "totals_eup_per_day": {s: round(sum(c["flows"].get(s, {}).get("eup", 0) for c in cust), 2)
                               for s in ("cafe_chain", "fv_wholesaler", "gastro_supplier")},
    }, "customers": cust}
    (HERE / "customers_base.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False))
    print(meta["_meta"]["totals_eup_per_day"], len(cust))


if __name__ == "__main__":
    main(sys.argv[1])
