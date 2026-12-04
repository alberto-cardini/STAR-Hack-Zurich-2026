"""S0-HB location test (Zurich HB north / Sihlquai, Kreis 5). Imports the S0 model unchanged.

Distance modes
  model13 : model default, straight line x 1.3 [ASSUMPTION CONTEXT.md]
  scalar16: straight line x 1.6 [OSRM: distance-weighted factor 1.56-1.71 measured from this portal and between customers]
  osrm    : real OSRM road km per leg (portal<->customer and customer<->customer, asymmetric) for every point in the
            matrix; points not in the matrix (densified customers) fall back to straight line x 1.6.
            Implemented by swapping s0_model.hav_km in memory (file NOT modified) with detour_factor=1.0.
            Speeds stay the model's urban speeds (18 km/h trucks, 20 vans), which are slower than OSRM free-flow
            (median 27-28 km/h) -> conservative; an OSRM-speed sensitivity is run separately.
Writes results/*.json and results/summary.csv.
"""
import copy
import csv
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "02_scenarios" / "S0"))
import s0_model as m  # noqa: E402

rm = m.rm
LAT, LON, TYPE, RENT = 47.3812, 8.5355, "inner_city", 230.0
BINZ = (47.3615, 8.5200, "industrial", 150.0)
MUL = (47.3855, 8.4735, "rail_land", 120.0)
OUT = HERE / "results"
OUT.mkdir(exist_ok=True)

# ---------------------------------------------------------------- OSRM matrix patch
_hav_orig = m.hav_km
tab = json.loads((HERE / "osrm" / "table.json").read_text())
_idx = {(round(p[0], 6), round(p[1], 6)): i for i, p in enumerate(tab["_points"])}
_D = tab["distances"]
FALLBACK = 1.6


def _key(p):
    return (round(float(p[0]), 6), round(float(p[1]), 6))


def hav_osrm(a, b):
    h = _hav_orig(a, b)
    if h < 0.05:                       # merge radius / identical points: keep geometry
        return h
    i, j = _idx.get(_key(a)), _idx.get(_key(b))
    if i is not None and j is not None and _D[i][j] is not None:
        return _D[i][j] / 1000.0
    return h * FALLBACK


def run(customers, mode="osrm", lat=LAT, lon=LON, ltype=TYPE, rent=RENT, **ov):
    if mode == "osrm":
        m.hav_km = hav_osrm
        ov = {"detour_factor": 1.0, **ov}
    else:
        m.hav_km = _hav_orig
        if mode == "scalar16":
            ov = {"detour_factor": 1.6, **ov}
    try:
        return m.evaluate_location(lat, lon, ltype, rent, customers, **ov)
    finally:
        m.hav_km = _hav_orig


def bike_share(r):
    tot = sum(x["eup"] for x in r["shift_plan"])
    b = sum(x["eup"] for x in r["shift_plan"] if x["type"] == "bike")
    return round(b / tot, 3) if tot else 0.0


def row(label, r, extra=None):
    d = dict(case=label, eup_day=r["volume_eup_per_day"], stops=r["stops_after_merging"],
             s0=r["s0_total_excl_main_haul"], road_ref=r["road_ref_per_eup"], road_best=r["road_best_per_eup"],
             max_mh_ref=r["max_main_haul_per_eup"], max_mh_best=r["max_main_haul_vs_best_road"],
             lt_s0_avg=r["lead_time"]["s0_avg_h"], lt_s0_max=r["lead_time"]["s0_max_h"],
             lt_road_avg=r["lead_time"]["road_avg_h"], lt_road_max=r["lead_time"]["road_max_h"],
             bike_share=bike_share(r), vehicles=json.dumps(r["vehicles"]), plan=r["fleet_plan"],
             km_s0=r["km"]["s0_last_mile"], km_road=r["km"]["road"],
             co2_s0=r["co2_kg_per_eup"]["s0"], co2_road=r["co2_kg_per_eup"]["road"],
             drivers=r["staff"]["drivers_riders"], portal_workers=r["staff"]["portal_peak_workers"],
             portal_staff_h=r["staff"]["portal_staff_hours"], portal_shift=r["staff"]["portal_shift"],
             area_m2=r["portal"]["area_m2"], yard_m2=r["portal"]["fleet_parking_m2"],
             peak_eup_h=r["portal"]["peak_container_discharge_eup_per_h"],
             unloading_points=r["portal"]["unloading_points"], discharge_by=r["discharge_by"],
             on_time_15=r["robustness_on_time_share_after_funicular_delay"]["15min"],
             on_time_30=r["robustness_on_time_share_after_funicular_delay"]["30min"],
             on_time_60=r["robustness_on_time_share_after_funicular_delay"]["60min"],
             late_eup=r["late_eup_in_plan"],
             wave1=next((w for w in r["by_window"]), {}).get("max_main_haul"))
    if extra:
        d.update(extra)
    return d


ROWS, FULL = [], {}


def rec(label, r, extra=None):
    ROWS.append(row(label, r, extra))
    FULL[label] = r
    x = ROWS[-1]
    print(f"{label:58s} S0 {x['s0']:6.1f} road {x['road_ref']:6.1f} MH {x['max_mh_ref']:6.1f}/{x['max_mh_best']:6.1f} "
          f"LT {x['lt_s0_avg']}/{x['lt_road_avg']} bike {x['bike_share']} veh {x['vehicles']} UP {x['unloading_points']} "
          f"late {x['late_eup']}", flush=True)
    return r


SETS = {"1sh_20": m.load_customers("1_shipper_20eup"), "2sh_51": m.load_customers("2_shippers"),
        "3sh_100": m.load_customers("3_shippers_100eup")}

# ---------------------------------------------------------------- 1. distance modes x customer sets
for mode in ("model13", "scalar16", "osrm"):
    for k, c in SETS.items():
        rec(f"{k} | {mode}", run(c, mode))

# OSRM speed calibration: OSRM median 27-28 km/h vs model 18 (trucks) -> traffic_time_factor 18/27.9 = 0.65
# applied to BOTH chains' city driving (optimistic night-time bound)
for k in ("2sh_51", "3sh_100"):
    rec(f"{k} | osrm + OSRM speeds (ttf 0.65)", run(SETS[k], "osrm", traffic_time_factor=0.65))

# ---------------------------------------------------------------- 2. volume scaling (3-shipper mix)
c3 = SETS["3sh_100"]
for f in (1.5, 2.0, 3.0):
    rec(f"3sh x{f} drops same addresses ({int(100*f)} EUP) | osrm", run(m.scale_customers(c3, f), "osrm"))
rec("3sh x3 addresses densified (300 EUP) | osrm(+1.6 fallback)", run(m.densify_customers(c3, 3), "osrm"))

# ---------------------------------------------------------------- 3. edge-site comparison on equal distance basis
for k in ("2sh_51", "3sh_100"):
    for name, site in (("BINZ", BINZ), ("MUL", MUL)):
        for mode in ("model13", "scalar16"):
            rec(f"{k} | {mode} | site {name}", run(SETS[k], mode, *site))

# ---------------------------------------------------------------- 4. site-specific sensitivity (osrm base)
STOP = {"bike": 6.0, "evan": rm.DEFAULTS["stop_fixed_min"], "etruck75": rm.DEFAULTS["stop_fixed_min"],
        "etruck18": rm.DEFAULTS["stop_fixed_min"]}
ENCL_CHF_M2 = 800.0          # [ASSUMPTION] acoustic doors, enclosure, ventilation, lighting of the loading strip
ENCL_ANN = ENCL_CHF_M2 * (0.04 / (1 - 1.04 ** -15))   # 15 y, 4 % -> CHF/m2/yr


def sens(key, c, vol_label):
    base = rec(f"{vol_label} | SENS base (osrm, rent 230)", run(c, "osrm"))
    rec(f"{vol_label} | SENS rent 200", run(c, "osrm", rent=200))
    rec(f"{vol_label} | SENS rent 260", run(c, "osrm", rent=260))
    rec(f"{vol_label} | SENS transfer 15 min (shaft/lift)", run(c, "osrm", transfer_min=15.0))
    rec(f"{vol_label} | SENS roll containers (1 step)", run(c, "osrm", handling_mode="roll"))
    # unloading points <= 3: stretch discharge (earlier container arrival = larger sync slack) until <= 3
    if base["portal"]["unloading_points"] <= 3:
        rec(f"{vol_label} | SENS unloading points <=3 (already {base['portal']['unloading_points']})", base)
    else:
        done = False
        for slack in (30, 45, 60, 90, 120):
            for dby in ("portal_staff", "driver"):
                r = run(c, "osrm", sync_slack_min=float(slack), discharge_by=dby)
                if r["portal"]["unloading_points"] <= 3:
                    rec(f"{vol_label} | SENS unloading points <=3 (slack {slack} min, {dby})", r)
                    done = True
                    break
            if done:
                break
        if not done:
            rec(f"{vol_label} | SENS unloading points <=3 NOT reached (slack 120)", r)
    # no outdoor loading before 06:00 -> (a) portal opens 06:00
    r = run(c, "osrm", portal_open_h=6.0)
    rec(f"{vol_label} | SENS no loading before 06:00 (portal opens 06:00)", r)
    # (b) enclosed / indoor loading strip, rent 260, enclosure capex
    r = run(c, "osrm", rent=260)
    add = ENCL_ANN * r["portal"]["area_m2"] / (r["volume_eup_per_day"] * 300)
    r2 = copy.deepcopy(r)
    r2["s0_total_excl_main_haul"] = round(r["s0_total_excl_main_haul"] + add, 2)
    r2["max_main_haul_per_eup"] = round(r["max_main_haul_per_eup"] - add, 2)
    r2["max_main_haul_vs_best_road"] = round(r["max_main_haul_vs_best_road"] - add, 2)
    rec(f"{vol_label} | SENS enclosed indoor bay (rent 260 + enclosure)", r2, dict(enclosure_chf_per_eup=round(add, 2)))
    # +5 min per stop (Kreis 5 / Altstadt: no kerb space, walking distance)
    stop_ov = {f"veh_{k}_stop_fixed_min": v + 5.0 for k, v in STOP.items()}
    rec(f"{vol_label} | SENS +5 min/stop S0 only", run(c, "osrm", **stop_ov))
    old = rm.DEFAULTS["stop_fixed_min"]
    rm.DEFAULTS["stop_fixed_min"] = old + 5.0
    try:
        rec(f"{vol_label} | SENS +5 min/stop both chains", run(c, "osrm", **stop_ov))
    finally:
        rm.DEFAULTS["stop_fixed_min"] = old
    # combined worst site case
    old = rm.DEFAULTS["stop_fixed_min"]
    r = run(c, "osrm", rent=260, transfer_min=15.0, **stop_ov)
    add = ENCL_ANN * r["portal"]["area_m2"] / (r["volume_eup_per_day"] * 300)
    r2 = copy.deepcopy(r)
    for kk in ("s0_total_excl_main_haul",):
        r2[kk] = round(r[kk] + add, 2)
    r2["max_main_haul_per_eup"] = round(r["max_main_haul_per_eup"] - add, 2)
    r2["max_main_haul_vs_best_road"] = round(r["max_main_haul_vs_best_road"] - add, 2)
    rec(f"{vol_label} | SENS COMBINED rent260+transfer15+enclosed+5min/stop(S0)", r2)


sens("2", SETS["2sh_51"], "2sh_51")
sens("3", SETS["3sh_100"], "3sh_100")
sens("300", m.scale_customers(c3, 3.0), "3sh_x3_300")

with open(OUT / "summary.csv", "w", newline="") as f:
    keys = list(dict.fromkeys(k for r in ROWS for k in r))
    w = csv.DictWriter(f, fieldnames=keys)
    w.writeheader()
    w.writerows(ROWS)


def slim(r):
    return {k: r[k] for k in ("volume_eup_per_day", "stops_after_merging", "cost_per_eup", "last_mile_breakdown_per_eup",
                              "s0_total_excl_main_haul", "road_ref_per_eup", "road_best_per_eup",
                              "max_main_haul_per_eup", "max_main_haul_vs_best_road", "fleet_plan", "lead_time",
                              "by_window", "vehicles", "vehicle_paid_hours", "staff", "portal", "km", "co2_kg_per_eup",
                              "robustness_on_time_share_after_funicular_delay", "late_eup_in_plan", "shift_plan",
                              "params_used", "discharge_by")}


(OUT / "results_full.json").write_text(json.dumps({k: slim(v) for k, v in FULL.items()}, indent=1, default=str))
print("wrote", OUT)
