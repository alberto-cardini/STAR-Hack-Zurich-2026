"""S0-BINZ location test: runs s0_model.evaluate_location (imported, unmodified) for the 3 customer sets, volume
scaling to 300 EUP/day and the site-specific sensitivities. Writes results/runs.json + results/summary.csv.
Detour factor: measured with OSRM (osrm/osrm_stats.json, all pairs weighted) and passed as override; it applies
to BOTH chains' intra-city legs (same customers, same streets)."""
import contextlib, csv, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "02_scenarios" / "S0"))
import s0_model as m  # noqa: E402

LAT, LON, TYPE, RENT = 47.3615, 8.5200, "industrial", 150.0     # candidates.json [ASSUMPTION rent mid of 130-180]
OSRM = json.load(open(HERE / "osrm" / "osrm_stats.json"))
DET = OSRM["all"]["detour_weighted"]                                # [OSRM] 1.52 (model default 1.3)
K67 = json.load(open(HERE / "results" / "customers_k67_shift.json"))
SETS = {"1_shipper_20eup": "1 shipper 20 EUP", "2_shippers": "2 shippers 51 EUP", "3_shippers_100eup": "3 shippers 100 EUP"}

# enclosed (noise-insulated) loading hall so that loading before 06:00 is indoors [ASSUMPTION]:
# light steel/insulated hall CHF 1,800/m2 built, 25 y, 4 % -> annuity; area = model portal area
HALL_CHF_M2, HALL_Y, HALL_I = 1800.0, 25, 0.04


@contextlib.contextmanager
def road_stop_plus(minutes):
    """+X min per stop on the ROAD comparator too (road_model reads DEFAULTS at call time); restored afterwards."""
    old = m.rm.DEFAULTS["stop_fixed_min"]
    m.rm.DEFAULTS["stop_fixed_min"] = old + minutes
    try:
        yield
    finally:
        m.rm.DEFAULTS["stop_fixed_min"] = old


def row(label, r, extra=None):
    V = r["volume_eup_per_day"]
    bike_eup = sum(x["eup"] for x in r["shift_plan"] if x["type"] == "bike")
    out = dict(case=label, eup_day=V, stops=r["stops_after_merging"], eup_per_stop=r["avg_eup_per_stop"],
               s0_chf_eup=r["s0_total_excl_main_haul"], road_ref_chf_eup=r["road_ref_per_eup"],
               road_best_chf_eup=r["road_best_per_eup"], max_main_haul_ref=r["max_main_haul_per_eup"],
               max_main_haul_best=r["max_main_haul_vs_best_road"],
               lm_vehicles_chf_eup=r["cost_per_eup"]["last_mile_vehicles"],
               portal_chf_eup=round(r["s0_total_excl_main_haul"] - r["cost_per_eup"]["last_mile_vehicles"], 2),
               lt_s0_avg=r["lead_time"]["s0_avg_h"], lt_s0_max=r["lead_time"]["s0_max_h"],
               lt_road_avg=r["lead_time"]["road_avg_h"], lt_road_max=r["lead_time"]["road_max_h"],
               bike_share_eup=round(bike_eup / V, 3), vehicles=json.dumps(r["vehicles"]),
               km_s0=r["km"]["s0_last_mile"], km_road=r["km"]["road"], co2_s0=r["co2_kg_per_eup"]["s0"],
               co2_road=r["co2_kg_per_eup"]["road"], drivers=r["staff"]["drivers_riders"],
               portal_workers=r["staff"]["portal_peak_workers"], portal_staff_h=r["staff"]["portal_staff_hours"],
               portal_shift=r["staff"]["portal_shift"], portal_m2=r["portal"]["area_m2"],
               yard_m2=r["portal"]["fleet_parking_m2"], peak_discharge_eup_h=r["portal"]["peak_container_discharge_eup_per_h"],
               unloading_points=r["portal"]["unloading_points"],
               on_time_after_delay=json.dumps(r["robustness_on_time_share_after_funicular_delay"]),
               late_eup_in_plan=r["late_eup_in_plan"], fleet_plan=r["fleet_plan"],
               waves=json.dumps([(w["window"], w["eup"], w["s0_cost_per_eup"], w["road_ref_cost_per_eup"], w["max_main_haul"])
                                 for w in r["by_window"]]))
    if extra:
        out.update(extra)
    return out


def ev(cust, rent=RENT, **ov):
    return m.evaluate_location(LAT, LON, TYPE, rent, cust, **ov)


def main():
    rows, full = [], {}

    def add(label, r, extra=None):
        rows.append(row(label, r, extra))
        full[label] = r
        print(f"{label:60s} S0 {r['s0_total_excl_main_haul']:6.1f} road {r['road_ref_per_eup']:6.1f} "
              f"maxMH {r['max_main_haul_per_eup']:6.1f}/{r['max_main_haul_vs_best_road']:6.1f} "
              f"LT {r['lead_time']['s0_avg_h']}/{r['lead_time']['road_avg_h']} veh {r['vehicles']} late {r['late_eup_in_plan']}",
              flush=True)

    # 1) three customer sets: model factor 1.3 vs OSRM-measured factor
    for sc, lab in SETS.items():
        c = m.load_customers(sc)
        add(f"{lab} | detour 1.3 (model)", ev(c))
        add(f"{lab} | detour {DET} (OSRM)", ev(c, detour_factor=DET))
        add(f"{lab} | OSRM, roll containers (S0-R)", ev(c, detour_factor=DET, handling_mode="roll"))

    # 2) volume scaling (3 shippers base 100 EUP): drops x f (same addresses) and addresses x f (density)
    c3 = m.load_customers("3_shippers_100eup")
    for f in (2, 3):
        add(f"3 shippers x{f} drops ({100*f} EUP) | OSRM", ev(m.scale_customers(c3, f), detour_factor=DET))
        add(f"3 shippers x{f} addresses ({100*f} EUP) | OSRM", ev(m.densify_customers(c3, f), detour_factor=DET))

    # 3) sensitivities on 2 shippers (headline) and 3 shippers, all with OSRM detour
    for sc in ("2_shippers", "3_shippers_100eup"):
        lab = SETS[sc]
        c = m.load_customers(sc)
        for rent in (130, 180):
            add(f"{lab} | rent {rent}", ev(c, rent=rent, detour_factor=DET))
        add(f"{lab} | 30% customers moved to Kreis 6/7", ev(K67[sc]["customers"], detour_factor=DET),
            dict(note=f"records moved {K67[sc]['share_records_moved']}, EUP moved {K67[sc]['share_eup_moved']}"))
        add(f"{lab} | e-van only (no 7.5 t, no bikes)", ev(c, detour_factor=DET, vehicles_allowed=("evan",)))
        add(f"{lab} | e-van + bike (no trucks)", ev(c, detour_factor=DET, vehicles_allowed=("bike", "evan")))
        add(f"{lab} | e-van only + K6/7 shift", ev(K67[sc]["customers"], detour_factor=DET, vehicles_allowed=("evan",)))
        r = ev(c, detour_factor=DET, portal_open_h=6.0)
        add(f"{lab} | no loading before 06:00 (portal opens 06:00)", r)
        # mitigation: enclosed hall (indoor loading allowed from 03:00): add hall annuity to the base
        rb = ev(c, detour_factor=DET)
        ann = m.hm.annuity(HALL_I, HALL_Y) * HALL_CHF_M2 * rb["portal"]["area_m2"]
        add_pe = ann / (rb["volume_eup_per_day"] * 300)
        rows.append(dict(row(f"{lab} | enclosed loading hall (indoor pre-06 loading)", rb),
                         s0_chf_eup=round(rb["s0_total_excl_main_haul"] + add_pe, 2),
                         max_main_haul_ref=round(rb["max_main_haul_per_eup"] - add_pe, 2),
                         max_main_haul_best=round(rb["max_main_haul_vs_best_road"] - add_pe, 2),
                         note=f"[ASSUMPTION] hall {HALL_CHF_M2:.0f} CHF/m2 x {rb['portal']['area_m2']:.0f} m2, {HALL_Y} y 4 %: "
                              f"+{add_pe:.2f} CHF/EUP on top of the OSRM base"))
        print(f"{lab} enclosed hall +{add_pe:.2f} CHF/EUP")
        stop5 = {f"veh_{k}_stop_fixed_min": m.VEH[k]["stop_fixed_min"] + 5 for k in m.VEH}
        add(f"{lab} | +5 min per stop (S0 only)", ev(c, detour_factor=DET, **stop5))
        with road_stop_plus(5):
            add(f"{lab} | +5 min per stop (both chains)", ev(c, detour_factor=DET, **stop5))
        add(f"{lab} | traffic time x1.25 (both)", ev(c, detour_factor=DET, traffic_time_factor=1.25))
        add(f"{lab} | sync slack 30 min (robustness buffer)", ev(c, detour_factor=DET, sync_slack_min=30))
    # 1-shipper specific: e-van only is the model's own choice; check K6/7
    add("1 shipper 20 EUP | 30% customers moved to Kreis 6/7", ev(K67["1_shipper_20eup"]["customers"], detour_factor=DET))

    with open(HERE / "results" / "summary.csv", "w", newline="") as f:
        keys = list(dict.fromkeys(k for r in rows for k in r))
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    slim = {k: {kk: v for kk, v in r.items() if kk not in ("road_groups",)} for k, r in full.items()}
    json.dump(dict(site=dict(lat=LAT, lon=LON, type=TYPE, rent=RENT), osrm_detour=DET, runs=slim),
              open(HERE / "results" / "runs.json", "w"), indent=1, default=str)


if __name__ == "__main__":
    main()
