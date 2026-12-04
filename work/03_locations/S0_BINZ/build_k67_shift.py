"""[ASSUMPTION] Variant customer set: ~30 % of customer records (whole addresses, so same-address bundling is kept)
moved to Kreise 6 and 7 (far side of the centre seen from Binz), onto real OSM cafe/restaurant/shop POIs
(OpenStreetMap contributors, ODbL; cached Overpass extract in the scratchpad). Seed fixed -> reproducible.
Kreis boxes are approximate [ASSUMPTION]: K6 (Unterstrass/Oberstrass) lat 47.380-47.395, lon 8.535-8.560;
K7 (Fluntern/Hottingen/Hirslanden) lat 47.358-47.380, lon 8.553-8.585."""
import json, random, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "02_scenarios" / "S0"))
import s0_model as m  # noqa: E402

AMEN = Path("/private/tmp/claude-501/s/715623156870/scratchpad/osm/amenities.json")
BOX = {6: (47.380, 47.395, 8.535, 8.560), 7: (47.358, 47.380, 8.553, 8.585)}
SHARE = 0.30


def pois():
    els = json.load(open(AMEN))["elements"]
    out = {6: [], 7: []}
    for e in els:
        la, lo = e.get("lat"), e.get("lon")
        if la is None:
            continue
        for k, (a, b, c, d) in BOX.items():
            if a <= la <= b and c <= lo <= d:
                out[k].append((la, lo, f"node/{e['id']}", e.get("tags", {}).get("addr:street")))
    return out


def build(scenario, seed=67):
    cust = m.load_customers(scenario)
    rnd = random.Random(seed)
    groups = {}
    for c in cust:
        groups.setdefault(c.get("osm_ref") or (c["lat"], c["lon"]), []).append(c)
    keys = [k for k, g in groups.items() if all(c.get("kreis") not in (6, 7) for c in g)]
    rnd.shuffle(keys)
    P = pois()
    for k in P:
        rnd.shuffle(P[k])
    target, moved, out_map, i = SHARE * len(cust), 0, {}, 0
    for k in keys:
        if moved >= target:
            break
        kreis = 6 if i % 2 == 0 else 7
        la, lo, ref, street = P[kreis][i // 2]
        out_map[k] = (la, lo, ref, street, kreis)
        moved += len(groups[k])
        i += 1
    res = []
    for c in cust:
        k = c.get("osm_ref") or (c["lat"], c["lon"])
        if k in out_map:
            la, lo, ref, street, kreis = out_map[k]
            res.append(dict(c, lat=la, lon=lo, osm_ref=ref, address=street, kreis=kreis, moved_from_kreis=c.get("kreis"),
                            tag="[ASSUMPTION] moved to Kreis 6/7 (S0-BINZ sensitivity)"))
        else:
            res.append(dict(c))
    return res, moved / len(cust), sum(float(c["eup_per_day"]) for c in res if "moved_from_kreis" in c) / sum(float(c["eup_per_day"]) for c in res)


if __name__ == "__main__":
    # each scenario moved separately so that every set has ~30 % of its records in Kreis 6/7 (fixed seed)
    out = {}
    for sc in ("1_shipper_20eup", "2_shippers", "3_shippers_100eup"):
        cs, share_rec, share_eup = build(sc)
        out[sc] = dict(share_records_moved=round(share_rec, 3), share_eup_moved=round(share_eup, 3), customers=cs)
        print(sc, len(cs), round(share_rec, 3), round(share_eup, 3))
    json.dump(out, open(HERE / "results" / "customers_k67_shift.json", "w"), indent=1)
