"""Build demo/city.json for the 'Whole city' section from results/city.json (citymodel.py)."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
d = json.load(open(HERE / "results" / "city.json"))
bk = d["best_k"]
ORDER = ["pharmacy", "post", "gastro", "bakery", "fresh", "food_indep", "food_chain", "nonfood", "construction"]
COL = {"pharmacy": "#2f6fde", "post": "#d99a00", "gastro": "#c2410c", "bakery": "#9a5b2e", "fresh": "#5f8f1a",
       "food_indep": "#0f766e", "food_chain": "#64748b", "nonfood": "#8b5cf6", "construction": "#a16207"}
EUP_TXT = {
    "pharmacy": "0.5 EUP/day (1 roll container of totes)", "post": "4 EUP/day (~8 roll containers)",
    "gastro": "restaurant 0.6, fast food 0.4, café/bar/pub 0.25 EUP/day", "bakery": "1.0 EUP/day × 1.38",
    "fresh": "0.5 EUP/day × 1.38", "food_indep": "0.6 EUP/day × 1.38",
    "food_chain": "supermarket 4, chain convenience 1 EUP/day × 1.38",
    "nonfood": "0.1–0.4 EUP/day by type (department store 2) × 1.38", "construction": "0.9 EUP/site/day, 800 kg pallets",
}
TIMES = {"pharmacy": "4 passes 07–16 (2–6 selectable)", "post": "08:00 + 15:00", "gastro": "06:00 / 08:00 waves",
         "bakery": "04:45 / 05:30 waves", "fresh": "05:30 / 07:00", "food_indep": "06:00 / 07:30",
         "food_chain": "05:15 / 06:30 + 14:00 top-up", "nonfood": "07:00 / 08:30", "construction": "07:00 / 08:00 / 09:00"}
roads = {(r["seg"], r["f"]): r for r in d["roads"]}
systems = {(s["k"], s["fp"]): s for s in d["systems"]}
out = dict(order=ORDER, col=COL, cap_h=1800, meta=d["meta"], best_k=bk,
           k_total={str(s["k"]): s["total_day"] for s in d["systems"] if s["fp"] == 4},
           segs={}, fp={}, hubs=systems[(bk, 4)]["hubs"])
NAMES = {"way/28453108": "Binz / Giesshübel industrial area (Kreis 3)", "way/14390488": "Schlachthofareal (Kreis 9)",
         "way/426426108": "Oerlikon, Binzmühle industrial area (Kreis 11)", "way/39607078": "Swissmill area (Kreis 5)",
         "way/660680670": "Sihlfeld industrial strip (Kreis 3)"}   # [OSM] unnamed ways: area names from their position
for h in out["hubs"]:
    h["label"] = NAMES.get(h["id"], h["name"])
for s in ORDER:
    c = d["segs"][s]
    out["segs"][s] = dict(label=c["label"], why=c["why"], kg=c["kg"], ret=c["ret"], chill=c["chill"],
                          eup_txt=EUP_TXT[s], times=TIMES[s], road_km=c["road_km"])
for fp in (2, 4, 6):
    sysr = systems[(bk, fp)]
    rows = {}
    for s in ORDER:
        x = sysr["seg"][s]
        r = roads[(s, x["f"])]
        rows[s] = dict(points=x["points"], eup=x["eup_day"], ret=x["ret_day"], f=x["f"], cst=x["cst"], road=r["road"],
                       room=round(r["road"] - x["cst"], 2), fill_out=x["fill_out"], fill_back=x["fill_back"],
                       road_vehicles=r["road_vehicles"], runs=x["runs"])
    out["fp"][str(fp)] = dict(rows=rows, prof_in=sysr["prof_in"], prof_out=sysr["prof_out"], vehicles=sysr["vehicles"],
                              total_day=sysr["total_day"], hubs=[dict(name=h["name"], vehicles=h["vehicles"]) for h in sysr["hubs"]])
# points for the density map: [seg index, lat*1e4 - base, lon*1e4 - base]
LA0, LO0 = 47.32, 8.44
out["pts_base"] = [LA0, LO0]
out["pts"] = [[ORDER.index(p[0]), round((p[1] - LA0) * 1e4), round((p[2] - LO0) * 1e4)] for p in d["points"]]
json.dump(out, open(HERE / "demo" / "city.json", "w"), separators=(",", ":"))
print("city.json", (HERE / "demo" / "city.json").stat().st_size)
