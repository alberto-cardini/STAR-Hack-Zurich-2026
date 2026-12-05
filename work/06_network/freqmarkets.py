"""
Frequency -> new markets -> fuller network (pharmacies, Zurich city).

Pre-computes what the demo needs; the page applies the value levers live.
  A  value of frequency to a pharmacy, bottom-up (formulas below, evaluated live in the page)
  B  new market layers that join the same loops as the frequency rises (volumes, revenue, incremental cost)
  C  logistics delta: today's road setup at 2 waves vs CST loops at f waves (main haul excluded)

Loop costs come from loops.py (sweep + 2-opt freight loops, modello1 COST basis), run for f = 1..12 deliveries per
pharmacy per day and for extra loop-borne volume u (share of the pharmacies' base volume): C(f, u).

Two road references for C [ASS: documented below]:
  * road_today (realistic): trunk truck from the wholesaler warehouse to a platform ~12 km from the districts
    (Regensdorf, docs/pharma_mentor_brief.md) + platform handling (same 2 moves as the CST hub) + vans/trucks from
    12 km for every wave. This is how pharma is delivered today.
  * road_50 (CST reference, handbook rule 3): direct vehicle from the consolidation hub 50 km out for every wave.

python freqmarkets.py -> results/freqmarkets.json, demo/freq.json
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import loops as L                                       # noqa: E402

F = list(range(1, 13))                                  # deliveries per pharmacy per day
U = [0.0, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 2.5, 3.0]    # extra loop-borne volume / pharmacy base volume
PH = ["pharmacy"]

# ---------------------------------------------------------------------------------------------- trunk truck today
TRUNK_KM = 70.0          # [ASS] wholesaler warehouse (Niederbipp area) -> Zurich platform (Regensdorf), about 70 km by A1
TRUNK_KMH = 70.0         # [ASS] motorway average incl. approach
TRUNK_DOCK_H = 1.0       # [ASS] loading + unloading the trunk truck
V = L.VEHICLES["diesel truck 18t"]                      # [CST 2] 1.36 CHF/km, 90.92 CHF/h incl. driver, 15 EUP floor
S = L.S
trunk_trip = (V["c_km"] * 2 * TRUNK_KM + V["c_h"] * (2 * TRUNK_KM / TRUNK_KMH + TRUNK_DOCK_H)) \
    * (1 + S["chilled"]) * (1 + S["congestion"] + S["fuel_diesel"])      # [CST 1] GDP +20 %, 7.28 % + 8 %
TRUNK_PER_EUP = trunk_trip / V["floor_eup"]             # [ASS] trunk runs full (it serves the whole region)

PLATFORM_KM = 12.0       # [ASS / mentor brief] Regensdorf platform to the districts
PLATFORM_KMH = 45.0      # [ASS] mixed urban/suburban average from the platform


def road_at(f, haul_km, kmh):
    """Each wave: vehicles from `haul_km` out (loops.road logic, pharmacy only, base volume)."""
    old = (L.P.road_haul_km, L.HW_KMH)
    L.P.road_haul_km, L.HW_KMH = haul_km, kmh
    try:
        return L.road(PH, f, 0.0)
    finally:
        L.P.road_haul_km, L.HW_KMH = old


def main():
    base = None
    cst = {}
    for f in F:
        cst[f] = {}
        for u in U:
            c = L.cst(PH, f, u)
            cst[f][str(u)] = dict(day=round(c["cst"] * c["eup_day"], 1), per_eup=c["cst"], eup_day=c["eup_day"],
                                  ret_day=c["ret_day"], vehicles=c["vehicles"], bikes=c["bikes"], vans=c["vans"],
                                  trucks=c["trucks"], vehicle_h=c["vehicle_h"], fill_out=c["fill_out"],
                                  fill_back=c["fill_back"], loops=c["k"], handling=c["handling"])
        base = base or cst[f]["0.0"]["eup_day"]
    road50 = {f: road_at(f, 50.0, L.HW_KMH) for f in F}
    road12 = {f: road_at(f, PLATFORM_KM, PLATFORM_KMH) for f in F}
    eup = base
    handling_platform = cst[2]["0.0"]["handling"]                     # same 2 moves as at the CST hub [ASS]
    road_today_12 = road12[2]["road_day"] + (TRUNK_PER_EUP + handling_platform) * eup
    road_today_50 = road50[2]["road_day"]
    out = dict(
        f=F, u=U, n_pharm=len(L.stops_for(PH)), base_eup=eup, ret_share=L.PROD["pharmacy"]["ret"], days=300,
        span=[7.0, 19.0], funicular_min=83.3, hub_dwell_min=30.0, cap_h=1800,
        cst=cst,
        road50={f: dict(day=road50[f]["road_day"], per_eup=road50[f]["road"], vehicles=road50[f]["road_vehicles"]) for f in F},
        road12={f: dict(day=road12[f]["road_day"] + round((TRUNK_PER_EUP + handling_platform) * eup),
                        lastmile_day=road12[f]["road_day"], per_eup=round(road12[f]["road_day"] / eup + TRUNK_PER_EUP + handling_platform, 2),
                        vehicles=road12[f]["road_vehicles"]) for f in F},
        road_today=dict(r12=round(road_today_12), r50=round(road_today_50),
                        trunk_per_eup=round(TRUNK_PER_EUP, 2), trunk_trip=round(trunk_trip, 1),
                        platform_handling_per_eup=round(handling_platform, 2),
                        note="today = 2 waves; r12 = trunk to a 12 km platform + platform handling + vans from 12 km; r50 = direct from 50 km"),
        rates=dict(van_h=L.VEHICLES["e-van 3.5t"]["c_h"], van_km=L.VEHICLES["e-van 3.5t"]["c_km"],
                   bike_h=L.VEHICLES["e-cargo bike"]["c_h"], bike_km=L.VEHICLES["e-cargo bike"]["c_km"],
                   gdp=S["chilled"], congestion=S["congestion"], post_2h_window_chf=50.0,
                   coolbox_chf_eup=8.0),
    )
    json.dump(out, open(HERE / "results" / "freqmarkets.json", "w"), indent=1)
    json.dump(out, open(HERE / "demo" / "freq.json", "w"), separators=(",", ":"))
    print("trunk/EUP", round(TRUNK_PER_EUP, 2), "platform handling", handling_platform)
    print("road today 12km", round(road_today_12), "50km", round(road_today_50))
    for f in F:
        c0 = cst[f]["0.0"]
        print(f"f={f:2d} CST {c0['per_eup']:6.1f} day {c0['day']:7.0f} veh {c0['vehicles']:2d} (b{c0['bikes']} v{c0['vans']} t{c0['trucks']}) "
              f"fill {c0['fill_out']:.2f}/{c0['fill_back']:.2f} | road12 {out['road12'][f]['per_eup']:6.1f} road50 {road50[f]['road']:6.1f} "
              f"| u=1 CST {cst[f]['1.0']['per_eup']:6.1f} day {cst[f]['1.0']['day']:7.0f}")


if __name__ == "__main__":
    main()
