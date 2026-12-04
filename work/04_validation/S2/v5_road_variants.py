"""V5: road benchmark reproduction + variants (symmetric sensitivities, comparator choice, lead time basis)."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "work/02_scenarios/S2"))
import s2_model as m, road_model as rm
cust, _ = m.load_inputs(); C = m.prepare_customers(cust)
ORDER = ["pre07", "early", "morning"]
def flow(eup, win, ch, veh="truck18_diesel", **kw):
    w0, w1 = m.WINDOWS[win]; dl = {"deliver_before_h": w1, "earliest_drop_h": w0} if w1 <= 10 else {}
    r = rm.road_tour(veh, pallets_per_stop=eup, chilled=ch, **dl, **kw); n = r["stops"]
    while (r["tour_h"] > 9 or r["flags"]) and n > 1:
        n -= 1; r = rm.road_tour(veh, pallets_per_stop=eup, stops_per_tour=n, chilled=ch, **dl, **kw)
    return r
def bench(veh="truck18_diesel", bundled=False, **kw):
    tot = cost = lt = ltd = 0
    for c in C:
        items = ([(c["eup_per_day"], min((m.SHIPPER_ROAD_WINDOW[s] for s in c["flows"]), key=ORDER.index),
                   any(f["chilled_share"] >= 0.5 for f in c["flows"].values()))] if bundled else
                 [(f["eup"], m.SHIPPER_ROAD_WINDOW[s], f["chilled_share"] >= 0.5) for s, f in c["flows"].items()])
        for e, w, ch in items:
            r = flow(e, w, ch, veh, **kw)
            tot += e; cost += r["cost_per_eup"] * e; lt += r["lead_time_avg_h"] * e
            ltd += (r["lead_time_avg_h"] - (r["departure_h"] - r["start_loading_h"])) * e
    return {"chf_per_eup": round(cost / tot, 2), "lead_from_loading_h": round(lt / tot, 2), "lead_from_departure_h": round(ltd / tot, 2)}
out = {
    "S2 road_benchmark (reproduce)": round(m.road_benchmark(C)["chf_per_eup"], 2),
    "18t diesel per shipper (base)": bench(),
    "18t electric per shipper": bench("truck18_electric"),
    "18t diesel, multi-shipper bundled per address": bench(bundled=True),
    "18t electric, multi-shipper bundled per address": bench("truck18_electric", bundled=True),
    "18t diesel, cost-basis night (10% supplement, no +50% off-hours)": bench(off_hours=False, night_supplement=True),
    "18t diesel, stop time +5 min (15 min)": bench(stop_fixed_min=15.0),
    "18t diesel, urban speed x0.8": bench(urban_speed_kmh=18 * 0.8),
}
cafe = rm.road_tour("truck18_diesel", pallets_per_stop=2, deliver_before_h=7.0, earliest_drop_h=4.5)
hand = (105 * 1.36 + 3.146 * 90.92 + 0.5 * 90.92 * 2.237) * (1 + 0.0728 + 0.08) / 6
out["hand check cafe tour (3 stops x 2 EUP, pre-07)"] = {"model": round(cafe["cost_per_eup"], 2), "hand": round(hand, 2)}
Path(__file__).with_name("v5_road_variants.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
