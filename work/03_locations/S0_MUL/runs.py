"""All S0-MUL runs. Writes results/runs.csv, results/runs.json, results/shift_plans.json. ~1 min.
Headline config = "osrm_rush": OSRM road km, OSRM car minutes x 1.3 (truck), x1.3 on legs from 06:30 for S0 AND
for road trucks of windows starting >= 06:30. Site = MUL_rail (corrected onto the rail land), rent 120."""
import csv
import json
from mul_common import HERE, SITES, m, mode, ev, row, _STRAIGHT

CS = {"1_shipper_20eup": m.load_customers("1_shipper_20eup"),
      "2_shippers": m.load_customers("2_shippers"),
      "3_shippers_100eup": m.load_customers("3_shippers_100eup")}
MODES = {"model": dict(name="model"), "osrm_night": dict(name="osrm"),
         "osrm_rush": dict(name="osrm", rush=1.3, rush_road=True)}
HEAD = MODES["osrm_rush"]
rows, plans = [], {}


def run(group, label, site, cust, md, **ov):
    with mode(**md):
        r = ev(site, cust, **ov)
    x = dict(group=group, site=site if isinstance(site, str) else "custom", **row(label, r))
    tot = r["volume_eup_per_day"]
    x["etruck75_eup_share"] = round(sum(s["eup"] for s in r["shift_plan"] if s["type"] == "etruck75") / tot, 3)
    x["max_mh_per_funicular_km"] = round(r["max_main_haul_per_eup"] / ov.get("main_haul_km", 50.0), 3)
    rows.append(x)
    plans[f"{group}|{label}|{x['site']}"] = dict(shift_plan=r["shift_plan"], by_window=r["by_window"],
                                                cost=r["cost_per_eup"], lm=r["last_mile_breakdown_per_eup"],
                                                portal=r["portal"], staff=r["staff"])
    print(f"{group:10s} {label:48s} {x['site']:9s} S0 {x['s0']:6.1f} road {x['road_ref']:6.1f} "
          f"MH {x['max_mh_ref']:6.1f}/{x['max_mh_best']:6.1f} LT {x['lt_s0_avg']}/{x['lt_road_avg']} {x['fleet']} late {x['late_eup']}")
    return r


# A. sites x modes x customer sets
for md_name, md in MODES.items():
    for site in ("MUL_given", "MUL_rail", "BINZ"):
        for cs, cu in CS.items():
            run("A_sites", f"{md_name} | {cs}", site, cu, md)

# B. volume scaling (headline mode, MUL_rail and BINZ for the penalty)
c3 = CS["3_shippers_100eup"]
vol = {"20 EUP (1 shipper)": CS["1_shipper_20eup"], "51 EUP (2 shippers)": CS["2_shippers"], "100 EUP (3 shippers)": c3,
       "200 EUP (drops x2)": m.scale_customers(c3, 2), "300 EUP (drops x3)": m.scale_customers(c3, 3),
       "300 EUP (addresses x3)": m.densify_customers(c3, 3)}
for site in ("MUL_rail", "BINZ"):
    for k, cu in vol.items():
        run("B_volume", k, site, cu, HEAD)

# C. site-specific sensitivity (headline mode, MUL_rail), on 2 and 3 shippers
def early(cu, start=4.0):
    return [dict(c, window=[start, c["window"][1]]) if m._window(c["window"])[0] <= 4.5 else c for c in cu]

def pre07(cu):
    return [c for c in cu if m._window(c["window"])[0] < 5.5]

stop5 = dict(veh_evan_stop_fixed_min=15.0, veh_etruck75_stop_fixed_min=15.0, veh_etruck18_stop_fixed_min=15.0,
             veh_bike_stop_fixed_min=11.0)
SENS = [
    ("base (headline)", HEAD, {}, None),
    ("rent 100", HEAD, dict(rent=100.0), None),
    ("rent 150", HEAD, dict(rent=150.0), None),
    ("roll containers (1 handling step)", HEAD, dict(handling_mode="roll"), None),
    ("no 7.5 t (CST vehicles only: e-van, 18 t, bike)", HEAD, dict(vehicles_allowed=("bike", "evan", "etruck18")), None),
    ("e-van only", HEAD, dict(vehicles_allowed=("evan",)), None),
    ("e-van only, pre-07 windows open 04:00 (night-drop boxes), vans leave ~03:45-04:00", HEAD,
     dict(vehicles_allowed=("evan",)), early),
    ("auto fleet, pre-07 windows open 04:00", HEAD, {}, early),
    ("7.5 t e-truck night-ban permit (from 03:00)", HEAD, dict(etruck_night_ban_exempt=True), None),
    ("+5 min per stop, S0 only", HEAD, stop5, None),
    ("+5 min per stop, both chains", dict(HEAD, road_stop_min=15.0), stop5, None),
    ("rush x1.5 after 06:30 (both)", dict(name="osrm", rush=1.5, rush_road=True), {}, None),
    ("rush x1.3 S0 only (road free-flow)", dict(name="osrm", rush=1.3, rush_road=False), {}, None),
    ("slow city: truck factor 1.6 all day + rush 1.3", dict(name="osrm", rush=1.3, rush_road=True, truck_factor=1.6), {}, None),
    ("funicular 45 km (portal on western edge)", HEAD, dict(main_haul_km=45.0), None),
    ("funicular 40 km", HEAD, dict(main_haul_km=40.0), None),
    ("sync slack 30 min", HEAD, dict(sync_slack_min=30.0), None),
    ("night mode cost (10 % legal, both chains)", HEAD, dict(night_mode="cost"), None),
    ("pre-07 drops only (wave-1 robustness)", HEAD, {}, pre07),
]
for cs in ("2_shippers", "3_shippers_100eup"):
    for label, md, ov, fn in SENS:
        cu = fn(CS[cs]) if fn else CS[cs]
        run(f"C_sens_{cs[:1]}sh", label, "MUL_rail", cu, md, **ov)

rows_keys = list(rows[0].keys())
with open(HERE / "results" / "runs.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=rows_keys)
    w.writeheader()
    w.writerows(rows)
(HERE / "results" / "runs.json").write_text(json.dumps(rows, indent=1))
(HERE / "results" / "shift_plans.json").write_text(json.dumps(plans, indent=1, default=str))
print("geometry: MUL_rail -> BINZ straight km", round(_STRAIGHT(SITES["MUL_rail"], SITES["BINZ"]), 2),
      "| MUL_given -> MUL_rail", round(_STRAIGHT(SITES["MUL_given"], SITES["MUL_rail"]), 2))
