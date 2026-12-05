"""Spreadsheet fallback for jurors who prefer Excel: the default case with live formulas.
Routes (the VRP output) are values; every cost is a formula over the Inputs sheet, so changing a yellow cell
recomputes like the demo's cost sliders. Build: .venv/bin/python demo/build_excel.py
`evaluate()` is a tiny formula evaluator used by the tests to check the formulas against the engine."""
import re
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine  # noqa: E402

OUT = Path(__file__).resolve().parent / "CST_demo_cost_model.xlsx"
YELLOW = PatternFill("solid", fgColor="FFF2CC")
BOLD = Font(bold=True)


def build(state=None, out=OUT):
    from params import HANDLING_A, NIGHT_END_H, RENT, STAFF, SURCHARGES, VEHICLES, COLD_STORAGE_MIN, \
        NIGHT_SUPPLEMENT_COST, DRIVER_SHARE_OF_HOURLY
    state = dict(engine.DEFAULTS, **(state or {}), food=False)
    out_ = engine.scenario(state, engine.SolveCache())
    res, h, r, row, p = out_["res"], out_["h"], out_["r"], out_["row"], out_["p"]
    cfg = p.products["pharmacy"]
    lo, hi = RENT[row["zone"]]

    wb = Workbook()
    ws = wb.active
    ws.title = "Inputs"
    inputs = [  # (name, value, unit, source, editable)
        ("Hub staff gross wage", state["staff_wage"], "CHF/year", "[CST 8] lohncheck median", True),
        ("Employer social contributions", STAFF["social"], "share", "[CST 8]", False),
        ("Paid hours per year", STAFF["hours_year"], "h", "[CST 8]", False),
        ("Rent level within zone band", state["rent_level"], "0-1", "[CST 3]", True),
        ("Handling cost level (range A)", state["handling_level"], "0-1", "[CST 4]", True),
        ("Funicular price charged by CST", state["main_haul_price"], "CHF/EUP", "[ASS] what CST charges", True),
        ("Chilled share 2-8 °C", cfg["chilled_share"], "share", "[ASS]", True),
        ("Cool box per chilled EUP (CST only)", cfg["cool_box_chf_eup"], "CHF", "[ASS]", True),
        ("Hub night share", cfg["hub_night_share"], "share", "[ASS] sorting 03:00-06:00", False),
        ("Night supplement on wage", NIGHT_SUPPLEMENT_COST, "share", "[ASS] LL art. 17b", False),
        ("Unloading a CST container", p.unload_min_per_container, "min", "[ASS]", True),
        ("One pallet move", p.min_per_move, "min", "[ASS]", True),
        (f"Rent band low ({row['zone']})", lo, "CHF/m2/year", "[CST 3]", False),
        (f"Rent band high ({row['zone']})", hi, "CHF/m2/year", "[CST 3]", False),
        ("Cold storage minimum", COLD_STORAGE_MIN, "CHF/m2/year", "[CST 3]", False),
        ("Area per EUP per day", p.m2_per_eup_day, "m2", "[ASS]", False),
        ("Area per vehicle", p.m2_per_vehicle, "m2", "[ASS]", False),
        ("Charger per e-vehicle", p.charger_chf_year, "CHF/year", "[ASS]", False),
        ("Operating days", cfg["days_per_year"], "days/year", "[ASS] Mon-Sat", False),
        ("Temperature-controlled vehicle", SURCHARGES["chilled"], "of vehicle cost", "[CST 1] GDP: all vehicles", False),
        ("Congestion surcharge", SURCHARGES["congestion"], "of freight", "[CST 1]", False),
        ("Diesel surcharge", SURCHARGES["fuel_diesel"], "of freight", "[CST 1]", False),
        ("Vehicle preparation", p.vehicle_prep_h, "h per tour", "[ASS]", False),
        ("Driver share of hourly rate", DRIVER_SHARE_OF_HOURLY, "share", "[ASS]", False),
        ("Hub minimum crew", p.hub_min_crew, "persons", "[ASS] always present when open", True),
        ("Morning hub opening", p.morning_ops_h[1] - p.morning_ops_h[0], "h", "[ASS] 03:00-08:00", False),
        ("of which night hours", max(0.0, min(p.morning_ops_h[1], NIGHT_END_H) - p.morning_ops_h[0]), "h",
         "[ASS] until 06:00", False),
    ]
    ws.append(["Input", "Value", "Unit", "Source (yellow = change me)"])
    for c in ws[1]:
        c.font = BOLD
    ref = {}
    for i, (name, val, unit, src, edit) in enumerate(inputs, start=2):
        ws.append([name, val, unit, src])
        ref[name] = f"Inputs!B{i}"
        if edit:
            ws.cell(i, 2).fill = YELLOW
    hrow = len(inputs) + 3
    ws.cell(hrow, 1, "Handling range A, non-personnel (CHF/EUP)").font = BOLD
    ws.cell(hrow, 2, "low").font = BOLD
    ws.cell(hrow, 3, "high").font = BOLD
    a_rows = []
    for k, (a_lo, a_hi) in HANDLING_A.items():
        if k in ("personnel", "building"):
            continue
        hrow += 1
        ws.cell(hrow, 1, k)
        ws.cell(hrow, 2, a_lo)
        ws.cell(hrow, 3, a_hi)
        ws.cell(hrow, 4, "[CST 4]")
        a_rows.append(hrow)
    ws.column_dimensions["A"].width = 40
    ws.column_dimensions["D"].width = 34

    R = wb.create_sheet("Routes")
    R.append(["Chain", "Vehicle", "km", "Tour hours", "Night hours", "CHF/km", "CHF/h", "Diesel", "Electric",
              "EUP", "Freight CHF (formula)"])
    for c in R[1]:
        c.font = BOLD
    rng = {}
    n = 2
    for name, ch in (("truck", r), ("hub", h)):
        first = n
        for rt in ch["routes"]:
            v = VEHICLES[rt["vehicle"]]
            start_h = rt["start_s"] / 3600 - p.vehicle_prep_h
            night_h = max(0.0, min(NIGHT_END_H, start_h + rt["span_h"] + p.vehicle_prep_h) - max(0.0, start_h))
            R.append([name, rt["vehicle"], round(rt["km"], 6), round(rt["span_h"], 6), round(night_h, 6), v["c_km"],
                      v["c_h"], int(v["diesel"]), int(not v["diesel"]), rt["eup"]])
            R.cell(n, 11, f"=(F{n}*C{n}+G{n}*(D{n}+{ref['Vehicle preparation']})"
                          f"+{ref['Night supplement on wage']}*{ref['Driver share of hourly rate']}*G{n}*E{n})"
                          f"*(1+{ref['Temperature-controlled vehicle']})"
                          f"*(1+{ref['Congestion surcharge']}+{ref['Diesel surcharge']}*H{n})")
            n += 1
        rng[name] = (first, n - 1)
    R.column_dimensions["B"].width = 18

    C = wb.create_sheet("Cost", 0)
    (t0, t1), (u0, u1) = rng["truck"], rng["hub"]
    I = ref
    rent_lo, rent_hi = f"Rent band low ({row['zone']})", f"Rent band high ({row['zone']})"
    other = "+".join(f"(Inputs!B{k}+{I['Handling cost level (range A)']}*(Inputs!C{k}-Inputs!B{k}))" for k in a_rows)
    lines = [
        ("Hub staff cost", f"={I['Hub staff gross wage']}*(1+{I['Employer social contributions']})/{I['Paid hours per year']}", "CHF/h"),
        ("Handling, non-personnel per move", f"={other}", "CHF/EUP"),
        ("Chilled handling factor", f"=1+{I['Temperature-controlled vehicle']}*{I['Chilled share 2-8 °C']}", ""),
        ("EUP per day (CST)", f"=SUM(Routes!J{u0}:J{u1})", "EUP"),
        ("Vehicles at the hub", f"={u1 - u0 + 1}", ""),
        ("Electric vehicles at the hub", f"=SUM(Routes!I{u0}:I{u1})", ""),
        ("Hub rent", f"={I[rent_lo]}+{I['Rent level within zone band']}*({I[rent_hi]}-{I[rent_lo]})", "CHF/m2/year"),
        ("Cold room extra", f"={I['Chilled share 2-8 °C']}*MAX(0,{I['Cold storage minimum']}-B8)", "CHF/m2/year"),
        ("Hub area", f"=B5*{I['Area per EUP per day']}+B6*{I['Area per vehicle']}", "m2"),
        ("", None, ""),
        ("Direct truck", f"=SUM(Routes!K{t0}:K{t1})/SUM(Routes!J{t0}:J{t1})", "CHF/EUP"),
        ("CST last mile", f"=SUM(Routes!K{u0}:K{u1})/B5", "CHF/EUP"),
        ("CST hub handling", f"=((B2*{I['Unloading a CST container']}/60*(1+{I['Night supplement on wage']}*{I['Hub night share']})+B3)"
                             f"+(B2*{I['One pallet move']}/60*(1+{I['Night supplement on wage']}*{I['Hub night share']})+B3))*B4", "CHF/EUP"),
        ("CST hub space", f"=(B10*(B8+B9)+B7*{I['Charger per e-vehicle']})/(B5*{I['Operating days']})", "CHF/EUP"),
        ("CST cool boxes", f"={I['Chilled share 2-8 °C']}*{I['Cool box per chilled EUP (CST only)']}", "CHF/EUP"),
        ("CST minimum crew (extra over handling minutes)",
         f"=MAX(0,{I['Hub minimum crew']}*B2*({I['Morning hub opening']}+{I['Night supplement on wage']}*{I['of which night hours']})"
         f"-B5*({I['Unloading a CST container']}+{I['One pallet move']})/60*B2*(1+{I['Night supplement on wage']}*{I['Hub night share']}))/B5",
         "CHF/EUP"),
        ("MAX FUNICULAR PRICE (truck minus CST chain)", "=B12-B13-B14-B15-B16-B17", "CHF/EUP"),
        ("", None, ""),
        ("Funicular price charged", f"={I['Funicular price charged by CST']}", "CHF/EUP"),
        ("CST chain total", "=B13+B14+B15+B16+B17+B20", "CHF/EUP"),
        ("Saving vs truck", "=B12-B21", "CHF/EUP"),
        ("Saving per year", f"=B22*B5*{I['Operating days']}", "CHF/year"),
    ]
    C.append(["CST pharmacy chain vs direct truck: default case, COST basis", None, None])
    C["A1"].font = Font(bold=True, size=13)
    for i, (label, f, unit) in enumerate(lines, start=2):
        C.cell(i, 1, label)
        if f:
            C.cell(i, 2, f)
            C.cell(i, 2).number_format = "0.00"
        C.cell(i, 3, unit)
    C["A18"].font = BOLD
    C["B18"].font = BOLD
    C.cell(len(lines) + 3, 1, f"Routes are the engine's VRP solution for: {res['stops']} pharmacies, "
                              f"{state['eup_per_stop']} EUP each, {state['road_km']:.0f} km, hub {row['name'] or row['id']}. "
                              "Changing volume or distance needs new routes: use the demo.")
    C.column_dimensions["A"].width = 46
    C.column_dimensions["B"].width = 14
    wb.save(out)
    return out, res


# ------------------------------------------------------------------ minimal evaluator for the tests
def evaluate(path, sheet, cell):
    from openpyxl import load_workbook
    wb = load_workbook(path)
    memo = {}

    def val(sh, c):
        key = (sh, c)
        if key not in memo:
            v = wb[sh][c].value
            memo[key] = run(sh, v[1:]) if isinstance(v, str) and v.startswith("=") else v
        return memo[key]

    def rng(sh, a, b):
        ca, ra = re.match(r"([A-Z]+)(\d+)", a).groups()
        cb, rb = re.match(r"([A-Z]+)(\d+)", b).groups()
        assert ca == cb
        return [val(sh, f"{ca}{k}") for k in range(int(ra), int(rb) + 1)]

    def run(sh, f):
        f = re.sub(r"(?:(\w+)!)?([A-Z]+\d+):([A-Z]+\d+)",
                   lambda m: f"rng({(m.group(1) or sh)!r},{m.group(2)!r},{m.group(3)!r})", f)
        f = re.sub(r"(?<![\w'])(?:(\w+)!)?([A-Z]{1,2}\d+)(?![\w'])",
                   lambda m: f"val({(m.group(1) or sh)!r},{m.group(2)!r})", f)
        f = f.replace("SUM(", "_sum(").replace("MAX(", "max(")
        return eval(f, {"rng": rng, "val": val, "_sum": lambda *a: sum(sum(x) if isinstance(x, list) else x for x in a),
                        "max": max, "__builtins__": {}})

    return val(sheet, cell)


if __name__ == "__main__":
    out, res = build()
    print(f"{out}: max funicular price {evaluate(out, 'Cost', 'B18'):.2f} (engine {res['max_main_haul_eup']:.2f})")
