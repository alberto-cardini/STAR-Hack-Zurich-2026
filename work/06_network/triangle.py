"""Second use of the hub fleet: intra-city triangle after the morning wave (light, analytic on top of modello1).
Morning fleet hours come from re-solving modello1's hub VRP per flow [CALC]; the triangle itself is analytic [ASS]."""
import json
from concurrent.futures import ProcessPoolExecutor
import net_model as nm
from chain import run_chain
from params import VEHICLES

# [ASS] meals: 10 central kitchens -> 60 canteens/schools, 1 roll container of thermo-boxes (0.5 EUP, ~60 portions)
# per canteen; pickup 10:30-11:30, delivered by 12:00; empty thermo-boxes collected 13:30-15:00 and taken back to
# the kitchens (washing there). HACCP: thermo-boxes travel in dedicated roll containers, never on the same trolley
# as pharma waste/returns; vans are cleaned between the morning wave and the meal run.
T = dict(canteens=60, eup_per_canteen=0.5, van_cap_eup=2.5, loop_h=2.7, loop_km=28.0,
         rate_h=VEHICLES["e-van 3.5t"]["c_h"], rate_km=VEHICLES["e-van 3.5t"]["c_km"], congestion=0.0728,
         shift_h=9.0,
         bound_chf_eup=[6.7, 15.3],   # S1 'vehicles charged full day' +6.7 (site A, 55 EUP/d); K1 Sihlpost +15.3
         note="second use of the same vans and drivers; an intra-city flow, it uses no funicular slots")

def morning(prod):
    p = nm.base_params(); hub = json.load(open(nm.HERE / "results" / "hub.json"))
    h = run_chain(p, prod, nm.pois_for(prod), (hub["lat"], hub["lon"]), road=False)
    return prod, len(h["routes"]), sum(r["span_h"] + p.vehicle_prep_h for r in h["routes"])

if __name__ == "__main__":
    with ProcessPoolExecutor(2) as ex:
        m = list(ex.map(morning, ["pharmacy", "parcels", "construction", "bakery", "fv", "gastro"]))
    meals = T["canteens"] * T["eup_per_canteen"]
    loops = meals / T["van_cap_eup"]
    vh = loops * T["loop_h"]
    cost = (vh * T["rate_h"] + loops * T["loop_km"] * T["rate_km"]) * (1 + T["congestion"])
    out = dict(T, meals_eup_day=meals, loops=loops, vehicle_h=round(vh, 1), cost_day=round(cost),
               cost_per_meal_eup=round(cost / meals, 1),
               morning={k: dict(vehicles=n, vehicle_h=round(h, 1)) for k, n, h in m})
    json.dump(out, open(nm.HERE / "results" / "triangle.json", "w"), indent=1)
    print(json.dumps(out, indent=1))
