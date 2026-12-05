"""
Continuous flow ("freight loop" / milk run) vs road at the same delivery frequency.

The city is cut into K fixed loops (sweep sectors around the CST city hub, Schlachthofareal). Each loop is a fixed
round trip (nearest neighbour + 2-opt) driven every T minutes between 07:00 and 19:00 by an e-cargo bike or an e-van,
dropping AND collecting (totes, returns, empties) at every stop, like a bus line. Frequency f = deliveries per stop
per day = 720 / T. For each f we pick the K with the lowest cost that respects capacity (floor and kg) and a 2 h
maximum run (a stop never waits more than 2 h for goods dispatched with a run).

Road at the same frequency: each shipper (pharma wholesaler, Post, restaurant supplier) sends its own vehicles from the
consolidation hub 50 km out for EVERY wave (diesel van or 18 t, cheapest feasible), each wave served within 2 h.

Engine parameters are modello1's (COST basis): vehicle rates incl. driver [CST 2], congestion 7.28 % and diesel 8 %
[CST 1], +20 % temperature-controlled vehicle on any vehicle carrying pharma (GDP) [CST 1], handling section A
non-personnel + staff 36.52 CHF/h [CST 4/8], rent [CST 3], cool boxes 8 CHF/chilled EUP [ASS], circuity 1.3 [ASS].
Analytic parts (labelled [ASS]/[CALC]): routing is sweep + 2-opt, not OR-Tools VRPTW; speeds 20 km/h van,
15 km/h bike; vehicles paid for busy hours + 0.75 h prep, at least 4 h a day (idle time between sparse runs is
assumed usable elsewhere: split shifts or the meal triangle).

python loops.py -> results/loops.json
"""
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]                                     # repo root (merge-modelli layout)
M1_MODEL = REPO / "model"                                  # modello1 engine (params, vrp, chain)
M1_DATA = REPO / "data"                                    # OSM caches of modello1 + zh_pois.json
sys.path.insert(0, str(M1_MODEL))
import osm                                     # noqa: E402
from params import HANDLING_A, STAFF_COST_H, SURCHARGES as S, VEHICLES, Params   # noqa: E402

P = Params()
HUB = json.load(open(HERE / "results" / "hub.json"))
HUBXY = (HUB["lat"], HUB["lon"])
ENTRY = P.city_entry
CIRC = P.circuity
SPAN_H = 12.0                 # [ASS] loop service 07:00-19:00
MAX_RUN_H = 2.0               # [ASS] a run (or a road wave) is completed within 2 h
MIN_PAID_H, PREP_H = 4.0, P.vehicle_prep_h
SPEED = {"e-cargo bike": 15.0, "e-van 3.5t": 20.0, "e-truck 18t": 20.0, "diesel van 3.5t": 20.0, "diesel truck 18t": 20.0}
HW_KMH = P.v_highway_kmh
FREQS = [1, 2, 4, 6, 8, 12, 24]          # deliveries per stop per day  (T = 720 / f minutes)
UPLIFTS = [0.0, 0.25, 0.5, 1.0]          # extra volume that joins when service is continuous [ASS]
# products: daily EUP per stop, kg per EUP, return share, chilled share, GDP vehicle, stop minutes per visit
PROD = {
    "pharmacy": dict(eup=0.5, kg=300, ret=0.8, chill=0.10, gdp=True, s_fix=4.0, s_eup=4.0),
    "post": dict(eup=4.0, kg=400, ret=0.3, chill=0.0, gdp=False, s_fix=4.0, s_eup=3.0),
    "restaurant": dict(eup=1.0, kg=400, ret=0.3, chill=0.0, gdp=False, s_fix=4.0, s_eup=4.0),
}
PICK_MIN_PER_EUP = 2.0        # [ASS] collecting returns: minutes per EUP picked up
SETS = {"P": ["pharmacy"], "P+Post": ["pharmacy", "post"], "P+Post+Rest": ["pharmacy", "post", "restaurant"]}


def hav(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h)) * CIRC


def stops_for(prods):
    out = []
    if "pharmacy" in prods:
        out += [dict(p="pharmacy", lat=x["lat"], lon=x["lon"]) for x in osm.load("pharmacies")]
    if "post" in prods:
        out += [dict(p="post", lat=x["lat"], lon=x["lon"]) for x in osm.load("post_offices")]
    if "restaurant" in prods:
        cs = json.load(open(REPO / "work/02_scenarios/S0/customers_base.json"))["customers"]
        seen = set()
        for c in cs:
            if c["shipper"] == "C_gastro_supplies" and (round(c["lat"], 4), round(c["lon"], 4)) not in seen:
                seen.add((round(c["lat"], 4), round(c["lon"], 4)))
                out.append(dict(p="restaurant", lat=c["lat"], lon=c["lon"]))
    return out


_TC = {}


def tour(start, pts):
    key = (start, tuple((q["lat"], q["lon"]) for q in pts))
    if key not in _TC:
        _TC[key] = _tour(start, pts)
    return _TC[key]


def _tour(start, pts):
    """Closed tour start -> pts -> start: nearest neighbour + 2-opt. Returns (km, order)."""
    if not pts:
        return 0.0, []
    xy = [start] + [(q["lat"], q["lon"]) for q in pts]
    n = len(xy)
    D = [[hav(xy[i], xy[j]) for j in range(n)] for i in range(n)]
    order, left = [0], set(range(1, n))
    while left:
        j = min(left, key=lambda k: D[order[-1]][k]); order.append(j); left.remove(j)
    order.append(0)
    improved = True
    while improved:
        improved = False
        for i in range(1, len(order) - 2):
            for j in range(i + 1, len(order) - 1):
                a, b, c, d = order[i - 1], order[i], order[j], order[j + 1]
                if D[a][c] + D[b][d] < D[a][b] + D[c][d] - 1e-9:
                    order[i:j + 1] = reversed(order[i:j + 1]); improved = True
    return sum(D[order[i]][order[i + 1]] for i in range(len(order) - 1)), order


def sweep(center, pts, k):
    """Split pts into k angular sectors around center with balanced counts."""
    ang = sorted(pts, key=lambda q: math.atan2(q["lat"] - center[0], (q["lon"] - center[1]) * 0.676))
    n = len(ang)
    return [ang[round(i * n / k):round((i + 1) * n / k)] for i in range(k)]


def cap_ok(v, eup, kg):
    V = VEHICLES[v]
    return eup <= V["floor_eup"] + 1e-9 and kg <= V["payload_t"] * 1000 + 1e-9


def run_cost(v, hours, km, gdp, diesel):
    V = VEHICLES[v]
    pct = S["congestion"] + (S["fuel_diesel"] if diesel else 0.0)
    return (V["c_km"] * km + V["c_h"] * hours) * (1 + S["chilled"] * (1 if gdp else 0)) * (1 + pct)


def handling_per_eup():
    """Two moves (unload CST container, load vehicle), daytime, COST basis: non-personnel section A + staff minutes."""
    other = sum(lo + P.handling_level * (hi - lo) for k, (lo, hi) in HANDLING_A.items() if k not in ("personnel", "building"))
    staff_min = P.unload_min_per_container + P.min_per_move
    return 2 * other, staff_min


def cst(prods, f, uplift):
    """CST loops at frequency f. Returns cost/EUP and operating figures."""
    pts = stops_for(prods)
    T_h = SPAN_H / f
    best = None
    for k in range(1, 61):
        loops, ok, veh_cost, vh, km_day, n_veh, fills_o, fills_b, caps = [], True, 0.0, 0.0, 0.0, 0, [], [], []
        for sec in sweep(HUBXY, pts, k):
            if not sec:
                continue
            km, _ = tour(HUBXY, sec)
            eup_run = sum(PROD[q["p"]]["eup"] for q in sec) * (1 + uplift) / f
            ret_run = sum(PROD[q["p"]]["eup"] * PROD[q["p"]]["ret"] for q in sec) * (1 + uplift) / f
            kg_run = sum(PROD[q["p"]]["eup"] * PROD[q["p"]]["kg"] for q in sec) * (1 + uplift) / f
            kg_back = sum(PROD[q["p"]]["eup"] * PROD[q["p"]]["ret"] * PROD[q["p"]]["kg"] * 0.5 for q in sec) * (1 + uplift) / f  # empties ~half weight [ASS]
            svc_h = sum(PROD[q["p"]]["s_fix"] + PROD[q["p"]]["s_eup"] * PROD[q["p"]]["eup"] * (1 + uplift) / f
                        + PICK_MIN_PER_EUP * PROD[q["p"]]["eup"] * PROD[q["p"]]["ret"] * (1 + uplift) / f for q in sec) / 60
            gdp = any(PROD[q["p"]]["gdp"] for q in sec)
            choice = None
            for v in ("e-cargo bike", "e-van 3.5t", "e-truck 18t"):
                if not (cap_ok(v, max(eup_run, ret_run), max(kg_run, kg_back))):
                    continue
                dur = km / SPEED[v] + svc_h + 0.1          # + 6 min loading at the hub per run [ASS]
                if dur > MAX_RUN_H:
                    continue
                n = math.ceil(dur / min(T_h, MAX_RUN_H) - 1e-9)   # vehicles phased on the loop
                busy = f * dur
                paid = n * max(MIN_PAID_H, busy / n + PREP_H)
                c = run_cost(v, paid, f * km, gdp, False)
                if choice is None or c < choice[0]:
                    choice = (c, v, n, paid, f * km, eup_run / VEHICLES[v]["floor_eup"], ret_run / VEHICLES[v]["floor_eup"], dur)
            if choice is None:
                ok = False; break
            c, v, n, paid, kmd, fo, fb, dur = choice
            veh_cost += c; vh += paid; km_day += kmd; n_veh += n; fills_o.append(fo); fills_b.append(fb)
            loops.append(dict(stops=len(sec), km=round(km, 1), vehicle=v, vehicles=n, run_h=round(dur, 2),
                              eup_run=round(eup_run, 2), ret_run=round(ret_run, 2)))
        if not ok:
            continue
        eup_day = sum(PROD[q["p"]]["eup"] for q in pts) * (1 + uplift)
        ret_day = sum(PROD[q["p"]]["eup"] * PROD[q["p"]]["ret"] for q in pts) * (1 + uplift)
        other2, staff_min = handling_per_eup()
        moved = eup_day + ret_day                                  # returns are handled twice too
        staff = max(moved * staff_min / 60, (SPAN_H + 1.0) if f >= 4 else 4.0) * STAFF_COST_H   # 1 worker present [ASS]
        handling = (moved * other2 + staff) / eup_day
        area = eup_day * P.m2_per_eup_day / max(1.0, f / 2) + n_veh * P.m2_per_vehicle   # less buffer with flow [ASS]
        space = (area * HUB["rent_m2"] + n_veh * P.charger_chf_year / 300 * 300) / (eup_day * 300)
        cool = sum(PROD[q["p"]]["eup"] * PROD[q["p"]]["chill"] for q in pts) * (1 + uplift) * 8.0 / eup_day
        lm = veh_cost / eup_day
        total = lm + handling + space + cool
        if best is None or total < best["cst"]:
            best = dict(k=len(loops), cst=round(total, 2), lastmile=round(lm, 2), handling=round(handling, 2),
                        space=round(space, 2), cool=round(cool, 2), vehicles=n_veh, vehicle_h=round(vh, 1),
                        km_day=round(km_day, 1), eup_day=round(eup_day, 1), ret_day=round(ret_day, 1),
                        fill_out=round(sum(fills_o) / len(fills_o), 3), fill_back=round(sum(fills_b) / len(fills_b), 3),
                        bikes=sum(l["vehicles"] for l in loops if l["vehicle"] == "e-cargo bike"),
                        vans=sum(l["vehicles"] for l in loops if l["vehicle"] == "e-van 3.5t"),
                        trucks=sum(l["vehicles"] for l in loops if l["vehicle"] == "e-truck 18t"),
                        eup_run_mean=round(sum(l["eup_run"] for l in loops) / len(loops), 2), loops=loops)
    return best


def road(prods, f, uplift):
    """Each shipper alone, f waves a day from the consolidation hub, each wave done within MAX_RUN_H in the city."""
    tot_cost, tot_eup, vehicles, vh, fills = 0.0, 0.0, 0, 0.0, []
    for pr in prods:
        pts = stops_for([pr])
        cfg = PROD[pr]
        best = None
        for m in range(1, len(pts) + 1):
            cost, ok, nv, hours, fl = 0.0, True, 0, 0.0, []
            for sec in sweep(ENTRY, pts, m):
                if not sec:
                    continue
                km_city, _ = tour(ENTRY, sec)
                eup_w = len(sec) * cfg["eup"] * (1 + uplift) / f
                kg_w = eup_w * cfg["kg"]
                svc = len(sec) * (cfg["s_fix"] + cfg["s_eup"] * cfg["eup"] * (1 + uplift) / f
                                  + PICK_MIN_PER_EUP * cfg["eup"] * cfg["ret"] * (1 + uplift) / f) / 60
                choice = None
                for v in ("diesel van 3.5t", "diesel truck 18t"):
                    if not cap_ok(v, eup_w, kg_w):
                        continue
                    city_h = km_city / SPEED[v] + svc
                    if city_h > MAX_RUN_H:
                        continue
                    route_h = 2 * P.road_haul_km / HW_KMH + city_h
                    paid = max(MIN_PAID_H, f * route_h + f * PREP_H) if f * route_h <= 9 else f * (route_h + PREP_H)
                    c = run_cost(v, paid, f * (2 * P.road_haul_km + km_city), cfg["gdp"], True)
                    if choice is None or c < choice[0]:
                        choice = (c, paid, eup_w / VEHICLES[v]["floor_eup"])
                if choice is None:
                    ok = False; break
                cost += choice[0]; hours += choice[1]; nv += 1; fl.append(choice[2])
            if ok:
                if best is None or cost < best[0]:
                    best = (cost, nv, hours, sum(fl) / len(fl))
                if best and m > best[1] + 6:
                    break
        eup_day = len(pts) * cfg["eup"] * (1 + uplift)
        tot_cost += best[0]; tot_eup += eup_day; vehicles += best[1]; vh += best[2]; fills.append(best[3])
    return dict(road=round(tot_cost / tot_eup, 2), road_day=round(tot_cost), road_vehicles=vehicles,
                road_vehicle_h=round(vh, 1), road_fill_out=round(sum(fills) / len(fills), 3))


if __name__ == "__main__":
    out = []
    for sname, prods in SETS.items():
        for up in UPLIFTS:
            for f in FREQS:
                u = up if f >= 4 else 0.0          # extra categories join only with continuous service [ASS]
                c = cst(prods, f, u)
                r = road(prods, f, u)
                row = dict(set=sname, uplift=up, uplift_applied=u, f=f, T_min=round(720 / f), **{k: v for k, v in c.items() if k != "loops"},
                           **r, mh=round(r["road"] - c["cst"], 2), loops_detail=c["loops"])
                out.append(row)
                if up == 0.0:
                    print(f"{sname:12} f={f:2d} T={720 // f:3d}  CST {c['cst']:6.1f} (lm {c['lastmile']:5.1f} h {c['handling']:4.1f} s {c['space']:4.1f})"
                          f"  road {r['road']:6.1f}  MH {r['road'] - c['cst']:6.1f}  K={c['k']:2d} veh {c['vehicles']:3d} "
                          f"(b{c['bikes']} v{c['vans']} t{c['trucks']}) fill {c['fill_out']:.2f}/{c['fill_back']:.2f}  road veh {r['road_vehicles']}")
    json.dump(out, open(HERE / "results" / "loops.json", "w"), indent=1)
