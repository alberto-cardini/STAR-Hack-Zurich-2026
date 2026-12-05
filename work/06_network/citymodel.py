"""
Whole-city chain on real delivery points (City of Zurich): every segment on fixed-schedule loops from 1-3 CST hubs.

Points  : work/modello1/data/zh_pois.json (Overpass overpass.osm.ch, 2026-12-05, City of Zurich, wikidata Q72,
          (c) OpenStreetMap contributors, ODbL) + modello1/data/osm_construction.json (337 sites).
Segments: pharmacy, post, gastro, bakery, fresh (butcher/deli/greengrocer/cheese), food_indep (independent
          supermarket/convenience), food_chain (Migros/Coop/Denner/Lidl/Aldi/Spar/Volg/Migrolino/avec: BASE LOAD,
          today full trucks from their own DC), nonfood (retail by sub-type), construction.
          Services that receive no goods flow (hairdresser, beauty, laundry, car repair, travel agency, ...) dropped.
Volumes : EUP/day per point by segment/sub-type, kg/EUP, return share, chilled share, windows, frequency: all [OURS],
          see SEG/NONFOOD below. Retail volume is scaled so that the retail point count matches the city study's
          4,178 retail sites (OSM shops after dropping services are fewer): the extra sites are represented by a higher
          volume per OSM point [OURS, labelled "scale"]. Gastro: OSM has more points (2,230) than the city study counts
          restaurants (1,727; different definitions): no scaling.
Engine  : same cost basis and rules as segloops.py / loops.py (modello1 COST basis, CST vehicle rates incl. driver,
          congestion 7.28 %, diesel 8 %, +20 % temperature-controlled vehicle for GDP and for runs with >= 25 % chilled
          goods [CST 1], handling section A non-personnel x 2 moves [CST 4] + staff 36.52 CHF/h [CST 8], rent by zone
          [CST 3]). Changes vs modello1 (flagged in the README model check): hub staff at 70 % utilisation [S0/S1 hub
          thread] + 8 h dispatcher per hub + minimum presence 04-20; cool boxes 8 CHF per chilled EUP for all chilled
          food crossing the funicular (not only pharma).
Loops   : each run pattern (segment, time, share of daily volume) has its own sweep sectors around each hub; the
          sectors of one pattern are spread over the pattern's waves inside its window (e.g. gastro 06:00 and 08:00);
          each run takes the cheapest allowed vehicle that fits floor, kg and 2 h. No mixing of segments on a run
          (segloops: separate runs won 400/432 cases); sharing is the hub, its staff and the city-wide vehicle pool
          per hub. Routing is sweep + nearest neighbour + 2-opt, not OR-Tools [CALC/ASS].
Hubs    : 1, 2 or 3 sites from osm_industrial (<= 9 km from HB), chosen by weighted p-median (EUP x km) + swap; every
          point goes to its nearest hub; K chosen by total daily cost of the whole system.
Road    : each segment alone at its own frequency: every wave from the consolidation hub 50 km out (food_chain: from
          its own DC 30 km out [OURS]); cheapest of diesel van / 18 t per sector; same surcharge rules. Pharmacy road at
          50 km: freqmarkets.py showed the realistic 12 km platform path (trunk + platform handling + vans) costs the
          same within 1 % (9,839 vs 9,782 CHF/day).
Funicular: inbound containers leave in the hour before (run start - 83 min transit - 30 min hub dwell); returns go
          up 1.5 h after the run start. 1 container = 1 EUP or 2 roll containers [CST 5].

python citymodel.py -> results/city.json, demo/city.json
python citymodel.py --merged -> results/merged.json (modello1 rules on top of this network: night supplement, cool boxes
       per product, auto_parts + institutions, hub area check, VRPTW cross-check; switches in MERGE, all off = old base)
python citymodel.py --headline --out PATH -> headline check without touching results/headline.json
"""
import json
import math
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]                                     # repo root (merge-modelli layout)
M1_MODEL = REPO / "model"                                  # modello1 engine (params, vrp, chain)
M1_DATA = REPO / "data"                                    # OSM caches of modello1 + zh_pois.json
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(M1_MODEL))
import loops as L                                          # noqa: E402
from params import HANDLING_A, STAFF_COST_H, SURCHARGES as S, VEHICLES, Params   # noqa: E402
from params import DRIVER_SHARE_OF_HOURLY, NIGHT_END_H, NIGHT_SUPPLEMENT_COST, RENT   # noqa: E402,F401  (A3)

P = Params()
POIS = M1_DATA / "zh_pois.json"
CONSTR = M1_DATA / "osm_construction.json"
INDUS = M1_DATA / "osm_industrial.json"
CITY_RETAIL_SITES = 4178        # city study (team message 12:10): retail sites in the City of Zurich
CITY_RESTAURANTS = 1727
HB = P.hub_city_center
LEAD_IN_H = 83.3 / 60 + 0.5
BACK_H = 1.5
CAP_H = 1800                     # [CST 5] containers per hour per direction
DAY_CAP = CAP_H * 24
STAFF_UTIL = 0.70                # [S0/S1 hub thread, ASS]
DISPATCH_H = 8.0                 # [ASS] dispatcher per hub per day
MIN_PRESENCE_H = 16.0            # [ASS] at least one worker 04:00-20:00 per hub
COOL_CHF = 8.0                   # [modello1 ASS] insulated box per chilled EUP on the funicular
KNOB = dict(eup_per_stop=1.0, volume=1.0)   # sensitivity knobs (A2), 1.0 = base
# A3 night surcharge: wage supplement on hours worked 23:00-06:00 [Labour Act (ArG) art. 10/17b; params NIGHT_END_H,
# NIGHT_SUPPLEMENT_COST = 25 % for temporary night work]; rate = 0 in the base case (no off-hours cost on either chain).
# report=True adds night hours and delivered EUP to system()/road_seg() outputs (A3 cases only).
NIGHT = dict(rate=0.0, report=False)
NIGHT_START_H = 23.0             # [ArG art. 10: night work 23-06; params comment "notte 23-06 (LL)"]
NIGHT_BAND = ((NIGHT_START_H - 24.0, NIGHT_END_H), (NIGHT_START_H, NIGHT_END_H + 24.0))
HUB_OUT_WIN_H = (LEAD_IN_H - 83.3 / 60) + 1.0   # [CALC] outbound moves at a CST hub: containers arrive t-1.5..t-0.5
#                                                  (funicular rule above), unloaded and staged by the run start t
HUB_BACK_WIN_H = 0.5             # [OURS] returns are unloaded within 0.5 h after the vehicle is back
PLAT_WIN_H = 1.0                 # [OURS] road (c) platform: trailer drop, both moves in the hour before the city vehicle leaves


def night_h(a, b):
    """Hours of [a, b] (clock h, may be < 0 or > 24) inside the night band (A3: 23-06; merged: 00-06)."""
    return sum(max(0.0, min(b, hi) - max(a, lo)) for lo, hi in NIGHT.get("band", NIGHT_BAND))


# ---------------------------------------------------------------- MERGE (python citymodel.py --merged)
# Switches that bring modello1 rules into the city network; all False = the old base (A1/A2 numbers unchanged).
#  night    : modello1 night rule in the BASE [LL art. 17b via params NIGHT_SUPPLEMENT_COST = 25 %], on the driver share
#             of each vehicle's hourly rate [params DRIVER_SHARE_OF_HOURLY = 60 %] and on hub/platform staff
#             [params STAFF_COST_H], hours before 06:00 [params NIGHT_END_H]; band 00-06 as modello1 chain.vehicle_cost
#             (it clips at 00:00). A3 instead used the full STAFF_COST_H on driver hours, band 23-06.
#  cool     : cool boxes per product [modello1 ASS, params PRODUCTS[..]["cool_box_chf_eup"]] instead of COOL_CHF = 8.
#  newsegs  : modello1 products auto_parts and institutions as new segments [modello1 ASS params + OSM caches].
#  one_tour : sensitivity only, modello1 "one tour per vehicle": no pooling, every run is its own vehicle (our 4 h
#             minimum shift kept).
MERGE = dict(night=False, cool=False, newsegs=False, one_tour=False)
M1_NIGHT_BAND = ((0.0, NIGHT_END_H), (24.0, 24.0 + NIGHT_END_H))   # [modello1 chain.vehicle_cost: max(0, start)..06]


def night_rate_h(v=None):
    """CHF per night hour of the driver of vehicle v (v=None: hub/platform staff)."""
    if NIGHT.get("mode") == "m1" and v is not None:
        return NIGHT["rate"] * DRIVER_SHARE_OF_HOURLY * VEHICLES[v]["c_h"]   # [modello1 rule]
    return NIGHT["rate"] * STAFF_COST_H                                      # A3 rule / staff


# [OURS] mapping of our segments to modello1 products for the cool boxes (params PRODUCTS[..]["cool_box_chf_eup"])
COOL_MAP = {"pharmacy": "pharmacy", "fresh": "food", "bakery": "food", "food_indep": "food", "food_chain": "food",
            "gastro": "horeca", "institutions": "institutions", "post": "parcels", "construction": "construction",
            "nonfood": None, "auto_parts": "auto_parts"}


def cool_chf(seg):
    if not MERGE["cool"]:
        return COOL_CHF
    m = COOL_MAP.get(seg)
    return P.products[m]["cool_box_chf_eup"] if m else 0.0


CHAINS = ("migros", "coop", "denner", "lidl", "aldi", "spar", "volg", "migrolino", "avec", "voi", "coop pronto")

# ---------------------------------------------------------------- segments [OURS unless tagged]
# eup = EUP/day per point (0.5 = one roll container), kg per EUP, ret = return share of the delivered volume
# (totes, crates, roll cages, packaging, waste), chill = chilled share, gdp = GDP vehicle, s_fix/s_eup = stop minutes,
# veh = allowed hub vehicles, pats = [(waves (run start times), share of daily volume)], f = deliveries per day,
# road_km = origin of today's road vehicle.
BIKE, VAN, TRUCK = "e-cargo bike", "e-van 3.5t", "e-truck 18t"
SEG = {
    "pharmacy":   dict(label="Pharmacies", eup=0.5, kg=300, ret=0.8, chill=0.10, gdp=True, s_fix=4, s_eup=4,
                       veh=(BIKE, VAN, TRUCK), road_km=50, why="wholesaler totes, 1 roll container a day; 80 % comes back (totes, cool boxes, returns) [mentor brief]"),
    "post":       dict(label="Post offices", eup=4.0, kg=400, ret=0.3, chill=0.0, gdp=False, s_fix=4, s_eup=3,
                       veh=(VAN, TRUCK), road_km=50, why="parcels + letters for counters and PO boxes, about 8 roll containers"),
    "gastro":     dict(label="Gastro (restaurants, cafés, bars)", eup=None, kg=350, ret=0.3, chill=0.40, gdp=False,
                       s_fix=4, s_eup=4, veh=(BIKE, VAN, TRUCK), road_km=50,
                       why="restaurant 0.6, fast food 0.4, café/bar/pub 0.25 EUP/day; crates and empties back"),
    "bakery":     dict(label="Bakery and pastry shops", eup=1.0, kg=200, ret=0.5, chill=0.30, gdp=False, s_fix=4,
                       s_eup=4, veh=(BIKE, VAN, TRUCK), road_km=50,
                       why="outlet supplied by a central bakery before opening; bread crates back. Fits only where production sits outside the city"),
    "fresh":      dict(label="Butchers, delis, greengrocers", eup=0.5, kg=350, ret=0.3, chill=0.60, gdp=False, s_fix=4,
                       s_eup=4, veh=(BIKE, VAN, TRUCK), road_km=50, why="fresh produce before opening, mostly chilled"),
    "food_indep": dict(label="Independent grocery and convenience", eup=0.6, kg=350, ret=0.3, chill=0.30, gdp=False,
                       s_fix=5, s_eup=4, veh=(VAN, TRUCK), road_km=50, why="several wholesalers today, small drops"),
    "food_chain": dict(label="Supermarket chains (base load)", eup=None, kg=350, ret=0.5, chill=0.30, gdp=False,
                       s_fix=8, s_eup=3, veh=(VAN, TRUCK), road_km=30,
                       why="supermarket 4 EUP/day, chain convenience 1 EUP/day; today full trucks from the chain's own DC ~30 km out; roll cages back"),
    "nonfood":    dict(label="Non-food retail", eup=None, kg=200, ret=0.2, chill=0.0, gdp=False, s_fix=4, s_eup=4,
                       veh=(BIKE, VAN, TRUCK), road_km=50,
                       why="fashion, electronics, books, cosmetics, DIY... 0.1-0.5 EUP/day by type; packaging and returns back"),
    "construction": dict(label="Construction sites", eup=0.9, kg=800, ret=0.4, chill=0.0, gdp=False, s_fix=10,
                         s_eup=6, veh=(TRUCK,), road_km=50,
                         why="modello1: ~0.9 EUP/site/day of 800 kg pallets, e-truck only; waste and empty pallets back"),
}
OPT_VEH = set()     # optional hub vehicle types added on top of the base set (A2 4.25 t van); empty = base case


def base_vehs(seg):
    return tuple(v for v in SEG[seg]["veh"] if v not in OPT_VEH)


GASTRO_EUP = {"restaurant": 0.6, "fast_food": 0.4, "cafe": 0.25, "bar": 0.25, "pub": 0.25}
NONFOOD = {   # sub-type: (EUP/day, shop tags)
    "fashion": (0.15, {"clothes", "shoes", "boutique", "fashion_accessories", "bag", "leather", "jewelry", "watches",
                       "second_hand", "wigs", "sports", "outdoor"}),
    "electronics": (0.15, {"electronics", "computer", "mobile_phone", "telecommunication", "hifi", "camera", "video_games",
                           "games", "photo", "music", "musical_instrument"}),
    "books_paper": (0.10, {"books", "stationery", "newsagent", "copyshop", "art", "frame", "craft", "gift", "toys", "party",
                           "model", "collector", "antiques"}),
    "health_beauty": (0.20, {"cosmetics", "perfumery", "chemist", "optician", "hearing_aids", "medical_supply",
                             "nutrition_supplements", "health_food", "erotic", "e-cigarette", "cannabis", "tobacco"}),
    "home_diy": (0.40, {"hardware", "doityourself", "paint", "garden_centre", "electrical", "flooring", "bathroom_furnishing",
                        "lighting", "houseware", "kitchen", "household_linen", "fabric", "pottery", "trade", "car_parts"}),
    "furniture": (0.30, {"furniture", "bed", "interior_decoration", "carpet"}),
    "drinks_specialty": (0.30, {"wine", "alcohol", "beverages", "coffee", "tea", "chocolate", "confectionery"}),
    "kiosk": (0.10, {"kiosk"}),
    "department": (2.0, {"department_store", "mall", "variety_store", "general"}),
    "other_retail": (0.10, {"florist", "bicycle", "pet", "sports", "motorcycle", "charity", "weapons", "scuba_diving", "yes"}),
}
SERVICES = {"hairdresser", "beauty", "massage", "tailor", "travel_agency", "dry_cleaning", "laundry", "car_repair", "car",
            "tattoo", "vacant", "no", "ticket", "shoe_repair", "repair", "locksmith", "pet_grooming", "rental", "storage_rental",
            "motorcycle_repair", "auction_house", "outpost", "funeral_directors", "estate_agent", "money_lender",
            "pawnbroker", "bookmaker", "lottery"}
FOOD_INDEP = {"convenience", "supermarket", "grocery", "food", "farm"}
FRESH = {"butcher", "deli", "greengrocer", "cheese", "seafood"}
BAKERY = {"bakery", "pastry"}


def sched(seg, fp=4):
    """Run patterns [(waves, share)]. Times are run starts at the hub [OURS]."""
    if seg == "pharmacy":
        return [([7.0 + i * 12.0 / fp], 1.0 / fp) for i in range(fp)]
    if seg in NEW_SEGS:
        return NEW_SEGS[seg]["sched"]
    return {
        "post": [([8.0], 0.6), ([15.0], 0.4)],                       # morning drop + afternoon drop/pickup
        "gastro": [([6.0, 8.0], 1.0)],                               # once a day, before lunch prep (06-10)
        "bakery": [([4.75, 5.5], 1.0)],                              # before opening (05-07); vans/bikes may leave < 05
        "fresh": [([5.5, 7.0], 1.0)],
        "food_indep": [([6.0, 7.5], 1.0)],
        "food_chain": [([5.25, 6.5], 0.7), ([14.0], 0.3)],           # trucks from 05:00 (night ban); afternoon top-up
        "nonfood": [([7.0, 8.5], 1.0)],                              # before shops open
        "construction": [([7.0, 8.0, 9.0], 1.0)],                    # once a day 07-11, e-trucks
    }[seg]


def freq(seg, fp=4):
    return {"pharmacy": fp, "post": 2, "food_chain": 2}.get(seg, 1)


# [OURS] delivery window per wave (h): the road wave must finish its city part inside it (CST runs stay <= 2 h each
# and use several waves inside the same window)
WIN_H = {"pharmacy": 2.0, "post": 2.0, "gastro": 4.0, "bakery": 2.0, "fresh": 3.0, "food_indep": 3.0, "food_chain": 3.0,
         "nonfood": 3.0, "construction": 4.0}

# [OURS] clock window of the (first) road wave, consistent with sched(); the city part of the wave must fit inside it.
ROAD_WIN = {"pharmacy": (7.0, 9.0), "post": (8.0, 10.0), "gastro": (6.0, 10.0), "bakery": (5.0, 7.0), "fresh": (5.0, 8.0),
            "food_indep": (6.0, 9.0), "food_chain": (5.0, 8.0), "nonfood": (7.0, 10.0), "construction": (7.0, 11.0)}
# Night/Sunday ban 22-05 for vehicles > 3.5 t [CST 1_Road_Baseline rules; handbook 5.8]. Exemption by goods type
# [FINDINGS W01: VRV Art. 91a para. 1 let. g, fresh food with use-by <= 30 days, at most 25 % other goods]:
# bakery and fresh (butcher/deli/greengrocer) loads are >= 75 % fresh -> exempt [OURS: classification];
# gastro, independent grocery, supermarket-chain mixed loads, non-food, pharma, post parcels, construction -> not exempt
# (mixed loads with > 25 % non-fresh lose the exemption, W01/W13). Vans <= 3.5 t are never under the ban.
NIGHT_EXEMPT = {"bakery": True, "fresh": True}
BAN_END_H = P.heavy_earliest_h          # 05:00 (modello1 params, from the CST rule)
ROAD_VEH = ("diesel van 3.5t", "diesel truck 18t")   # road vehicle options [CST 2_Vehicle_Costs via params]
PLATFORM_KM = 12.0                       # [OURS, pharma_mentor_brief: Regensdorf ~12 km from the districts] road (c)
PLATFORM_SEGS = ("pharmacy", "post", "nonfood")   # [OURS] today served via a carrier/wholesaler platform near the city


# ---------------------------------------------------------------- MERGE: modello1 products as new segments
# All volumes, weights, stop times, windows, fleets and the night-ban status come from modello1 params.PRODUCTS
# [modello1 ASS]; points from modello1's OSM caches [OSM]. Ours: return shares (modello1 has none), wave times inside
# the modello1 window, expected volume per point (EUP/stop x active share on every point, instead of a random 80 %).
NEW_SEGS = {
    "auto_parts": dict(osm="osm_garages.json", label="Car repair shops (auto parts)", ret=0.3,
                       ret_why="[OURS] old parts for core refund, battery returns, empty totes",
                       sched=[([5.75], 1.0)]),          # [OURS] one wave, first stop ~06:00, inside modello1 06:00-07:30
    "institutions": dict(osm="osm_institutions.json", label="Hospitals, care homes, canteens", ret=0.3,
                         ret_why="[OURS] crates and thermo boxes, as gastro",
                         sched=[([5.25, 6.0], 1.0)]),   # [OURS] two waves inside modello1 05:30-08:00 (e-truck >= 05:00)
}
NEW_DEDUP_M = 30.0                       # [OURS] dedupe radius vs points already in the zh_pois segments


def enable_newsegs():
    for s_, ns in NEW_SEGS.items():
        if s_ in SEG:
            continue
        m = P.products[s_]                   # [modello1 ASS] params.PRODUCTS
        SEG[s_] = dict(label=ns["label"], eup=m["eup_per_stop"] * m["active_share"], kg=m["t_per_eup"] * 1000,
                       ret=ns["ret"], chill=m["chilled_share"], gdp=bool(m["temp_vehicle"]),
                       s_fix=m["service_fixed_min"], s_eup=m["service_min_per_eup"], veh=tuple(m["hub_fleet"]),
                       road_km=50, why=f"modello1 {s_}: {m['eup_per_stop']} EUP/stop x active {m['active_share']}; "
                                        f"returns {ns['ret_why']}")
        WIN_H[s_] = m["window"][1] - m["window"][0]
        ROAD_WIN[s_] = tuple(m["window"])
        if m.get("night_ban_exempt"):
            NIGHT_EXEMPT[s_] = True
        assert set(m["road_fleet"]) <= set(ROAD_VEH)


DEDUP_LOG = {}


def new_seg_points(pts):
    """Points of the new segments inside the City of Zurich box (extent of the zh_pois points; modello1's caches use a
    wider bbox, e.g. Zumikon, Duebendorf), minus duplicates of points already in the zh_pois segments: same OSM id, or
    < NEW_DEDUP_M with a shared name word (>= 4 letters) [OURS: a bare 30 m rule would drop garages next to kebab
    shops; the shared word catches e.g. a care home mapped also as its own cafe]."""
    words = lambda n: {w for w in n.lower().replace("-", " ").split() if len(w) >= 4}
    ids = {p_.get("oid") for p_ in pts}
    out = []
    DEDUP_LOG.clear()
    zp = [p_ for p_ in pts if p_["seg"] != "construction"]          # zh_pois points = City of Zurich (wikidata Q72)
    box = (min(q["lat"] for q in zp), max(q["lat"] for q in zp), min(q["lon"] for q in zp), max(q["lon"] for q in zp))
    for s_, ns in NEW_SEGS.items():
        log = DEDUP_LOG.setdefault(s_, dict(osm=0, outside_city_box=0, same_id=0, near_same_name=0, kept=0, dropped=[]))
        for c in json.load(open(M1_DATA / ns["osm"])):
            log["osm"] += 1
            if not (box[0] <= c["lat"] <= box[1] and box[2] <= c["lon"] <= box[3]):   # modello1 caches use a wider
                log["outside_city_box"] += 1; log["dropped"].append(f"{c['name']} (outside city)"); continue   # bbox
            if c["id"] in ids:
                log["same_id"] += 1; log["dropped"].append(c["name"]); continue
            near = [q for q in pts if abs(q["lat"] - c["lat"]) < 0.0005 and abs(q["lon"] - c["lon"]) < 0.0007
                    and L.hav((q["lat"], q["lon"]), (c["lat"], c["lon"])) / L.CIRC * 1000 < NEW_DEDUP_M
                    and words(q["name"]) & words(c.get("name", ""))]
            if near:
                log["near_same_name"] += 1; log["dropped"].append(f"{c['name']} = {near[0]['seg']}:{near[0]['name']}")
                continue
            log["kept"] += 1
            out.append(dict(seg=s_, sub=s_, lat=c["lat"], lon=c["lon"], name=c.get("name", ""), oid=c["id"],
                            eup=SEG[s_]["eup"]))
    return out


# ---------------------------------------------------------------- points
def dedupe(pts, r_m=20):
    out, grid = [], defaultdict(list)
    for p_ in pts:
        key = (round(p_["lat"] * 2000), round(p_["lon"] * 1400))
        dup = False
        for dk in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
            for q in grid[(key[0] + dk[0], key[1] + dk[1])]:
                if q["name"] and q["name"] == p_["name"] and q["seg"] == p_["seg"] \
                        and L.hav((q["lat"], q["lon"]), (p_["lat"], p_["lon"])) / L.CIRC * 1000 < r_m:
                    dup = True
        if not dup:
            grid[key].append(p_); out.append(p_)
    return out


def load_points():
    d = json.load(open(POIS))
    pts, dropped = [], Counter()
    for e in d["elements"]:
        t = e.get("tags", {})
        lat = e.get("lat") or (e.get("center") or {}).get("lat")
        lon = e.get("lon") or (e.get("center") or {}).get("lon")
        if lat is None:
            continue
        name = t.get("name", "")
        brand = (t.get("brand") or name).lower()
        am, sh = t.get("amenity"), t.get("shop")
        seg = sub = None
        eup = None
        if am == "pharmacy":
            seg = "pharmacy"
        elif am == "post_office":
            seg = "post"
        elif am in GASTRO_EUP:
            seg, sub, eup = "gastro", am, GASTRO_EUP[am]
        elif sh in BAKERY:
            seg = "bakery"
        elif sh in FRESH:
            seg = "fresh"
        elif sh in FOOD_INDEP:
            if any(brand.startswith(c) or c in brand.split() for c in CHAINS):
                seg, sub = "food_chain", sh
                eup = 4.0 if sh == "supermarket" else 1.0
            else:
                seg, sub = "food_indep", sh
        elif sh in SERVICES or sh is None:
            dropped[sh or am] += 1
            continue
        else:
            for k, (e_, tags) in NONFOOD.items():
                if sh in tags:
                    seg, sub, eup = "nonfood", k, e_
                    break
            else:
                seg, sub, eup = "nonfood", "other_retail", NONFOOD["other_retail"][0]
        cfg = SEG[seg]
        pts.append(dict(seg=seg, sub=sub or seg, lat=lat, lon=lon, name=name, oid=f"{e.get('type')}/{e.get('id')}",
                        eup=eup if eup is not None else cfg["eup"]))
    for c in json.load(open(CONSTR)):
        pts.append(dict(seg="construction", sub="construction", lat=c["lat"], lon=c["lon"], name=c.get("name", ""),
                        eup=SEG["construction"]["eup"]))
    if MERGE["newsegs"]:
        enable_newsegs()
        pts += new_seg_points(pts)
    n0 = len(pts)
    pts = dedupe(pts)
    retail = [p_ for p_ in pts if p_["seg"] in ("bakery", "fresh", "food_indep", "food_chain", "nonfood")]
    scale = CITY_RETAIL_SITES / len(retail)
    for p_ in retail:
        p_["eup"] = round(p_["eup"] * scale, 4)
    if KNOB["eup_per_stop"] != 1.0:                       # sensitivity: pallets per stop (drop size)
        for p_ in pts:
            p_["eup"] = round(p_["eup"] * KNOB["eup_per_stop"], 4)
    if KNOB["volume"] != 1.0:                             # sensitivity: daily volume via number of points [OURS]
        import random
        rnd = random.Random(7)
        if KNOB["volume"] < 1.0:
            pts = [p_ for p_ in pts if rnd.random() < KNOB["volume"]]
        else:
            extra = []
            for p_ in pts:
                k = int(KNOB["volume"] - 1.0) + (1 if rnd.random() < (KNOB["volume"] - 1.0) % 1.0 else 0)
                for _ in range(k):   # clone 0-300 m away: new receivers in the same streets
                    extra.append(dict(p_, lat=p_["lat"] + rnd.uniform(-0.0027, 0.0027), lon=p_["lon"] + rnd.uniform(-0.004, 0.004)))
            pts = pts + extra
    return pts, dict(osm_objects=len(d["elements"]), kept=n0, after_dedupe=len(pts), dropped_services=sum(dropped.values()),
                     dropped_top=dropped.most_common(12), retail_points=len(retail), retail_scale=round(scale, 3),
                     gastro_points=sum(1 for p_ in pts if p_["seg"] == "gastro"))


# ---------------------------------------------------------------- hubs
def candidates():
    out = []
    for c in json.load(open(INDUS)):
        dkm = L.hav(HB, (c["lat"], c["lon"])) / L.CIRC
        if dkm <= 9.0:
            zone = P.zone(dkm)
            out.append(dict(c, zone=zone, rent_m2=P.space_m2_cost(zone), d_hb_km=round(dkm, 2)))
    return out


def pmedian(pts, cands, k):
    """Weighted p-median (EUP x road km) + rent of the area each hub needs; greedy add then swap."""
    W = [(p_["lat"], p_["lon"], p_["eup"]) for p_ in pts]
    D = [[L.hav((c["lat"], c["lon"]), (a, b)) for a, b, _ in W] for c in cands]

    def cost(sel):
        tot, load = 0.0, Counter()
        for j, (_, _, w) in enumerate(W):
            i = min(sel, key=lambda i: D[i][j])
            tot += w * D[i][j] * 2 * 1.6                         # [ASS] ~1.6 CHF per vehicle-km-share per EUP (van, 20 km/h)
            load[i] += w
        for i in sel:
            area = load[i] * (P.m2_per_eup_day + 0.1 * P.m2_per_vehicle)   # goods + fleet parking (~0.1 vehicles per EUP/day [CALC 1st run])
            if area > cands[i]["site_m2"]:
                tot += 1e6                                       # lot too small
            tot += area * cands[i]["rent_m2"] / 300
        return tot

    sel = []
    for _ in range(k):
        best = min((i for i in range(len(cands)) if i not in sel), key=lambda i: cost(sel + [i]))
        sel.append(best)
    improved = True
    while improved:
        improved = False
        for a in list(sel):
            for b in range(len(cands)):
                if b in sel:
                    continue
                trial = [b if x == a else x for x in sel]
                if cost(trial) < cost(sel) - 1e-6:
                    sel, improved = trial, True
    return [cands[i] for i in sel]


# ---------------------------------------------------------------- loops
def runs_of_sector(sec, hubxy, waves_t, share, seg, vehs=None):
    cfg = SEG[seg]
    vis = sec
    km, _ = L.tour(hubxy, [dict(lat=q["lat"], lon=q["lon"]) for q in vis])
    e_out = sum(q["eup"] for q in vis) * share
    e_back = e_out * cfg["ret"]
    kg_out = e_out * cfg["kg"]
    kg_back = e_back * cfg["kg"] * 0.5
    svc = sum(cfg["s_fix"] + cfg["s_eup"] * q["eup"] * share + L.PICK_MIN_PER_EUP * q["eup"] * share * cfg["ret"]
              for q in vis) / 60
    chilled = cfg["gdp"] or cfg["chill"] >= 0.25
    best = None
    for v in (cfg["veh"] if vehs is None else vehs):
        V = VEHICLES[v]
        if not L.cap_ok(v, max(e_out, e_back), max(kg_out, kg_back)):
            continue
        if V["heavy"] and waves_t < P.heavy_earliest_h:
            continue
        dur = km / L.SPEED[v] + 0.1 + svc
        if dur > L.MAX_RUN_H:
            continue
        nh = night_h(waves_t, waves_t + dur)        # A3: driver hours of this run inside 23-06 (0 cost at rate 0)
        var = (V["c_km"] * km + V["c_h"] * dur + night_rate_h(v) * nh) \
            * (1 + S["chilled"] * chilled) * (1 + S["congestion"])
        if best is None or var < best["var"]:
            best = dict(var=var, veh=v, t=waves_t, dur=dur, km=km, eup=e_out, back=e_back,
                        fill_out=e_out / V["floor_eup"], fill_back=e_back / V["floor_eup"], night_h=nh)
    return best


def pattern_runs(pts, hubxy, seg, waves, share, vehs=None):
    """Smallest feasible sweep partition, then up to +8 sectors for the lowest variable cost."""
    if not pts:
        return []
    n = len(pts)
    cfg = SEG[seg]
    tot_e = sum(q["eup"] for q in pts) * share
    vl = cfg["veh"] if vehs is None else vehs
    capv = max(VEHICLES[v]["floor_eup"] for v in vl)
    svc_tot = sum(cfg["s_fix"] + cfg["s_eup"] * q["eup"] * share for q in pts) / 60
    k0 = max(1, math.ceil(tot_e / capv), math.ceil(svc_tot / (L.MAX_RUN_H * 0.8)))
    best, k, tried_after = None, k0, 0
    while k <= n and tried_after < 8:
        secs = [s_ for s_ in L.sweep(hubxy, pts, k) if s_]
        rr = []
        ok = True
        for i, s_ in enumerate(secs):
            r = runs_of_sector(s_, hubxy, waves[i % len(waves)], share, seg, vehs)
            if r is None:
                ok = False
                break
            r["_sec"], r["_share"] = s_, share
            rr.append(r)
        if ok:
            c = sum(r["var"] for r in rr)
            if best is None or c < best[0]:
                best = (c, rr)
            tried_after += 1
        k += 1 if n < 200 else max(1, k // 25)
    if best is None:
        raise RuntimeError(f"no feasible partition for {seg} ({n} stops)")
    return best[1]


def pooled(allruns):
    fleet = {}
    for v in sorted({x["veh"] for x in allruns}):
        rs = [x for x in allruns if x["veh"] == v]
        if not rs:
            continue
        ev = sorted([(x["t"], 1) for x in rs] + [(x["t"] + x["dur"], -1) for x in rs], key=lambda e: (e[0], e[1]))
        cur = n = 0
        for _, d in ev:
            cur += d; n = max(n, cur)
        busy = sum(x["dur"] for x in rs)
        paid = n * max(L.MIN_PAID_H, busy / n + L.PREP_H)
        if MERGE["one_tour"]:    # modello1 rule: one tour per vehicle, each paid its own minimum shift [OURS 4 h]
            n, paid = len(rs), sum(max(L.MIN_PAID_H, x["dur"] + L.PREP_H) for x in rs)
        fleet[v] = dict(n=n, busy=busy, paid=paid, idle=(paid - busy) * VEHICLES[v]["c_h"] * (1 + S["congestion"]))
    return fleet


SEG_TOL = 1.0   # [OURS] an optional vehicle may not make any segment dearer by more than 1 CHF/EUP (per hub)
PEN_W = (1.0, 3.0, 10.0, 100.0)   # [CALC] penalty weights of the fleet-mix search (multi-start, best feasible kept)


def hub_run_cost(runs, rent):
    """Run-dependent hub cost per segment, exactly as system() books it: variable run cost + pooled idle time of the
    paid minimum shift (spread by busy hours per vehicle type) + vehicle parking space and charger."""
    fleet = pooled(runs)
    c, busy = Counter(), Counter()
    bt = defaultdict(Counter)
    for r in runs:
        c[r["seg"]] += r["var"]; busy[r["seg"]] += r["dur"]; bt[r["veh"]][r["seg"]] += r["dur"]
    for v, fl in fleet.items():
        tot = sum(bt[v].values()) or 1.0
        for s, b in bt[v].items():
            c[s] += fl["idle"] * b / tot
    nveh = sum(fl["n"] for fl in fleet.values())
    bsum = sum(busy.values()) or 1.0
    for s in busy:
        c[s] += nveh * (P.m2_per_vehicle * rent + P.charger_chf_year) / 300 * busy[s] / bsum
    return c


def fleet_mix(pats, hubxy, rent, e_hub, max_pass=12):
    """Fleet mix per hub with the minimum shift in the choice (local search over vehicle-type assignment).
    Objective = the hub's run-dependent cost (variable + pooled idle of the paid minimum shift + parking/charger),
    i.e. what system() books. Moves: (1) re-plan a whole pattern with another vehicle set (base set, all allowed,
    or all allowed minus one base type); (2) move one run to/from an optional type. Constraint: no segment of the hub
    above its base-set cost + SEG_TOL CHF/EUP (penalty weights PEN_W during the search). Starts: base-set runs (today's)
    and every pattern on all allowed types; the cheapest feasible end point is kept, the base set is always feasible,
    so an optional type never raises the total."""
    base_runs = [list(p_["runs"]) for p_ in pats]
    base_c = hub_run_cost([r for rr in base_runs for r in rr], rent)
    cap = {s: base_c[s] + SEG_TOL * e_hub[s] for s in base_c}

    def score(cur, w=10.0):
        c = hub_run_cost([r for rr in cur for r in rr], rent)
        over = sum(max(0.0, c[s] - cap.get(s, 0.0)) for s in c)
        return sum(c.values()) + w * over, over <= 1e-6

    opt = [len(SEG[p_["seg"]]["veh"]) > len(base_vehs(p_["seg"])) for p_ in pats]
    cands = []
    for i, p_ in enumerate(pats):
        s = p_["seg"]; full = tuple(SEG[s]["veh"]); bv = base_vehs(s)
        cl = [base_runs[i]]
        if opt[i]:
            for vs in [full] + [tuple(v for v in full if v != b) for b in bv if len(bv) > 1]:
                try:
                    rr = pattern_runs(p_["sp"], hubxy, s, p_["waves"], p_["share"], vs)
                except RuntimeError:
                    continue
                for r in rr:
                    r["seg"] = s
                cl.append(rr)
        cands.append(cl)

    def search(cur, w):
        cur = [list(rr) for rr in cur]
        best, _ = score(cur, w)
        for _ in range(max_pass):
            improved = False
            for i, cl in enumerate(cands):
                for rr in cl[1 if len(cl) == 1 else 0:]:
                    old = cur[i]; cur[i] = list(rr)
                    sc, _ = score(cur, w)
                    if sc < best - 1e-6:
                        best, improved = sc, True
                    else:
                        cur[i] = old
            for i, rr in enumerate(cur):
                if not opt[i]:
                    continue
                s = pats[i]["seg"]
                for j in range(len(rr)):
                    r0 = rr[j]
                    for v in SEG[s]["veh"]:
                        if v == r0["veh"] or (v not in OPT_VEH and r0["veh"] not in OPT_VEH):
                            continue
                        r1 = runs_of_sector(r0["_sec"], hubxy, r0["t"], r0["_share"], s, (v,))
                        if r1 is None:
                            continue
                        r1.update(seg=s, _sec=r0["_sec"], _share=r0["_share"])
                        rr[j] = r1
                        sc, _ = score(cur, w)
                        if sc < best - 1e-6:
                            best, improved, r0 = sc, True, r1
                        else:
                            rr[j] = r0
            if not improved:
                break
        return cur

    best_cur, best_sc = base_runs, score(base_runs)[0]
    for start in (base_runs, [cl[1] if len(cl) > 1 else cl[0] for cl in cands]):
        for w in PEN_W:
            cur = search(start, w)
            sc, ok = score(cur)
            if ok and sc < best_sc - 1e-6:
                best_cur, best_sc = cur, sc
    return [r for rr in best_cur for r in rr]


def system(pts, hubs, fp=4):
    segs = sorted({p_["seg"] for p_ in pts})
    other2 = 2 * sum(lo + P.handling_level * (hi - lo) for k, (lo, hi) in HANDLING_A.items() if k not in ("personnel", "building"))
    staff_min = P.unload_min_per_container + P.min_per_move
    assign = defaultdict(list)
    for p_ in pts:
        h = min(range(len(hubs)), key=lambda i: L.hav((hubs[i]["lat"], hubs[i]["lon"]), (p_["lat"], p_["lon"])))
        assign[h].append(p_)
    seg_cost = defaultdict(float)
    seg_busy = defaultdict(float)
    prof_in = {s: [0.0] * 24 for s in segs}
    prof_out = {s: [0.0] * 24 for s in segs}
    hub_rows, all_runs = [], []
    eup = Counter(); ret = Counter(); fills = defaultdict(list)
    night_drv, night_stf, delivered = Counter(), Counter(), Counter()     # A3
    dpts = defaultdict(set)                                                # MERGE check: points on some run
    for p_ in pts:
        eup[p_["seg"]] += p_["eup"]; ret[p_["seg"]] += p_["eup"] * SEG[p_["seg"]]["ret"]
    for h, hp in assign.items():
        hubxy = (hubs[h]["lat"], hubs[h]["lon"])
        runs, pats = [], []
        for s in segs:
            sp = [p_ for p_ in hp if p_["seg"] == s]
            for waves, share in sched(s, fp):
                rr = pattern_runs(sp, hubxy, s, waves, share, base_vehs(s))
                for r in rr:
                    r["seg"] = s
                    runs.append(r)
                pats.append(dict(seg=s, sp=sp, waves=waves, share=share, runs=rr))
        if OPT_VEH:
            e_hub = Counter()
            for p_ in hp:
                e_hub[p_["seg"]] += p_["eup"]
            runs = fleet_mix(pats, hubxy, hubs[h]["rent_m2"], e_hub)
        fleet = pooled(runs)
        # A3 night: vehicle prep (PREP_H before each vehicle's first run; greedy assignment = pooled() fleet size).
        # The rest of the paid minimum shift is idle after the first run; all runs start >= 04:45, so it is daytime [OURS].
        import heapq
        for v in fleet:
            busy_end = []
            for r in sorted((x for x in runs if x["veh"] == v), key=lambda x: x["t"]):
                if busy_end and busy_end[0] <= r["t"] + 1e-9 and not MERGE["one_tour"]:
                    heapq.heapreplace(busy_end, r["t"] + r["dur"])
                else:
                    heapq.heappush(busy_end, r["t"] + r["dur"])
                    nh = night_h(r["t"] - L.PREP_H, r["t"])
                    seg_cost[r["seg"]] += night_rate_h(v) * nh * (1 + S["congestion"])
                    night_drv[r["seg"]] += nh
        for r in runs:
            night_drv[r["seg"]] += r.get("night_h", 0.0)
            delivered[r["seg"]] += r["eup"]
            for q in r.get("_sec", ()):
                dpts[r["seg"]].add(id(q))
        for r in runs:
            seg_cost[r["seg"]] += r["var"]
            seg_busy[r["seg"]] += r["dur"]
            fills[r["seg"]].append((r["fill_out"], r["fill_back"]))
            dep = r["t"] - LEAD_IN_H
            for hh in range(math.floor(dep - 1), math.ceil(dep) + 1):
                a, b = max(dep - 1, hh), min(dep, hh + 1)
                if b > a:
                    prof_in[r["seg"]][hh % 24] += r["eup"] * (b - a)
            up = r["t"] + BACK_H
            for hh in range(math.floor(up - 1), math.ceil(up) + 1):
                a, b = max(up - 1, hh), min(up, hh + 1)
                if b > a:
                    prof_out[r["seg"]][hh % 24] += r["back"] * (b - a)
        for v, fl in fleet.items():
            bt = Counter()
            for r in runs:
                if r["veh"] == v:
                    bt[r["seg"]] += r["dur"]
            tot = sum(bt.values()) or 1.0
            for s, b in bt.items():
                seg_cost[s] += fl["idle"] * b / tot
        # hub: handling, staff, space, chargers
        e_h = Counter(); r_h = Counter()
        for p_ in hp:
            e_h[p_["seg"]] += p_["eup"]; r_h[p_["seg"]] += p_["eup"] * SEG[p_["seg"]]["ret"]
        moved = {s: e_h[s] + r_h[s] for s in e_h}
        mv = sum(moved.values()) or 1.0
        staff_h = max(mv * staff_min / 60 / STAFF_UTIL, MIN_PRESENCE_H) + DISPATCH_H
        nveh = sum(fl["n"] for fl in fleet.values())
        rent = hubs[h]["rent_m2"]
        area_goods = {s: e_h[s] * P.m2_per_eup_day / max(1.0, freq(s, fp) / 2) for s in e_h}
        area = sum(area_goods.values()) + nveh * P.m2_per_vehicle
        busy_h = Counter()
        for r in runs:
            busy_h[r["seg"]] += r["dur"]
        bsum = sum(busy_h.values()) or 1.0
        # A3 night: hub staff. Moves happen when the goods are there (outbound: HUB_OUT_WIN_H before the run start,
        # from the funicular timing; returns: HUB_BACK_WIN_H after the vehicle is back). If the minimum presence binds,
        # its 04-20 shift counts; the dispatcher's DISPATCH_H shift starts with the hub's first move [OURS].
        mv_night = Counter()
        for r in runs:
            t0_, t1_ = r["t"] - HUB_OUT_WIN_H, r["t"] + r["dur"]
            mv_night[r["seg"]] += r["eup"] * night_h(t0_, r["t"]) / HUB_OUT_WIN_H \
                + r["back"] * night_h(t1_, t1_ + HUB_BACK_WIN_H) / HUB_BACK_WIN_H
        var_h = mv * staff_min / 60 / STAFF_UTIL
        first = min(r["t"] for r in runs) - HUB_OUT_WIN_H
        fix_night = night_h(first, first + DISPATCH_H) + (night_h(4.0, 4.0 + MIN_PRESENCE_H) if var_h < MIN_PRESENCE_H else 0.0)
        for s in e_h:
            nh = (mv_night[s] * staff_min / 60 / STAFF_UTIL if var_h >= MIN_PRESENCE_H else 0.0) + fix_night * moved[s] / mv
            seg_cost[s] += NIGHT["rate"] * STAFF_COST_H * nh
            night_stf[s] += nh
        for s in e_h:
            seg_cost[s] += moved[s] * other2 + staff_h * STAFF_COST_H * moved[s] / mv
            seg_cost[s] += area_goods[s] * rent / 300
            seg_cost[s] += nveh * (P.m2_per_vehicle * rent + P.charger_chf_year) / 300 * busy_h[s] / bsum
            seg_cost[s] += e_h[s] * SEG[s]["chill"] * cool_chf(s)
        # docks: peak inbound EUP per hour at this hub / 21 EUP per unloading point per hour [S0 hub thread]
        pin = [0.0] * 24
        for r in runs:
            pin[int(r["t"] - 0.5) % 24] += r["eup"]
        hub_rows.append(dict(name=hubs[h].get("name") or hubs[h]["id"], id=hubs[h]["id"], lat=hubs[h]["lat"],
                             lon=hubs[h]["lon"], zone=hubs[h]["zone"], rent_m2=rent, site_m2=hubs[h]["site_m2"],
                             points=len(hp), eup_day=round(sum(e_h.values()), 1), ret_day=round(sum(r_h.values()), 1),
                             area_m2=round(area), fits=area <= hubs[h]["site_m2"], staff_fte=round(staff_h / 8, 1),
                             vehicles={v: fl["n"] for v, fl in fleet.items()}, runs=len(runs),
                             unloading_points=math.ceil(max(pin) / 21), peak_in_eup_h=round(max(pin), 1)))
        all_runs += runs
    seg = {}
    for s in segs:
        fo = fills[s]
        seg[s] = dict(cst_day=round(seg_cost[s], 1), cst=round(seg_cost[s] / eup[s], 2), eup_day=round(eup[s], 1),
                      ret_day=round(ret[s], 1), points=sum(1 for p_ in pts if p_["seg"] == s), f=freq(s, fp),
                      fill_out=round(sum(a for a, _ in fo) / len(fo), 3), fill_back=round(sum(b for _, b in fo) / len(fo), 3),
                      runs=len(fo), busy_h=round(seg_busy[s], 2), moved_day=round(eup[s] + ret[s], 1))
    total = sum(seg_cost.values())
    out = dict(fp=fp, hubs=hub_rows, seg=seg, total_day=round(total), runs=len(all_runs),
               vehicles=sum(sum(h["vehicles"].values()) for h in hub_rows),
               prof_in={s: [round(x, 1) for x in v] for s, v in prof_in.items()},
               prof_out={s: [round(x, 1) for x in v] for s, v in prof_out.items()})
    if NIGHT["report"]:
        out["night_h"] = {s: dict(cst_driver=round(night_drv[s], 1), cst_staff=round(night_stf[s], 1)) for s in segs}
        out["delivered_eup"] = {s: round(delivered[s], 1) for s in segs}
        out["delivered_points"] = {s: len(dpts[s]) for s in segs}
    return out


# ---------------------------------------------------------------- road
_RT = {}


def road_avail_h(seg, v, origin):
    """Hours available for the city part of a road wave [CALC]: window end - earliest arrival at the city entry.
    Heavy vehicles (> 3.5 t) without the fresh-food exemption may not leave before 05:00, so they arrive at
    05:00 + origin/highway speed at the earliest. Everyone else may leave as early as needed (night departure);
    no off-hours surcharge is charged on either chain in this engine, so the early departure is never dearer than a
    later one (FINDINGS W14 bug 2 cannot occur here)."""
    a, b = ROAD_WIN[seg]
    if VEHICLES[v]["heavy"] and not NIGHT_EXEMPT.get(seg, False):
        a = max(a, BAN_END_H + origin / L.HW_KMH)
    return max(0.0, b - a)


def road_seg(pts, seg, f, origin=None):
    """Each wave from the origin (50 km; food_chain 30 km; or `origin` km, e.g. a platform); sweep sectors from the
    city entry; cheapest of diesel van / 18 t per sector; the city part of a wave must fit the clock window left by
    the night rule (road_avail_h); paid like loops.road."""
    cfg = SEG[seg]
    origin = cfg["road_km"] if origin is None else origin
    key = (seg, f, origin, len(pts), round(sum(q["lat"] * 7 + q["lon"] for q in pts), 6))
    if key in _RT:
        return _RT[key]
    chilled = cfg["gdp"] or cfg["chill"] >= 0.25
    n = len(pts)
    tot_e = sum(q["eup"] for q in pts) / f
    svc_tot = sum(cfg["s_fix"] + cfg["s_eup"] * q["eup"] / f + L.PICK_MIN_PER_EUP * q["eup"] / f * cfg["ret"] for q in pts) / 60
    win_len = ROAD_WIN[seg][1] - ROAD_WIN[seg][0]
    k0 = max(1, math.ceil(tot_e / 15), math.ceil(svc_tot / (win_len * 0.8)))
    best, k, after = None, k0, 0
    while k <= n and after < 8:
        cost, ok, nv = 0.0, True, 0
        tm = [0.0, 99.0, 0.0]    # A3: night driver h, earliest departure of wave 1, platform-move EUP inside 23-06
        for sec in L.sweep(L.ENTRY, pts, k):
            if not sec:
                continue
            km_city, _ = L.tour(L.ENTRY, [dict(lat=q["lat"], lon=q["lon"]) for q in sec])
            e_w = sum(q["eup"] for q in sec) / f
            kg_w = e_w * cfg["kg"]
            svc = sum(cfg["s_fix"] + cfg["s_eup"] * q["eup"] / f + L.PICK_MIN_PER_EUP * q["eup"] / f * cfg["ret"] for q in sec) / 60
            choice = None
            for v in ROAD_VEH:
                if seg == "construction" and v == "diesel van 3.5t":
                    continue
                if not L.cap_ok(v, max(e_w, e_w * cfg["ret"]), kg_w):
                    continue
                city_h = km_city / L.SPEED[v] + svc
                if city_h > road_avail_h(seg, v, origin):
                    continue
                route_h = 2 * origin / L.HW_KMH + city_h
                paid = max(L.MIN_PAID_H, f * route_h + f * L.PREP_H) if f * route_h <= 9 else f * (route_h + L.PREP_H)
                V = VEHICLES[v]
                # A3 night: first wave's city part starts as late as the window allows (cheapest under a surcharge,
                # W14 bug 2); departure from the origin = city start - origin/highway speed, prep before it. Later
                # waves (f > 1) are afternoon waves (sched) -> daytime. Idle of the paid minimum shift: after -> daytime.
                cstart = ROAD_WIN[seg][1] - city_h
                dep = cstart - origin / L.HW_KMH
                nh = night_h(dep - L.PREP_H, cstart + city_h)
                c = (V["c_km"] * f * (2 * origin + km_city) + V["c_h"] * paid + night_rate_h(v) * nh) \
                    * (1 + S["chilled"] * chilled) * (1 + S["congestion"] + S["fuel_diesel"])
                if choice is None or c < choice[0]:
                    choice = (c, nh, dep, e_w * night_h(dep - PLAT_WIN_H, dep) / PLAT_WIN_H)
            if choice is None:
                ok = False
                break
            cost += choice[0]; nv += 1
            tm[0] += choice[1]; tm[1] = min(tm[1], choice[2]); tm[2] += choice[3]
        if ok:
            if best is None or cost < best[0]:
                best = (cost, nv, tuple(tm))
            after += 1
        k += 1 if n < 200 else max(1, k // 25)
    eday = sum(q["eup"] for q in pts)
    _RT[key] = dict(road=round(best[0] / eday, 2), road_day=round(best[0]), road_vehicles=best[1])
    if NIGHT["report"]:
        _RT[key].update(night_h=best[2][0], dep_first=best[2][1], plat_night_eup=best[2][2])
    return _RT[key]


def road_task(args):
    seg, f = args
    pts, _ = load_points()
    sp = [p_ for p_ in pts if p_["seg"] == seg]
    return seg, f, road_seg(sp, seg, f)


def sys_task(args):
    k, fp = args
    pts, _ = load_points()
    hubs = HUBS[k]
    return k, fp, system(pts, hubs, fp)


# ---------------------------------------------------------------- A1: fair road comparison and headline.json
# python citymodel.py --headline  -> results/headline.json (reuses results/city_hubs.json, K = 3)
N_SHIPPERS = (2, 3, 5)
TRUNK_EUP = 33                           # 40 t semi floor positions [CST 2_Vehicle_Costs via modello1 params VEHICLES]
TRUNK_DOCK_H = 1.0                       # [OURS] 0.5 h loading + 0.5 h unloading per trunk trip


def handling_per_moved_eup(level=None):
    """2 moves per EUP crossing a hub or platform: CST 4_Handling section A non-personnel, non-building lines at
    `level` (0 = low, 1 = high of the CST range) + staff minutes at CST staff cost / utilisation [CST 4, 8; S0/S1]."""
    lv = P.handling_level if level is None else level
    other2 = 2 * sum(lo + lv * (hi - lo) for k, (lo, hi) in HANDLING_A.items() if k not in ("personnel", "building"))
    staff = (P.unload_min_per_container + P.min_per_move) / 60 * STAFF_COST_H / STAFF_UTIL
    return other2 + staff


def trunk_per_eup(seg, f, eup_day):
    """Road (c) trunk: full-as-possible 40 t diesel semi, consolidation hub -> platform (50 - 12 km on the axis
    [OURS]) and back, one or more trips per wave (no free fill: trips = ceil(EUP per wave / 33))."""
    km1 = globals().get("_TRUNK_KM", 50.0) - PLATFORM_KM
    V = VEHICLES["diesel semi 40t"]
    chilled = SEG[seg]["gdp"] or SEG[seg]["chill"] >= 0.25
    trips = f * math.ceil(eup_day / f / TRUNK_EUP - 1e-9)
    c_trip = (V["c_km"] * 2 * km1 + V["c_h"] * (2 * km1 / L.HW_KMH + TRUNK_DOCK_H)) \
        * (1 + S["chilled"] * chilled) * (1 + S["congestion"] + S["fuel_diesel"])
    return trips * c_trip / eup_day, trips


def split_shippers(pts, n, seed=1):
    """N competing shippers, each serving 1/N of the points spread over the same streets [OURS]."""
    import random
    idx = list(range(len(pts)))
    random.Random(seed).shuffle(idx)
    return [[pts[i] for i in idx[j::n]] for j in range(n)]


def road_variants(args):
    seg, f = args
    pts, _ = load_points()
    sp = [p_ for p_ in pts if p_["seg"] == seg]
    eday = sum(q["eup"] for q in sp)
    out = dict(seg=seg, f=f, eup_day=round(eday, 1))
    a = road_seg(sp, seg, f)
    out["a"] = dict(road=a["road"], road_day=a["road_day"], vehicles=a["road_vehicles"],
                    what=f"one shipper per segment, every wave from {SEG[seg]['road_km']} km")
    for n in N_SHIPPERS:
        day, veh = 0.0, 0
        for grp in split_shippers(sp, n):
            if grp:
                r = road_seg(grp, seg, f)
                day += r["road_day"]; veh += r["road_vehicles"]
        out[f"b{n}"] = dict(road=round(day / eday, 2), road_day=round(day), vehicles=veh,
                            what=f"{n} shippers, each its own vehicles over the same streets")
    if seg in PLATFORM_SEGS:
        tr, trips = trunk_per_eup(seg, f, eday)
        hd = handling_per_moved_eup() * (1 + SEG[seg]["ret"])
        cty = road_seg(sp, seg, f, origin=PLATFORM_KM)
        tot = tr + hd + cty["road"]
        out["c"] = dict(road=round(tot, 2), road_day=round(tot * eday), vehicles=cty["road_vehicles"], trunk_trips=trips,
                        parts=dict(trunk=round(tr, 2), platform_handling=round(hd, 2), city_from_platform=cty["road"]),
                        what=f"today's network: semi to a platform {PLATFORM_KM:.0f} km out, 2 handling moves, vans/18 t from there")
    return out


def _sys_fp(fp):
    pts, _ = load_points()
    return fp, system(pts, HUBS[3], fp)


def headline():
    t0 = time.time()
    hubs = json.load(open(HERE / "results" / "city_hubs.json"))
    HUBS[3] = hubs["3"]
    pts, meta = load_points()
    segs = sorted({p_["seg"] for p_ in pts})
    with ProcessPoolExecutor(2) as ex:
        sysr = dict(ex.map(_sys_fp, (2, 4)))
        print("cst done", round(time.time() - t0), flush=True)
        tasks = [(s, freq(s, 2)) for s in segs] + [("pharmacy", 4)]
        roads = list(ex.map(road_variants, tasks))
    print("roads done", round(time.time() - t0), flush=True)
    d_lo = handling_per_moved_eup(P.handling_level) - handling_per_moved_eup(0.0)
    d_hi = handling_per_moved_eup(1.0) - handling_per_moved_eup(P.handling_level)
    rows, extra = {}, {}
    for r in roads:
        s, f = r["seg"], r["f"]
        fp = 4 if (s == "pharmacy" and f == 4) else 2
        sy = sysr[fp]
        cs = sy["seg"][s]
        tot_veh = sy["vehicles"]
        busy_all = sum(x["busy_h"] for x in sy["seg"].values())
        cst = cs["cst"]
        ret = SEG[s]["ret"]
        cand = [r["a"]["road"]] + ([r["c"]["road"]] if "c" in r else [])
        road_base = r["c"]["road"] if "c" in r else r["a"]["road"]
        road_low, road_high = min(cand), r["b3"]["road"]
        row = dict(label=SEG[s]["label"], f=f, points=cs["points"], eup_day=cs["eup_day"], ret_day=cs["ret_day"],
                   night_exempt_road=NIGHT_EXEMPT.get(s, False), road_window=ROAD_WIN[s],
                   road=dict(a=r["a"], **{k: r[k] for k in r if k.startswith("b")}, **({"c": r["c"]} if "c" in r else {})),
                   road_base_variant="c" if "c" in r else "a", road_base=road_base,
                   cst=cst, cst_fleet_equiv=round(tot_veh * cs["busy_h"] / busy_all, 1), cst_runs=cs["runs"],
                   margin=dict(low=round(road_low - (cst + d_hi * (1 + ret)), 2), base=round(road_base - cst, 2),
                               high=round(road_high - (cst - d_lo * (1 + ret)), 2)),
                   margin_day=dict(low=None, base=round((road_base - cst) * cs["eup_day"]), high=None))
        row["margin_day"]["low"] = round(row["margin"]["low"] * cs["eup_day"])
        row["margin_day"]["high"] = round(row["margin"]["high"] * cs["eup_day"])
        (extra if (s == "pharmacy" and f == 4) else rows)[s] = row
    tot_e = sum(x["eup_day"] for x in rows.values())

    def revenue(case):
        best = (0.0, 0.0, [])
        for i in range(0, 4001):
            p = i * 0.1
            inn = [k for k, x in rows.items() if x["margin"][case] >= p]
            rv = p * sum(rows[k]["eup_day"] for k in inn)
            if rv > best[1] + 1e-9:
                best = (round(p, 1), round(rv), inn)
        return dict(price=best[0], revenue_day=best[1], segments=best[2],
                    eup_day=round(sum(rows[k]["eup_day"] for k in best[2]), 1))

    out = dict(
        about="A1 fair road comparison, City of Zurich, K = 3 hubs (Binz/Giesshuebel, Schlachthofareal, Oerlikon), "
              "pharmacy at 2 passes on both chains (today's service). CHF per EUP excl. VAT, COST basis, main haul excluded.",
        tags=dict(rates="[CST 2_Vehicle_Costs, 1_Road_Baseline surcharges, 4_Handling A, 8_Staff via modello1 params]",
                  points="[OSM zh_pois.json + osm_construction.json]",
                  volumes_windows_exemption_platform="[OURS] see citymodel.py SEG, ROAD_WIN, NIGHT_EXEMPT, PLATFORM_KM",
                  night_rule="[FINDINGS W01] VRV Art. 91a: fresh food (>= 75 % of load) exempt from the 22-05 ban"),
        variants=dict(a="one shipper per segment from the consolidation hub (50 km; chains from own DC 30 km) - handbook rule 3",
                      b="2/3/5 shippers per segment over the same streets (today's fragmentation)",
                      c="today's real network for pharmacy, post, non-food: 40 t semi to a platform ~12 km out + 2 handling "
                        "moves + city vehicles from the platform"),
        interval=dict(low="cheapest road of {a, c} and CST handling at the top of the CST 4_Handling range",
                      base="road c where it exists (how these goods travel today), else a; CST at mid handling",
                      high="road b with 3 shippers and CST handling at the bottom of the CST range",
                      handling_delta_per_moved_eup=dict(down=round(d_lo, 2), up=round(d_hi, 2))),
        segments=rows, pharmacy_at_4_passes=extra.get("pharmacy"),
        city=dict(points=sum(x["points"] for x in rows.values()), eup_day=round(tot_e, 1),
                  ret_day=round(sum(x["ret_day"] for x in rows.values()), 1),
                  cst_day=round(sum(x["cst"] * x["eup_day"] for x in rows.values())),
                  road_day={v: round(sum(x["road"][v]["road_day"] if v in x["road"] else x["road"]["a"]["road_day"]
                                         for x in rows.values())) for v in ("a", "b2", "b3", "b5", "c")},
                  margin_day={c: sum(x["margin_day"][c] for x in rows.values()) for c in ("low", "base", "high")},
                  cst_vehicles=sysr[2]["vehicles"], hubs=[h["name"] for h in sysr[2]["hubs"]]),
        revenue_max={c: revenue(c) for c in ("low", "base", "high")},
        notes=["road_day for variant c uses a where a segment has no platform path",
               "no off-hours surcharge on either chain in this engine, so a night departure is never dearer",
               "pharmacy CST fp=2 from the K=3 system run at fp=2"],
        runtime_s=round(time.time() - t0))
    dst = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else HERE / "results" / "headline.json"
    json.dump(out, open(dst, "w"), indent=1)      # --out PATH: check runs without touching results/headline.json
    print(json.dumps(out["city"], indent=1), json.dumps(out["revenue_max"], indent=1), flush=True)
    return out

# ---------------------------------------------------------------- A2: shared courier tours (d), 4.25 t e-van, sensitivity, checks
# python citymodel.py --a2  -> results/sensitivity.json, adds "road_d" and "van425" to results/headline.json
VAN425 = "e-van 4.25t"
VAN425_SPEC = dict(c_km=0.54, c_h=70.24, payload_t=1.35, floor_eup=8, heavy=False, diesel=False,
                   why="[OURS, FINDINGS W02] 4.25 t e-van, box body + tail lift: 8 floor positions, ~1.35 t payload "
                       "(6 EUP at 200 kg); rates built bottom-up and calibrated to the CST pack level; category B; "
                       "exempt from the 22-05 ban (VRV Art. 91a let. m)")
SHARED_D = ("nonfood", "post", "food_indep")   # one courier, same streets [OURS]
SHARED_WIN = (7.0, 10.0)                        # [OURS] common morning window of the shared courier wave


def add_van425():
    VEHICLES[VAN425] = dict(VEHICLES[VAN], **{k: v for k, v in VAN425_SPEC.items() if k != "why"})
    OPT_VEH.add(VAN425)
    L.SPEED[VAN425] = L.SPEED[VAN]
    for s_, cfg in SEG.items():
        if VAN in cfg["veh"] and VAN425 not in cfg["veh"]:
            cfg["veh"] = tuple(cfg["veh"]) + (VAN425,)


def apply_wage(delta):
    """Sensitivity: hourly wage +delta (share) for drivers, riders and hub staff on BOTH chains. Driver cost per hour
    proxied by the CST staff cost per hour [CST 8_Staff_Emissions via params STAFF_COST_H]; vehicle rates include the
    driver [CST 2_Vehicle_Costs], so delta x STAFF_COST_H is added to every vehicle hourly rate."""
    global STAFF_COST_H
    for v in VEHICLES:
        VEHICLES[v]["c_h"] = VEHICLES[v]["c_h"] + delta * STAFF_COST_H
    STAFF_COST_H = STAFF_COST_H * (1 + delta)


def road_shared(pts, origin=PLATFORM_KM):
    """Variant (d): one courier serves non-food, post (its morning wave) and independent grocery in the same streets
    from the platform; trunk + platform handling as in (c). Shared sector cost is allocated to segments by
    0.5 x stop share + 0.5 x EUP share (segloops rule). Returns per-segment road CHF/EUP and vehicles."""
    stops = []
    for q in pts:
        if q["seg"] in SHARED_D:
            f = freq(q["seg"], 2)
            stops.append(dict(q, w=q["eup"] / f))           # one wave's volume (post: morning wave)
    win = SHARED_WIN[1] - SHARED_WIN[0]
    svc_of = lambda q: (SEG[q["seg"]]["s_fix"] + SEG[q["seg"]]["s_eup"] * q["w"]
                        + L.PICK_MIN_PER_EUP * q["w"] * SEG[q["seg"]]["ret"]) / 60
    tot_e = sum(q["w"] for q in stops)
    k0 = max(1, math.ceil(tot_e / 15), math.ceil(sum(svc_of(q) for q in stops) / (win * 0.8)))
    best, k, after, n = None, k0, 0, len(stops)
    while k <= n and after < 8:
        alloc, veh, ok = Counter(), 0, True
        for sec in L.sweep(L.ENTRY, stops, k):
            if not sec:
                continue
            km_city, _ = L.tour(L.ENTRY, [dict(lat=q["lat"], lon=q["lon"]) for q in sec])
            e_w = sum(q["w"] for q in sec)
            kg_w = sum(q["w"] * SEG[q["seg"]]["kg"] for q in sec)
            ch = sum(q["w"] * SEG[q["seg"]]["chill"] for q in sec) / e_w >= 0.25
            r_w = sum(q["w"] * SEG[q["seg"]]["ret"] for q in sec)
            svc = sum(svc_of(q) for q in sec)
            choice = None
            for v in ROAD_VEH:
                if not L.cap_ok(v, max(e_w, r_w), kg_w):
                    continue
                city_h = km_city / L.SPEED[v] + svc
                if city_h > win:
                    continue
                route_h = 2 * origin / L.HW_KMH + city_h
                paid = max(L.MIN_PAID_H, route_h + L.PREP_H)
                V = VEHICLES[v]
                c = (V["c_km"] * (2 * origin + km_city) + V["c_h"] * paid) * (1 + S["chilled"] * ch) \
                    * (1 + S["congestion"] + S["fuel_diesel"])
                if choice is None or c < choice:
                    choice = c
            if choice is None:
                ok = False
                break
            ns, cnt = len(sec), Counter(q["seg"] for q in sec)
            ew = Counter()
            for q in sec:
                ew[q["seg"]] += q["w"]
            for s_ in cnt:
                alloc[s_] += choice * (0.5 * cnt[s_] / ns + 0.5 * ew[s_] / e_w)
            veh += 1
        if ok:
            c_tot = sum(alloc.values())
            if best is None or c_tot < best[0]:
                best = (c_tot, dict(alloc), veh)
            after += 1
        k += 1 if n < 200 else max(1, k // 25)
    # trunk shared by the three segments (one courier), platform handling per segment
    eday = Counter()
    for q in pts:
        if q["seg"] in SHARED_D:
            eday[q["seg"]] += q["eup"]
    out = {}
    for s_ in SHARED_D:
        f = freq(s_, 2)
        tr, _ = trunk_per_eup(s_, f, eday[s_])
        city_day = best[1].get(s_, 0.0)
        if f > 1:   # post: afternoon wave alone, from the platform
            sp = [q for q in pts if q["seg"] == s_]
            city_day += road_seg(sp, s_, f, origin=PLATFORM_KM)["road_day"] * (f - 1) / f
        hd = handling_per_moved_eup() * (1 + SEG[s_]["ret"])
        out[s_] = dict(road=round(tr + hd + city_day / eday[s_], 2), city_from_platform=round(city_day / eday[s_], 2),
                       trunk=round(tr, 2), platform_handling=round(hd, 2))
    out["shared_vehicles"] = best[2]
    return out


def case(knobs):
    """One sensitivity case in a fresh process: returns base-variant margins per segment (fp = 2)."""
    for k_ in MERGE:
        MERGE[k_] = bool(knobs.get("m_" + k_, False))
    if MERGE["newsegs"]:
        enable_newsegs()
    KNOB.update({k: knobs[k] for k in ("eup_per_stop", "volume") if k in knobs})
    if knobs.get("van425"):
        add_van425()
    if knobs.get("wage"):
        apply_wage(knobs["wage"])
    km = knobs.get("cons_km", 50.0)
    if km != 50.0:
        global PLATFORM_KM
        for s_, cfg in SEG.items():
            if cfg["road_km"] == 50:
                cfg["road_km"] = km
        # trunk length follows the consolidation hub distance
        globals()["_TRUNK_KM"] = km
    a3 = any(k in knobs for k in ("sites", "night", "plat_rent", "hub_rent_x", "a3", "merged"))
    if a3:
        NIGHT["report"] = True
        NIGHT["rate"] = knobs.get("night", 0.0)
    if MERGE["night"]:                       # modello1 night rule [params NIGHT_SUPPLEMENT_COST, DRIVER_SHARE_OF_HOURLY]
        NIGHT.update(rate=NIGHT_SUPPLEMENT_COST, mode="m1", band=M1_NIGHT_BAND)
    hubs = json.load(open(HERE / "results" / "city_hubs.json"))["3"]
    if "sites" in knobs:
        hubs = [dict(site_pool()[i]) for i in knobs["sites"]]
    if knobs.get("hub_rent_x"):
        hubs = [dict(h, rent_m2=h["rent_m2"] * knobs["hub_rent_x"]) for h in hubs]
    pts, _ = load_points()
    sy = system(pts, hubs, 2)
    segs = sorted(sy["seg"])
    res, night = {}, {}
    for s_ in segs:
        sp = [p_ for p_ in pts if p_["seg"] == s_]
        f = freq(s_, 2)
        eday = sum(q["eup"] for q in sp)
        ra = road_seg(sp, s_, f)
        a = ra["road"]
        nt = dict(road_driver=ra.get("night_h", 0.0), road_trunk=0.0, road_platform_staff=0.0)
        if s_ in PLATFORM_SEGS:
            tr, _ = trunk_per_eup(s_, f, eday)
            rc = road_seg(sp, s_, f, origin=PLATFORM_KM)
            road = tr + handling_per_moved_eup() * (1 + SEG[s_]["ret"]) + rc["road"]
            if a3:
                nt = dict(road_driver=rc["night_h"], **road_c_night(s_, f, eday, rc))
                chilled = SEG[s_]["gdp"] or SEG[s_]["chill"] >= 0.25
                road += (night_rate_h("diesel semi 40t") * nt["road_trunk"] * (1 + S["chilled"] * chilled)
                         * (1 + S["congestion"] + S["fuel_diesel"]) + night_rate_h() * nt["road_platform_staff"]) / eday
                if knobs.get("plat_rent"):   # platform goods area, same m2/EUP rule as the CST hubs
                    road += eday * P.m2_per_eup_day / max(1.0, f / 2) * knobs["plat_rent"] / 300 / eday
        else:
            road = a
        cst = sy["seg"][s_]["cst"]
        res[s_] = dict(eup_day=round(eday, 1), cst=cst, road=round(road, 2), margin=round(road - cst, 2),
                       margin_day=round((road - cst) * eday))
        if a3:
            night[s_] = dict(sy["night_h"][s_], **{k: round(v, 1) for k, v in nt.items()})
    tot_e = sum(x["eup_day"] for x in res.values())
    tot_m = sum(x["margin_day"] for x in res.values())
    out = dict(knobs=knobs, segments=res, city=dict(eup_day=round(tot_e, 1), margin_day=round(tot_m),
                                                    margin_per_eup=round(tot_m / tot_e, 2)),
               vehicles=sy["vehicles"], fleet={h["name"]: h["vehicles"] for h in sy["hubs"]},
               cst_day=sy["total_day"])
    if MERGE["newsegs"]:
        out["dedup"] = {k: dict(v, dropped=v["dropped"]) for k, v in DEDUP_LOG.items()}
    if a3:
        out.update(night_h=night, delivered_eup=sy["delivered_eup"], delivered_points=sy["delivered_points"],
                   points={s_: sy["seg"][s_]["points"] for s_ in segs},
                   hubs=[{k: h[k] for k in ("name", "id", "eup_day", "area_m2", "site_m2", "fits", "rent_m2", "staff_fte",
                                             "vehicles")} for h in sy["hubs"]])
    return out


def road_c_night(s_, f, eday, rc):
    """A3: night hours of road (c) beyond the city vehicles. Trunk (40 t, under the 22-05 ban): arrives (trailer dropped)
    PLAT_WIN_H before the first city vehicle leaves the platform, as late as possible; if that would need driving before
    05:00 it comes the evening before (no night hours) [OURS]. Platform staff: both moves of the first wave's goods in the
    PLAT_WIN_H before each city vehicle leaves (rc['plat_night_eup']); returns come back in daytime."""
    km1 = globals().get("_TRUNK_KM", 50.0) - PLATFORM_KM
    drive = rc["dep_first"] - PLAT_WIN_H - TRUNK_DOCK_H / 2 - km1 / L.HW_KMH
    trips1 = math.ceil(eday / f / TRUNK_EUP - 1e-9)
    nh = 0.0 if drive < BAN_END_H else night_h(drive - TRUNK_DOCK_H / 2, drive + 2 * km1 / L.HW_KMH + TRUNK_DOCK_H / 2)
    staff_min = P.unload_min_per_container + P.min_per_move
    return dict(road_trunk=trips1 * nh, road_platform_staff=rc["plat_night_eup"] * staff_min / 60 / STAFF_UTIL)


HUB_LABEL = {"way/28453108": "Binz/Giesshuebel", "way/14390488": "Schlachthofareal", "way/426426108": "Oerlikon",
             "way/1470191222": "Busgarage Hardau"}   # [OSM] sites in results/city_hubs.json


def site_pool():
    """Candidate hub sites by id: every site in results/city_hubs.json, then the engine's candidates() [OSM]."""
    pool = {}
    for lst in json.load(open(HERE / "results" / "city_hubs.json")).values():
        for h in lst:
            pool.setdefault(h["id"], h)
    for c in candidates():
        pool.setdefault(c["id"], c)
    return pool


def _sys_sites(ids):
    try:
        pts, _ = load_points()
        sy = system(pts, [site_pool()[i] for i in ids], 2)
        return tuple(ids), sy["total_day"], all(h["fits"] for h in sy["hubs"])
    except RuntimeError:
        return tuple(ids), None, False


PLAT_ZONE = P.zone(PLATFORM_KM)     # 12 km from HB -> "periphery" [params rent_zones_km]
PLAT_RENT = {"low": 0.5 * P.rent(PLAT_ZONE), "mid": P.rent(PLAT_ZONE), "high": 1.5 * P.rent(PLAT_ZONE)}
#   [OURS] CST 3_Hub_Space rent for the platform's zone (periphery 70-110 at rent_level 0.5 = 90 CHF/m2/yr) +-50 %;
#   no Zurich-specific public figure found (JLL 2026: Swiss median 110 CHF/m2/yr in 2025, national) -> cross-check only.


def a3():
    import itertools
    import multiprocessing as mp
    t0 = time.time()
    base3 = [h["id"] for h in json.load(open(HERE / "results" / "city_hubs.json"))["3"]]
    named = list(dict.fromkeys(h["id"] for lst in json.load(open(HERE / "results" / "city_hubs.json")).values() for h in lst))
    pool_ids = list(site_pool())
    with mp.get_context("fork").Pool(2) as pool:
        pairs = pool.map(_sys_sites, [list(p) for p in itertools.combinations(named, 2)])
        fours = pool.map(_sys_sites, [base3 + [c] for c in pool_ids if c not in base3], chunksize=4)
    pick = lambda rs: min((r for r in rs if r[1] is not None and r[2]), key=lambda r: r[1])
    best2, best4 = pick(pairs), pick(fours)
    lab = lambda i: HUB_LABEL.get(i) or site_pool()[i].get("name") or f"{i} ({site_pool()[i]['d_hb_km']} km from HB)"
    hub_k = lambda name, ids, **kw: dict(name=name, sites=list(ids), site_labels=[lab(i) for i in ids], **kw)
    W = "way/28453108"; SH = "way/14390488"; OE = "way/426426108"
    cases = [hub_k("hubs: 1 Binz", [W]), hub_k("hubs: 1 Schlachthof", [SH]), hub_k("hubs: 1 Oerlikon", [OE]),
             hub_k("hubs: 2 best pair", best2[0], chosen_by=f"min CST cost/day over the {len(pairs)} pairs of the "
                   "city_hubs.json sites (road unchanged), site area must fit"),
             hub_k("hubs: 4 best set", best4[0], chosen_by=f"base 3 + best 4th of {len(fours)} candidates() sites by "
                   "CST cost/day, site area must fit")] \
        + [dict(name=f"night surcharge +{int(x * 100)}%", night=x) for x in (0.10, 0.25, 0.50)] \
        + [dict(name=f"platform rent {k}", plat_rent=PLAT_RENT[k]) for k in ("low", "mid", "high")] \
        + [dict(name=f"city hub rent x{x}", hub_rent_x=x) for x in (1.5, 2)] \
        + [dict(name="combo: wage +20% & pallets per stop x0.5", wage=0.2, eup_per_stop=0.5, a3=True),
           dict(name="combo: night surcharge +25% & platform rent mid", night=0.25, plat_rent=PLAT_RENT["mid"])]
    chk_cases = [dict(name="base"), dict(name="check: night surcharge +0%", night=0.0),
                 dict(name="check: base with A3 reporting", a3=True)]
    with mp.get_context("fork").Pool(2, maxtasksperchild=1) as pool:
        res = pool.map(_case_task, cases + chk_cases, chunksize=1)
    res, chk = res[:len(cases)], res[len(cases):]
    print("cases done", round(time.time() - t0), flush=True)
    sens = json.load(open(HERE / "results" / "sensitivity.json"))
    names = {c["name"] for c in cases}
    keep = [i for i, c in enumerate(sens["cases"]) if c["knobs"]["name"] not in names]
    sens["cases"] = [sens["cases"][i] for i in keep]
    sens["table"] = [sens["table"][i] for i in keep]
    b0 = sens["cases"][0]
    top3 = sens["top3_segments"]
    for r in res:
        row = dict(case=r["knobs"]["name"], city_margin_per_eup=r["city"]["margin_per_eup"],
                   city_margin_day=r["city"]["margin_day"], eup_day=r["city"]["eup_day"], cst_vehicles=r["vehicles"])
        for s_ in top3:
            row[f"{s_}_margin"] = r["segments"][s_]["margin"]
        sens["table"].append(row)
        sens["cases"].append(r)
    same = lambda a, b: all(a["segments"][s]["margin"] == b["segments"][s]["margin"]
                            and a["segments"][s]["cst"] == b["segments"][s]["cst"] for s in a["segments"])
    hub1 = [r for r in res if r["knobs"]["name"].startswith("hubs: 1")]
    pts_e = {s_: round(sum(p_["eup"] for p_ in load_points()[0] if p_["seg"] == s_), 1) for s_ in SEG}
    sens["checks"]["a3"] = dict(
        base_identical=same(chk[0], b0) and chk[0]["city"] == b0["city"],
        base_with_reporting_identical=same(chk[2], b0),
        night_0_reproduces_base=same(chk[1], b0) and chk[1]["city"] == b0["city"],
        one_hub_delivered_eup={r["knobs"]["name"]: dict(delivered=round(sum(r["delivered_eup"].values()), 1),
                                                        points=round(sum(pts_e[s] for s in r["delivered_eup"]), 1))
                               for r in hub1},
        base_night_hours=chk[2]["night_h"], base_hub_area=chk[2]["hubs"],
        pair_screen=[dict(sites=[lab(i) for i in ids], cst_day=c, fits=ok) for ids, c, ok in pairs],
        fourth_site_top5=[dict(site=lab(ids[-1]), cst_day=c, fits=ok)
                          for ids, c, ok in sorted((r for r in fours if r[1]), key=lambda r: r[1])[:5]])
    sens["tags"].update(
        hubs="[OSM sites, engine fixed hub costs: dispatcher 8 h + minimum presence 16 h per hub; no fixed site, "
             "funicular station or IT cost per hub -> more hubs are not penalised beyond staff]",
        night="[ArG art. 17b 25 % temporary night work; levels OURS] on driver hours (STAFF_COST_H [CST 8] proxy, as "
              "apply_wage) and hub/platform staff, band 23-06, from run/wave clock times",
        platform_rent=f"[OURS] CST 3_Hub_Space {PLAT_ZONE} rent {P.rent(PLAT_ZONE):.0f} CHF/m2/yr +-50 %, "
                      f"m2 = EUP/day x {P.m2_per_eup_day} (params m2_per_eup_day)",
        hub_rent="[CST 3_Hub_Space via params RENT, rent_level] x1.5 / x2")
    json.dump(sens, open(HERE / "results" / "sensitivity.json", "w"), indent=1)
    for row in sens["table"]:
        print(row)
    print(json.dumps(sens["checks"]["a3"], indent=0)[:4000])
    for r in res:
        if "night" in r["knobs"] and r["knobs"]["night"] == 0.25:
            print(r["knobs"]["name"], json.dumps(r["night_h"]))
    for r in res:
        print(r["knobs"]["name"], json.dumps(r["hubs"])[:600])
    print("runtime", round(time.time() - t0))


def checks():
    """(1) a bigger road vehicle or a wider window never makes road dearer; (2) a half-empty run is not charged as
    full (costs come from the real stops of each sector/run, never from capacity)."""
    hubs = json.load(open(HERE / "results" / "city_hubs.json"))["3"]
    pts, _ = load_points()
    out = dict(bigger_vehicle=[], wider_window=[], half_empty=[])
    global ROAD_VEH
    for s_ in sorted(SEG):
        sp = [p_ for p_ in pts if p_["seg"] == s_]
        f = freq(s_, 2)
        base = road_seg(sp, s_, f)["road"]
        _RT.clear(); old = ROAD_VEH
        ROAD_VEH = old + ("e-van 4.25t",) if VAN425 in VEHICLES else old
        cap_t = VEHICLES["diesel truck 18t"]["floor_eup"]
        VEHICLES["diesel truck 18t"]["floor_eup"] = cap_t + 3          # bigger truck body (18 positions)
        big = road_seg(sp, s_, f)["road"]
        VEHICLES["diesel truck 18t"]["floor_eup"] = cap_t; ROAD_VEH = old; _RT.clear()
        a0, b0 = ROAD_WIN[s_]
        ROAD_WIN[s_] = (a0, b0 + 1.0)
        wide = road_seg(sp, s_, f)["road"]
        ROAD_WIN[s_] = (a0, b0); _RT.clear()
        out["bigger_vehicle"].append(dict(seg=s_, base=base, bigger=big, ok=big <= base + 0.01))
        out["wider_window"].append(dict(seg=s_, base=base, wider=wide, ok=wide <= base + 0.01))
    # half-empty: recompute one run per segment by hand from its real stops and compare
    hub = hubs[0]; hubxy = (hub["lat"], hub["lon"])
    for s_ in sorted(SEG):
        sp = [p_ for p_ in pts if p_["seg"] == s_][:6]
        if not sp:
            continue
        waves, share = sched(s_, 2)[0]
        r_full = runs_of_sector(sp, hubxy, waves[0], share, s_)
        r_half = runs_of_sector(sp[:3], hubxy, waves[0], share, s_)
        km, _ = L.tour(hubxy, [dict(lat=q["lat"], lon=q["lon"]) for q in sp])
        cfg = SEG[s_]
        svc = sum(cfg["s_fix"] + cfg["s_eup"] * q["eup"] * share + L.PICK_MIN_PER_EUP * q["eup"] * share * cfg["ret"]
                  for q in sp) / 60
        dur_hand = km / L.SPEED[r_full["veh"]] + 0.1 + svc if r_full else None
        out["half_empty"].append(dict(seg=s_, fill_full=round(r_full["fill_out"], 2) if r_full else None,
                                      fill_half=round(r_half["fill_out"], 2) if r_half else None,
                                      cost_full=round(r_full["var"], 1) if r_full else None,
                                      cost_half=round(r_half["var"], 1) if r_half else None,
                                      dur_model=round(r_full["dur"], 3) if r_full else None,
                                      dur_by_hand=round(dur_hand, 3) if dur_hand else None,
                                      ok=bool(r_full and r_half and r_half["var"] < r_full["var"]
                                              and abs(r_full["dur"] - dur_hand) < 1e-6)))
    # road side: sector costs come from real stops; total EUP over sectors equals the segment EUP
    sy = system(pts, hubs, 2)
    out["eup_conservation"] = {s_: dict(points_eup=round(sum(p_["eup"] for p_ in pts if p_["seg"] == s_), 1),
                                         seg_eup=sy["seg"][s_]["eup_day"]) for s_ in sy["seg"]}
    return out


def _case_task(k):
    return case(k)


def a2():
    import multiprocessing as mp
    t0 = time.time()
    cases = [dict(name="base")] \
        + [dict(name=f"pallets per stop x{x}", eup_per_stop=x) for x in (0.5, 0.75, 1.5, 2.0)] \
        + [dict(name=f"wage {int(x * 100):+d}%", wage=x) for x in (-0.2, -0.1, 0.1, 0.2, 0.3)] \
        + [dict(name=f"daily volume x{x}", volume=x) for x in (0.5, 0.75, 1.5, 2.0)] \
        + [dict(name=f"consolidation hub {x} km", cons_km=x) for x in (30.0, 70.0)] \
        + [dict(name="4.25 t e-van added", van425=True)]
    with mp.get_context("fork").Pool(2, maxtasksperchild=1) as pool:
        res = pool.map(_case_task, cases, chunksize=1)
        chk = pool.apply(checks)
        pts, _ = load_points()
        dshare = pool.apply(road_shared, (pts,))
    print("cases done", round(time.time() - t0), flush=True)
    base = res[0]
    top3 = sorted(base["segments"], key=lambda s_: -base["segments"][s_]["margin_day"])[:3]
    table = []
    for r in res:
        row = dict(case=r["knobs"]["name"], city_margin_per_eup=r["city"]["margin_per_eup"],
                   city_margin_day=r["city"]["margin_day"], eup_day=r["city"]["eup_day"], cst_vehicles=r["vehicles"])
        for s_ in top3:
            row[f"{s_}_margin"] = r["segments"][s_]["margin"]
        table.append(row)
    van = res[-1]
    sens = dict(about="A2 sensitivity, K = 3 hubs, pharmacy 2 passes, base road variant (c where a platform exists, "
                      "else a), CHF per EUP excl. VAT, cost basis, main haul excluded",
                top3_segments=top3, table=table, cases=res, checks=chk,
                tags=dict(wage="[CST 8 staff cost/h as driver-cost proxy, OURS]", volume="[OURS] clones 0-300 m away",
                          distance="[OURS] road origin and trunk follow the consolidation hub distance; chains keep "
                                   "their own DC at 30 km"),
                runtime_s=round(time.time() - t0))
    json.dump(sens, open(HERE / "results" / "sensitivity.json", "w"), indent=1)
    h = json.load(open(HERE / "results" / "headline.json"))
    nf = h["segments"]["nonfood"]
    h["road_d"] = dict(what="shared courier tours from the ~12 km platform: non-food + post (morning wave) + "
                            "independent grocery in the same streets, window 07-10 [OURS]; trunk + 2 handling moves as (c); "
                            "shared sector cost split 0.5 stops / 0.5 EUP",
                       per_segment={s_: dict(dshare[s_], cst=h["segments"][s_]["cst"],
                                             margin=round(dshare[s_]["road"] - h["segments"][s_]["cst"], 2))
                                    for s_ in SHARED_D},
                       shared_vehicles=dshare["shared_vehicles"],
                       nonfood_margin_day=round((dshare["nonfood"]["road"] - nf["cst"]) * nf["eup_day"]))
    h["van425"] = dict(spec=VAN425_SPEC,
                       before=dict(cst_vehicles=base["vehicles"], fleet=base["fleet"], cst_day=base["cst_day"],
                                   city_margin_day=base["city"]["margin_day"],
                                   cst_by_segment={s_: x["cst"] for s_, x in base["segments"].items()}),
                       after=dict(cst_vehicles=van["vehicles"], fleet=van["fleet"], cst_day=van["cst_day"],
                                  city_margin_day=van["city"]["margin_day"],
                                  cst_by_segment={s_: x["cst"] for s_, x in van["segments"].items()}),
                       note="CST chain only; road keeps the CST-pack vehicles (diesel van 3.5 t, 18 t)")
    json.dump(h, open(HERE / "results" / "headline.json", "w"), indent=1)
    print(json.dumps(table, indent=0)[:3000])
    print(json.dumps(h["road_d"], indent=1))
    print(json.dumps({k: h["van425"][k] for k in ("before", "after")}, indent=1)[:2500])
    print(json.dumps(chk, indent=0)[:3000])



# ---------------------------------------------------------------- MERGE: python citymodel.py --merged -> results/merged.json
def vrptw_check(seg, seconds=45):
    """Route-quality cross-check: modello1's OR-Tools VRPTW (model/vrp.py) on the SAME points, hub, wave, vehicles,
    distances (air x circuity), speeds, stop times, 2 h run limit and cost rates as our sweep + NN + 2-opt heuristic.
    One wave (the first pattern at fp = 2), the hub that serves most points of the segment. Cost = vehicle variable
    cost of the runs (km + hours incl. the 0.1 h fixed per run, chilled and congestion as runs_of_sector); no idle/pool."""
    import vrp as V1                                     # modello1 engine, read-only
    hubs = json.load(open(HERE / "results" / "city_hubs.json"))["3"]
    pts, _ = load_points()
    sp_all = [p_ for p_ in pts if p_["seg"] == seg]
    near = lambda p_: min(range(len(hubs)), key=lambda i: L.hav((hubs[i]["lat"], hubs[i]["lon"]), (p_["lat"], p_["lon"])))
    cnt = Counter(near(p_) for p_ in sp_all)
    h = cnt.most_common(1)[0][0]
    hub = hubs[h]; hubxy = (hub["lat"], hub["lon"])
    sp = [p_ for p_ in sp_all if near(p_) == h]
    waves, share = sched(seg, 2)[0]
    t0 = waves[0]
    cfg = SEG[seg]
    chilled = cfg["gdp"] or cfg["chill"] >= 0.25
    mult = (1 + S["chilled"] * chilled) * (1 + S["congestion"])
    rr = pattern_runs(sp, hubxy, seg, [t0], share, base_vehs(seg))
    eup = sum(r["eup"] for r in rr)
    heur = dict(cost_day=round(sum(r["var"] for r in rr), 1), vehicles=len(rr),
                fleet=dict(Counter(r["veh"] for r in rr)), km=round(sum(r["km"] for r in rr), 1))
    # VRPTW instance
    xy = [hubxy] + [(q["lat"], q["lon"]) for q in sp]
    n = len(xy)
    dist = [[L.hav(xy[i], xy[j]) for j in range(n)] for i in range(n)]
    vehs = base_vehs(seg)
    speeds = {L.SPEED[v] for v in vehs}
    spd = min(speeds)                                    # one time matrix in vrp.solve: slowest allowed speed
    time_s = [[round(d / spd * 3600) for d in row] for row in dist]
    SC = 100
    demand = [0] + [round(q["eup"] * share * SC) for q in sp]
    service = [0] + [round((cfg["s_fix"] + cfg["s_eup"] * q["eup"] * share + L.PICK_MIN_PER_EUP * q["eup"] * share
                            * cfg["ret"]) * 60) for q in sp]
    span = L.MAX_RUN_H - 0.1
    windows = [(0, 24 * 3600)] + [(round(t0 * 3600), round((t0 + span) * 3600))] * (n - 1)
    fleet = []
    for v in vehs:
        Vv = VEHICLES[v]
        cap = min(Vv["floor_eup"], Vv["payload_t"] * 1000 / cfg["kg"])      # as loops.cap_ok (floor and kg)
        fleet += [dict(name=v, cap=int(cap * SC + 1e-6), fixed_cost=Vv["c_h"] * 0.1, earliest_s=round(t0 * 3600))
                  for _ in range(n - 1)]
    routes, unserved = V1.solve(dist, time_s, demand, windows, service, fleet, round(span * 3600), seconds)
    vcost = sum((VEHICLES[r["vehicle"]]["c_km"] * r["km"] + VEHICLES[r["vehicle"]]["c_h"] * (r["span_h"] + 0.1)) * mult
                for r in routes)
    opt = dict(cost_day=round(vcost, 1), vehicles=len(routes), fleet=dict(Counter(r["vehicle"] for r in routes)),
               km=round(sum(r["km"] for r in routes), 1), unserved=len(unserved), solver_s=seconds,
               time_matrix_kmh=spd)
    heur["cost_per_eup"] = round(heur["cost_day"] / eup, 2)
    opt["cost_per_eup"] = round(opt["cost_day"] / eup, 2)
    return dict(seg=seg, hub=HUB_LABEL.get(hub["id"], hub["id"]), points=len(sp), points_segment=len(sp_all),
                wave=t0, share=share, eup_wave=round(eup, 2), heuristic=heur, vrptw=opt,
                gap_pct=round((heur["cost_day"] - opt["cost_day"]) / opt["cost_day"] * 100, 1),
                note="gap = (heuristic - VRPTW) / VRPTW; routing cost only (no pooled idle, hub, handling)")


def _vrptw_task(seg):
    return vrptw_check(seg)


def _summary(r):
    return dict(city_margin_per_eup=r["city"]["margin_per_eup"], city_margin_day=r["city"]["margin_day"],
                eup_day=r["city"]["eup_day"], cst_vehicles=r["vehicles"], cst_day=r["cst_day"],
                segments={s_: {k: x[k] for k in ("eup_day", "cst", "road", "margin", "margin_day")}
                          for s_, x in r["segments"].items()})


def hub_fit(r):
    """modello1 hub.py rule: area = EUP/day x m2_per_eup_day + vehicles x m2_per_vehicle [params] vs OSM lot area."""
    out = []
    for h in r["hubs"]:
        nveh = sum(h["vehicles"].values())
        need = h["eup_day"] * P.m2_per_eup_day + nveh * P.m2_per_vehicle
        row = dict(hub=HUB_LABEL.get(h["id"], h["name"]), id=h["id"], eup_day=h["eup_day"], vehicles=nveh,
                   area_m1_m2=round(need), area_engine_m2=h["area_m2"], site_m2=h["site_m2"],
                   fits=need <= h["site_m2"], use_pct=round(need / h["site_m2"] * 100))
        if not row["fits"]:
            row["needs"] = dict(extra_m2=round(need - h["site_m2"]),
                                max_eup_day_same_fleet=round((h["site_m2"] - nveh * P.m2_per_vehicle) / P.m2_per_eup_day))
        out.append(row)
    return out


def merged():
    import multiprocessing as mp
    t0 = time.time()
    on = dict(m_night=True, m_cool=True, m_newsegs=True)
    cases = [dict(name="base network (all merge switches off)", merged=True),
             dict(name="step 1: + night supplement modello1 rule", merged=True, m_night=True),
             dict(name="step 2: + cool boxes per product", merged=True, m_night=True, m_cool=True),
             dict(name="step 3: + auto_parts, institutions = merged base", merged=True, **on),
             dict(name="merged base, consolidation hub 30 km", merged=True, cons_km=30.0, **on),
             dict(name="sensitivity: fleet one tour per vehicle (merged base)", merged=True, m_one_tour=True, **on)]
    with mp.get_context("fork").Pool(2, maxtasksperchild=1) as pool:
        vr = pool.map_async(_vrptw_task, ["pharmacy", "post"], chunksize=1)
        res = pool.map(_case_task, cases, chunksize=1)
        vr = vr.get()
    print("cases done", round(time.time() - t0), flush=True)
    enable_newsegs()                     # parent process: SEG entries of the new segments for the report
    base, s1, s2, mb, m30, one = res
    old = json.load(open(HERE / "results" / "sensitivity.json"))["table"][0]
    steps, prev = [], base
    for r in (s1, s2, mb):
        steps.append(dict(step=r["knobs"]["name"], city_margin_per_eup=r["city"]["margin_per_eup"],
                          city_margin_day=r["city"]["margin_day"], eup_day=r["city"]["eup_day"],
                          cst_vehicles=r["vehicles"],
                          delta_per_eup=round(r["city"]["margin_per_eup"] - prev["city"]["margin_per_eup"], 2),
                          delta_day=r["city"]["margin_day"] - prev["city"]["margin_day"]))
        prev = r
    # checks
    cool_rows = {}
    for s_ in s1["segments"]:
        d = round(s2["segments"][s_]["cst"] - s1["segments"][s_]["cst"], 2)
        m = COOL_MAP.get(s_)
        exp = SEG[s_]["chill"] * ((P.products[m]["cool_box_chf_eup"] if m else 0.0) - COOL_CHF)
        cool_rows[s_] = dict(chill=SEG[s_]["chill"], delta_cst=d, expected=round(exp, 2), ok=abs(d - exp) < 0.011)
    new = [s_ for s_ in NEW_SEGS]
    chk = dict(
        base_equals_old_base=dict(old=dict(per_eup=old["city_margin_per_eup"], day=old["city_margin_day"]),
                                  merged_code_switches_off=dict(per_eup=base["city"]["margin_per_eup"],
                                                                day=base["city"]["margin_day"]),
                                  ok=(old["city_margin_per_eup"], old["city_margin_day"])
                                  == (base["city"]["margin_per_eup"], base["city"]["margin_day"])),
        new_segments_deliver_all_points={s_: dict(points=mb["points"][s_], on_runs=mb["delivered_points"][s_],
                                                  eup_day=mb["segments"][s_]["eup_day"],
                                                  delivered_eup=mb["delivered_eup"][s_],
                                                  ok=mb["points"][s_] == mb["delivered_points"][s_]
                                                  and abs(mb["segments"][s_]["eup_day"] - mb["delivered_eup"][s_]) < 0.2)
                                         for s_ in new},
        cool_only_chilled=dict(rows=cool_rows, ok=all(x["ok"] for x in cool_rows.values())
                               and all(x["delta_cst"] == 0 for x in cool_rows.values() if x["chill"] == 0)))
    out = dict(
        about="Merged model: our whole-city network (work/06_network) + modello1 rules (model/). K = 3 hubs, pharmacy "
              "2 passes, base road variant (c where a platform exists, else a). CHF per EUP excl. VAT, COST basis, "
              "main haul excluded. Margin = road - CST chain excl. funicular = max main haul.",
        tags=dict(night="[modello1 ASS + LL art. 17b] params NIGHT_SUPPLEMENT_COST 25 % x DRIVER_SHARE_OF_HOURLY 60 % "
                        "x vehicle c_h [CST 2] on driver hours before NIGHT_END_H 06:00 (band 00-06 as chain.vehicle_cost), "
                        "STAFF_COST_H [CST 8] x 25 % on hub and platform staff; both chains",
                  cool="[modello1 ASS] params PRODUCTS cool_box_chf_eup via COOL_MAP [OURS]: " + json.dumps(COOL_MAP),
                  new_segments="[modello1 ASS] params PRODUCTS auto_parts/institutions; [OSM] osm_garages.json, "
                               "osm_institutions.json; [OURS] returns 0.3, wave times, dedupe rule",
                  hub_fit="[modello1 hub.py rule, params m2_per_eup_day, m2_per_vehicle] vs [OSM] lot area"),
        base_network=_summary(base), merged_base=_summary(mb), merged_30km=_summary(m30),
        steps=steps, sensitivity_one_tour=_summary(one),
        hub_fit=dict(base_network=hub_fit(base), merged_base=hub_fit(mb)),
        vrptw_check=vr, dedup=mb.get("dedup"),
        new_segment_params={s_: {k: v for k, v in SEG[s_].items()} | dict(sched=NEW_SEGS[s_]["sched"],
                                                                          window=ROAD_WIN[s_]) for s_ in new},
        night_hours_merged_base=mb["night_h"],
        not_merged=[
            "modello1 one tour per vehicle per wave: we pool runs per hub and vehicle type (several runs per vehicle, "
            "4 h minimum shift); shown only as sensitivity_one_tour",
            "modello1 restock revenue (50/60 CHF per extra delivery, a market PRICE): overlaps with our freqmarkets "
            "frequency model (double counting) and mixes PRICE into the COST margin",
            "modello1 single hub chosen by hub.py: we keep our 3 p-median hubs; hub.py is used only for the area check",
            "modello1 random active share per day: we use the expected volume on every point"],
        checks=chk, runtime_s=round(time.time() - t0))
    json.dump(out, open(HERE / "results" / "merged.json", "w"), indent=1)
    for r in res:
        print(r["knobs"]["name"], r["city"], r["vehicles"])
    print(json.dumps(steps, indent=0))
    print(json.dumps(out["hub_fit"], indent=0))
    print(json.dumps(vr, indent=0))
    print(json.dumps(chk, indent=0)[:3000])
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "dropped"} for k, v in (mb.get("dedup") or {}).items()}))
    print("runtime", round(time.time() - t0))


HUBS = {}

if __name__ == "__main__":
    if "--headline" in sys.argv:
        headline()
        sys.exit(0)
    if "--a2" in sys.argv:
        a2()
        sys.exit(0)
    if "--merged" in sys.argv:
        merged()
        sys.exit(0)
    if "--a3" in sys.argv:
        a3()
        sys.exit(0)
    t0 = time.time()
    pts, meta = load_points()
    print(json.dumps(meta), flush=True)
    cands = candidates()
    for k in (1, 2, 3):
        HUBS[k] = pmedian(pts, cands, k)
        print("hubs", k, [(h.get("name") or h["id"], h["zone"], h["site_m2"]) for h in HUBS[k]], round(time.time() - t0), flush=True)
    json.dump({k: v for k, v in HUBS.items()}, open(HERE / "results" / "city_hubs.json", "w"), indent=1)
    tasks = [(k, 4) for k in (1, 2, 3)] + [(kb, fp) for kb in (0,) for fp in ()]
    with ProcessPoolExecutor(2) as ex:
        sysres = list(ex.map(sys_task, tasks))
    bestk = min(sysres, key=lambda x: x[2]["total_day"])[0]
    print("best K", bestk, [(k, r["total_day"]) for k, _, r in sysres], round(time.time() - t0), flush=True)
    with ProcessPoolExecutor(2) as ex:
        extra = list(ex.map(sys_task, [(bestk, fp) for fp in (2, 6)]))
    segs = sorted({p_["seg"] for p_ in pts})
    rtasks = [(s, freq(s, 4)) for s in segs] + [("pharmacy", 2), ("pharmacy", 6)]
    with ProcessPoolExecutor(2) as ex:
        roads = list(ex.map(road_task, rtasks))
    print("roads done", round(time.time() - t0), flush=True)
    out = dict(meta=meta, segs={s: {k: v for k, v in SEG[s].items() if k not in ("veh",)} for s in SEG},
               systems=[dict(r, k=k) for k, fp, r in sysres + extra], best_k=bestk,
               roads=[dict(seg=s, f=f, **r) for s, f, r in roads],
               points=[[p_["seg"], round(p_["lat"], 5), round(p_["lon"], 5), round(p_["eup"], 3)] for p_ in pts])
    json.dump(out, open(HERE / "results" / "city.json", "w"))
    print("done", round(time.time() - t0), "s")
