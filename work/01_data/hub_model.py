"""Hub-side cost and time model for the CST case (thread B).

Scope: everything that happens between the freight-funicular terminal in the city and the moment a
pallet sits on a last-mile vehicle (handling, hub space, hub fixed costs, hub staff).
EXCLUDED: main haul (funicular) and the last-mile vehicle itself.

Tags used everywhere: [CST] data pack value, [CALC] derived, [ASSUMPTION] our labelled default.

Run `python hub_model.py` to (re)write params_hub.json and print the tables used in README_hub.md.
Import `hub_chain_cost_per_pallet`, `funicular_transit`, `dock_capacity_check` in other models.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent

# ---------------------------------------------------------------------------------------------
# 1. CST data (copied cell by cell from the EN data pack; DE version is numerically identical)
# ---------------------------------------------------------------------------------------------
RENT = {  # 3_Hub_Space B5:C8, CHF per m2 and year, excl. VAT [CST]
    "periphery": (70, 110),
    "city_edge": (110, 150),
    "inner_city": (150, 260),
    "cold_storage_min": (200, None),
}
NEWBUILD = {  # 3_Hub_Space rows 23-31 [CST], +-25 %, excl. land, logistics equipment, VAT
    "rural": {"investment": 89_500_000, "gf_m2": 30_281, "complementary_invest": 20_450_000, "complementary_nfa_m2": 5_890},
    "city": {"investment": 80_280_000, "gf_m2": 25_940, "complementary_invest": 35_760_000, "complementary_nfa_m2": 10_300},
    "life_years": 40,
    "interest": 0.04,
}
HANDLING_A = {  # 4_Handling A6:D14, CHF per EUP handled, (low, high, group) [CST]
    "personnel": (1.5, 2.5, "direct"),
    "equipment": (0.3, 0.8, "direct"),
    "energy": (0.1, 0.3, "direct"),
    "consumables": (0.05, 0.2, "direct"),
    "building_rent": (0.8, 2.0, "indirect"),
    "it": (0.5, 1.5, "indirect"),
    "administration": (0.4, 1.0, "indirect"),
    "safety_insurance": (0.2, 0.5, "indirect"),
    "disruption_reserve": (0.2, 0.5, "indirect"),
}
MARKET = {  # [CST] market prices incl. margin
    "pallet_movement": 7.0,             # 4_Handling B24, Citytrans 04/2025, per EUP and movement
    "goods_receipt_per_line": (1.5, 2.5),  # 4_Handling B26, Fulfillment Service Oberbipp
    "picking_first": 1.5,               # 4_Handling B27
    "picking_additional": 0.5,          # 4_Handling B27
    "staff_per_h": 94.0,                # 8_Staff_Emissions B10, Citytrans
    "off_hours_surcharge": 0.5,         # 1_Road_Baseline B28, % of hourly rate (vehicle + staff hours)
    "chilled_vehicle_surcharge": 0.2,   # 1_Road_Baseline B29 / 4_Handling E29
}
STAFF = {"gross_wage": 58_300, "social": 0.19, "paid_hours": 1_900}  # 8_Staff_Emissions B6:B8 [CST]
SYSTEM = {  # 5_System [CST]
    "eup_per_container": 1, "cycle_s": 2, "containers_per_h_dir": 1_800, "containers_per_day_system": 60_000,
    "roll_per_container": 2, "speed_m_s": 10, "ref_distance_km": 50,
}
TIME_REF_MIN_PER_1000KG = 5  # 4_Handling A30, Swiss Post Cargo [CST]


# ---------------------------------------------------------------------------------------------
# 2. Formula cells (computed, [CALC])
# ---------------------------------------------------------------------------------------------
def handling_sums():
    out = {}
    for lvl, i in (("low", 0), ("high", 1)):
        d = sum(v[i] for v in HANDLING_A.values() if v[2] == "direct")
        ind = sum(v[i] for v in HANDLING_A.values() if v[2] == "indirect")
        out[lvl] = {"direct": d, "indirect": ind, "full": d + ind,
                    "full_excl_building": d + ind - HANDLING_A["building_rent"][i]}
    out["mid"] = {k: (out["low"][k] + out["high"][k]) / 2 for k in out["low"]}
    for lvl in out:
        out[lvl] = {k: round(v, 4) for k, v in out[lvl].items()}
    return out


def component(name, level):
    lo, hi, _ = HANDLING_A[name]
    return {"low": lo, "high": hi, "mid": (lo + hi) / 2}[level]


def annuity(i, n):
    return i / (1 - (1 + i) ** (-n))


STAFF_COST_H = STAFF["gross_wage"] * (1 + STAFF["social"]) / STAFF["paid_hours"]  # 36.515 [CALC]
HS = handling_sums()


def newbuild_calc():
    af = annuity(NEWBUILD["interest"], NEWBUILD["life_years"])
    res = {"annuity_factor": af}
    for k in ("rural", "city"):
        h = NEWBUILD[k]
        inv_m2 = h["investment"] / h["gf_m2"]
        cap = inv_m2 * af
        compl_inv_nfa = h["complementary_invest"] / h["complementary_nfa_m2"]
        res[k] = {
            "investment_per_m2_gf": inv_m2,
            "share_complementary": h["complementary_invest"] / h["investment"],
            "capital_cost_per_m2_gf_year": cap,
            "capital_cost_range_pm25pct": (cap * 0.75, cap * 1.25),
            "complementary_invest_per_m2_nfa": compl_inv_nfa,
            "complementary_break_even_rent_per_m2_nfa_year": compl_inv_nfa * af,
            "logistics_investment": h["investment"] - h["complementary_invest"],
        }
    return res


# ---------------------------------------------------------------------------------------------
# 3. Bases and default assumptions
# ---------------------------------------------------------------------------------------------
# Market price of one movement minus the building share it contains (scaled by implied markup).
_MARKUP_MID = MARKET["pallet_movement"] / HS["mid"]["full"] - 1
MARKET_MOVE_EXCL_BUILDING = MARKET["pallet_movement"] - component("building_rent", "mid") * (1 + _MARKUP_MID)

ASSUMPTIONS = {
    # name: (low, base, high, unit, reasoning)
    "unload_container_min": (1.0, 2.0, 4.0, "min per CST container",
        "Low: automated discharge onto roller conveyor/lift, worker only checks. Base: electric pallet truck pulls EUP "
        "out of container at terminal level ~ Swiss Post 5 min/1000 kg x ~400 kg avg EUP = 2 min. High: manual, goods lift, "
        "2 roll containers handled separately."),
    "unload_container_cost_factor": (0.5, 1.0, 1.25, "x one pallet movement rate",
        "Unloading the CST container is its own handling step (handbook rule 5). Base: priced like one pallet movement "
        "(same work content). Low: automated terminal discharge. High: lift + roll containers."),
    "chilled_handling_surcharge": (0.10, 0.20, 0.35, "% on handling of chilled EUP",
        "Analogy with Citytrans chilled vehicles +20 % [CST ref]. Covers cold-zone PPE, faster handling, temperature logging. "
        "Cold FLOOR space is priced separately at >= CHF 200/m2 [CST]."),
    "handling_min_per_movement": (1.0, 2.0, 3.0, "min per EUP movement (productive)",
        "Swiss Post Cargo 5 min/1000 kg [CST] at 200-600 kg/EUP; section A personnel 1.5-2.5 CHF at 36.5 CHF/h = 2.5-4.1 paid "
        "min, i.e. 2 productive min at ~70 % utilisation."),
    "staff_utilisation": (0.85, 0.70, 0.55, "productive share of paid time", "Waves before 07:00 cause idle time; low=best case."),
    "m2_per_daily_eup": (1.0, 2.0, 3.5, "m2 per EUP of daily throughput",
        "EUP footprint 0.96 m2 x aisle/lane factor ~2 for single-wave staging (all pallets of the morning wave on the floor at "
        "once) incl. empties/returns. Low: several waves or double-stacked roll cages. High: chilled zoning + 1 day buffer."),
    "fixed_m2": (80, 150, 300, "m2 per hub",
        "Office/dispatch, social room, pallet-truck charging, waste. Fleet parking/charging NOT included (see fleet_m2)."),
    "fleet_m2_per_evan": (20, 30, 40, "m2 per e-van parked + charging", "Van 6 x 2.2 m + manoeuvring; can sit outside at yard rate."),
    "fleet_m2_per_cargobike": (3, 4, 6, "m2 per e-cargo bike", "Bike + container + charger."),
    "dock_eup_per_h": (40, 30, 20, "EUP per hour per loading point",
        "One worker with electric pallet truck, 2 min/EUP productive, minus vehicle changeover. Docks needed = ceil(peak EUP/h / this)."),
    "dock_invest_chf": (15_000, 30_000, 50_000, "CHF per dock (leveller + door + bumper) or ground-level bay",
        "Swiss industry price range; ground-level bays for vans/bikes at low end. 15 y, 4 %."),
    "pallet_truck_invest_chf": (6_000, 10_000, 15_000, "CHF per electric pallet truck", "1 per 1-2 workers; 8 y, 4 %. Already in section A 'equipment'!"),
    "charger_invest_chf_evan": (3_000, 6_000, 40_000, "CHF per charge point", "AC 11-22 kW wallbox (base) up to shared DC 50 kW (high); 10 y, 4 %."),
    "charger_invest_chf_bike": (300, 600, 1_000, "CHF per cargo-bike charge slot", "Battery charging lockers; 10 y, 4 %."),
    "operating_days": (250, 300, 360, "days per year", "Base Mon-Sat B2B gastronomy/food; low Mon-Fri; high almost daily."),
    "hub_operating_hours": (5, 8, 16, "h per day", "Base 03:00-11:00 one shift (inbound 02:30-05:00, tours 04:00-07:00 + mid-morning wave). "
        "High = two shifts. Night work 23-06 for staff is legal with permit; drivers >3.5 t not 22-05."),
    "transfer_funicular_to_hub_min": (2, 5, 15, "min per container",
        "Terminal at grade with conveyor (2) / goods lift from underground terminal incl. queue (5) / lift bottleneck at peak (15)."),
    "night_supplement_cost_basis": (0.10, 0.10, 0.25, "% on staff hours 23-06",
        "Swiss ArG: regular night work 10 % time compensation; temporary night work 25 % wage supplement. Market basis uses Citytrans +50 % off-hours [CST]."),
}


def A(name, level="base"):
    lo, base, hi = ASSUMPTIONS[name][:3]
    return {"low": lo, "base": base, "mid": base, "high": hi}[level]


def infra_annual(n_docks=0, n_pallet_trucks=0, n_evan_chargers=0, n_bike_chargers=0, level="base", interest=0.04):
    """Annualised hub infrastructure NOT contained in rent [ASSUMPTION]. Return CHF/year and breakdown."""
    parts = {
        "docks": n_docks * A("dock_invest_chf", level) * annuity(interest, 15),
        "pallet_trucks": n_pallet_trucks * A("pallet_truck_invest_chf", level) * annuity(interest, 8),
        "evan_chargers": n_evan_chargers * A("charger_invest_chf_evan", level) * annuity(interest, 10),
        "bike_chargers": n_bike_chargers * A("charger_invest_chf_bike", level) * annuity(interest, 10),
    }
    return sum(parts.values()), parts


def hub_m2(daily_volume, level="base"):
    return A("fixed_m2", level) + A("m2_per_daily_eup", level) * daily_volume


# ---------------------------------------------------------------------------------------------
# 4. Main function
# ---------------------------------------------------------------------------------------------
STEP_TYPES = ("unload_container", "movement", "crossdock", "goods_receipt_line", "pick_first", "pick_additional")
CHAINS = {  # standard step lists per scenario (per EUP)
    "S0_portal_crossdock": ["unload_container", "movement"],          # container -> lane -> vehicle (2 steps)
    "S1_hub_crossdock": ["unload_container", "movement"],             # sort straight to tour lane, load vehicle
    "S1_hub_with_buffer": ["unload_container", "movement", "movement"],  # put-away + retrieve/load (3 steps)
    "S1_hub_with_picking": ["unload_container", "movement", "goods_receipt_line", "pick_first", "movement"],
}


def _movement_rate(basis, level, space_counted):
    """CHF per pallet movement on the chosen basis."""
    if basis == "market":
        return MARKET_MOVE_EXCL_BUILDING if space_counted else MARKET["pallet_movement"]
    key = "full_excl_building" if space_counted else "full"
    return HS[level][key]


def hub_chain_cost_per_pallet(
    steps=("unload_container", "movement"),
    basis="cost",                  # "cost" (full cost, section A) or "market" (Citytrans prices incl. margin)
    level="mid",                   # low / mid / high of the section A range and of the assumptions
    space_cost_per_m2=130.0,       # CHF/m2/yr; city edge mid 130, inner city mid 205 [CST range]
    m2=None,                       # hub floor area; None -> fixed_m2 + m2_per_daily_eup * daily_volume
    daily_volume=300.0,            # EUP/day through the hub
    operating_days=300,
    staff=None,                    # None -> personnel from per-EUP rates. Else number of hub workers on shift
    shift_hours=8.0,               #   (bottom-up personnel: staff*shift_hours*rate; replaces per-EUP personnel)
    night_share=0.0,               # share of staff hours in 23-06 (only used with staff=...)
    chilled_share=0.0,             # share of EUP that are chilled
    chilled_surcharge=None,        # default ASSUMPTION 20 %
    cold_rent=None,                # default max(200, 1.3*rent)
    extra_fixed_annual=0.0,        # e.g. infra_annual(...)[0], fleet parking, hub manager
    count_space=True,              # False -> building is taken from the handling rate instead of m2*rent
    picks_additional=0,            # items per EUP beyond the first if pick steps used
    order_lines_per_eup=1,
):
    """CHF per EUP for the hub part of the CST chain, excl. main haul and last-mile vehicle.

    Returns dict(total=..., breakdown={...}, notes=[...]).
    """
    lvl_a = "base" if level == "mid" else level
    notes = []
    if level not in ("low", "mid", "high"):
        raise ValueError("level must be low/mid/high")
    if chilled_surcharge is None:
        chilled_surcharge = A("chilled_handling_surcharge", lvl_a)
    move = _movement_rate(basis, level, count_space)
    staff_rate = MARKET["staff_per_h"] if basis == "market" else STAFF_COST_H
    personnel_in_move = 0.0 if basis == "market" else component("personnel", level)
    if basis == "market" and staff is not None:
        # Citytrans movement price includes labour; we approximate its labour share by the cost-basis share x markup
        personnel_in_move = component("personnel", level) * (1 + _MARKUP_MID)

    bd = {"handling": 0.0, "goods_receipt_picking": 0.0}
    n_moves = 0.0
    for s in steps:
        if s == "movement":
            bd["handling"] += move; n_moves += 1
        elif s == "crossdock":
            bd["handling"] += 2 * move; n_moves += 2
        elif s == "unload_container":
            f = A("unload_container_cost_factor", lvl_a)
            bd["handling"] += f * move; n_moves += f
        elif s == "goods_receipt_line":
            lo, hi = MARKET["goods_receipt_per_line"]
            p = {"low": lo, "mid": (lo + hi) / 2, "high": hi}[level] * order_lines_per_eup
            bd["goods_receipt_picking"] += p if basis == "market" else p / (1 + _MARKUP_MID)
        elif s == "pick_first":
            p = MARKET["picking_first"] + MARKET["picking_additional"] * picks_additional
            bd["goods_receipt_picking"] += p if basis == "market" else p / (1 + _MARKUP_MID)
        else:
            raise ValueError(f"unknown step {s}; allowed {STEP_TYPES}")
    if basis == "cost" and any(s in steps for s in ("goods_receipt_line", "pick_first")):
        notes.append("Goods receipt/picking only exist as market prices; converted to cost with the implied handling markup "
                     f"({_MARKUP_MID:.1%}) [ASSUMPTION].")

    # bottom-up staff replaces the personnel component in the per-movement rate
    bd["staff_bottom_up"] = 0.0
    if staff is not None:
        bd["handling"] -= personnel_in_move * n_moves
        night_sup = MARKET["off_hours_surcharge"] if basis == "market" else A("night_supplement_cost_basis", lvl_a)
        day_cost = staff * shift_hours * staff_rate * (1 + night_share * night_sup)
        bd["staff_bottom_up"] = day_cost / daily_volume
        notes.append(f"Personnel from {staff} staff x {shift_hours} h x CHF {staff_rate:.2f}/h; removed "
                     f"{personnel_in_move:.2f} CHF/movement personnel from the rate to avoid double counting.")

    bd["chilled_handling"] = chilled_share * chilled_surcharge * (bd["handling"] + bd["staff_bottom_up"])

    # space
    bd["space"] = 0.0
    if count_space:
        area = hub_m2(daily_volume, lvl_a) if m2 is None else m2
        if cold_rent is None:
            cold_rent = max(RENT["cold_storage_min"][0], 1.3 * space_cost_per_m2)
        rent_blend = (1 - chilled_share) * space_cost_per_m2 + chilled_share * cold_rent
        bd["space"] = area * rent_blend / (daily_volume * operating_days)
        notes.append(f"Space: {area:.0f} m2 at blended CHF {rent_blend:.0f}/m2/yr; handling rate excludes building.")
    else:
        notes.append("Space not counted separately: building/rent share is inside the handling rate.")

    bd["fixed_extra"] = extra_fixed_annual / (daily_volume * operating_days)
    total = sum(bd.values())
    return {"total": round(total, 3), "breakdown": {k: round(v, 3) for k, v in bd.items()}, "notes": notes,
            "inputs": {"basis": basis, "level": level, "steps": list(steps), "daily_volume": daily_volume,
                       "space_cost_per_m2": space_cost_per_m2, "operating_days": operating_days,
                       "chilled_share": chilled_share}}


# ---------------------------------------------------------------------------------------------
# 5. Time / capacity helpers
# ---------------------------------------------------------------------------------------------
def funicular_transit(distance_km=50.0, speed_m_s=SYSTEM["speed_m_s"], transfer_min=None, unload_min=None,
                      wait_for_tour_min=0.0, level="base"):
    """Lead-time pieces for one EUP from leaving the consolidation hub to being ready on the last-mile vehicle."""
    transit = distance_km * 1000 / speed_m_s / 60
    transfer = A("transfer_funicular_to_hub_min", level) if transfer_min is None else transfer_min
    unload = A("unload_container_min", level) if unload_min is None else unload_min
    load = A("handling_min_per_movement", level)
    return {"transit_min": round(transit, 2), "transfer_min": transfer, "unload_min": unload,
            "wait_for_tour_min": wait_for_tour_min, "load_vehicle_min": load,
            "total_min": round(transit + transfer + unload + wait_for_tour_min + load, 2)}


def dock_capacity_check(eup_per_h, docks=1, min_per_eup=None, workers_per_dock=1, utilisation=None, level="base"):
    """Can `docks` terminal unloading points handle `eup_per_h`? Also checks the funicular line limit."""
    m = A("unload_container_min", level) if min_per_eup is None else min_per_eup
    u = A("staff_utilisation", level) if utilisation is None else utilisation
    cap_per_dock = 60 / m * workers_per_dock * u
    cap = cap_per_dock * docks
    line_max = SYSTEM["containers_per_h_dir"] * SYSTEM["eup_per_container"]
    return {"capacity_eup_per_h": round(cap, 1), "per_dock": round(cap_per_dock, 1), "demand": eup_per_h,
            "ok": eup_per_h <= cap and eup_per_h <= line_max,
            "docks_needed": math.ceil(eup_per_h / cap_per_dock),
            "funicular_line_max_eup_per_h": line_max, "line_ok": eup_per_h <= line_max,
            "utilisation_of_docks": round(eup_per_h / cap, 3) if cap else None}


# ---------------------------------------------------------------------------------------------
# 6. Build params_hub.json and print tables
# ---------------------------------------------------------------------------------------------
def build_params():
    nb = newbuild_calc()
    T = lambda v, unit, tag, src="", note="": {"value": v, "unit": unit, "tag": tag, "source": src, "note": note}
    p = {
        "_meta": {"scope": "Hub side of CST data pack: 3_Hub_Space, 4_Handling, 5_System, 6_Hub_and_Area, 7_Volumes, 8_Staff_Emissions A",
                  "currency": "CHF excl. VAT", "unit_ref": "EUP 1200x800",
                  "en_de_check": "All numbers, formulas and notes in DE are identical to EN (cell-by-cell comparison, no hidden rows/cols/comments). "
                                 "Only label difference: DE names the rural reference hub just 'Land'.",
                  "generated_by": "hub_model.py"},
        "hub_space": {
            "rent_periphery": T(list(RENT["periphery"]), "CHF/m2/yr low-high", "[CST]", "3_Hub_Space B5:C5 (JLL 2026)"),
            "rent_city_edge": T(list(RENT["city_edge"]), "CHF/m2/yr low-high", "[CST]", "3_Hub_Space B6:C6"),
            "rent_inner_city": T(list(RENT["inner_city"]), "CHF/m2/yr low-high", "[CST]", "3_Hub_Space B7:C7"),
            "rent_cold_storage_min": T(200, "CHF/m2/yr (minimum, any location)", "[CST]", "3_Hub_Space B8", "upper bound n/a"),
            "rent_mid": T({"periphery": 90, "city_edge": 130, "inner_city": 205}, "CHF/m2/yr", "[CALC]", "midpoints"),
            "rent_recommended_zurich": T({"city_edge": 140, "inner_city": 230}, "CHF/m2/yr", "[ASSUMPTION]", "",
                                         "Zurich is among Europe's most expensive logistics markets (3_Hub_Space D7) -> upper half of ranges"),
            "note_double_counting": T(None, "", "[CST]", "3_Hub_Space A18 / 4_Handling A20",
                                      "Handling rates include equipment, energy, IT, building. If space is counted here use 'full cost excl. building'."),
        },
        "newbuild": {
            k: {
                "investment": T(NEWBUILD[k]["investment"], "CHF", "[CST]", "3_Hub_Space row 23", "+-25 %, excl. land, logistics equipment, VAT"),
                "gf_m2": T(NEWBUILD[k]["gf_m2"], "m2 GF", "[CST]", "row 24"),
                "complementary_invest": T(NEWBUILD[k]["complementary_invest"], "CHF", "[CST]", "row 26"),
                "complementary_nfa_m2": T(NEWBUILD[k]["complementary_nfa_m2"], "m2 NFA", "[CST]", "row 27"),
                "investment_per_m2_gf": T(round(nb[k]["investment_per_m2_gf"], 2), "CHF/m2 GF", "[CALC]", "=Investment/GF (row 25)"),
                "share_complementary": T(round(nb[k]["share_complementary"], 4), "share of investment", "[CALC]", "row 28"),
                "capital_cost_per_m2_gf_year": T(round(nb[k]["capital_cost_per_m2_gf_year"], 2), "CHF/m2 GF/yr", "[CALC]", "row 33"),
                "capital_cost_range_pm25pct": T([round(x, 1) for x in nb[k]["capital_cost_range_pm25pct"]], "CHF/m2 GF/yr", "[CALC]"),
                "complementary_invest_per_m2_nfa": T(round(nb[k]["complementary_invest_per_m2_nfa"], 1), "CHF/m2 NFA", "[CALC]"),
                "complementary_break_even_rent": T(round(nb[k]["complementary_break_even_rent_per_m2_nfa_year"], 1), "CHF/m2 NFA/yr", "[CALC]",
                                                   "", "rent needed to cover capital cost of the complementary part"),
            } for k in ("rural", "city")
        },
        "newbuild_common": {
            "life_years": T(40, "years", "[CST]", "3_Hub_Space B30 (CST assumption)"),
            "interest": T(0.04, "per year", "[CST]", "3_Hub_Space B31 (CST assumption)"),
            "annuity_factor": T(round(nb["annuity_factor"], 6), "per year", "[CALC]", "=i/(1-(1+i)^-n)"),
        },
        "handling_full_cost_components": {k: T([v[0], v[1]], "CHF/EUP low-high", "[CST]", "4_Handling A6:C14", f"group={v[2]}")
                                          for k, v in HANDLING_A.items()},
        "handling_full_cost_sums": T(HS, "CHF per EUP handled (interpreted: per movement)", "[CALC]", "4_Handling rows 15-18; mid = average"),
        "handling_market": {
            "pallet_movement": T(7.0, "CHF/EUP/movement", "[CST]", "4_Handling B24 Citytrans 04/2025", "market price incl. margin"),
            "crossdock": T(14.0, "CHF/EUP (in+out)", "[CALC]", "4_Handling B25 = 2*B24"),
            "goods_receipt": T([1.5, 2.5], "CHF/order line", "[CST]", "4_Handling B26 Fulfillment Service", "text cell '1.50-2.50'"),
            "piece_picking": T({"first": 1.5, "each_additional": 0.5}, "CHF/item", "[CST]", "4_Handling B27", "text cell '1.50 + 0.50'"),
            "unload_cst_container": T(None, "CHF/container", "[CST: not available]", "4_Handling B28", "own assumption required"),
            "chilled_handling": T(None, "CHF/EUP", "[CST: not available]", "4_Handling B29", "reference chilled vehicles +20 %"),
            "pallet_movement_excl_building": T(round(MARKET_MOVE_EXCL_BUILDING, 3), "CHF/EUP/movement", "[CALC]", "",
                                               "7 minus mid building share 1.40 scaled by implied markup"),
            "time_reference": T(5, "min per 1000 kg loading or unloading", "[CST]", "4_Handling A30 Swiss Post Cargo 07/2026"),
        },
        "system": {
            "eup_per_container": T(1, "EUP", "[CST]", "5_System B5"), "roll_per_container": T(2, "roll containers", "[CST]", "B9/B12"),
            "cycle_s": T(2, "s", "[CST]", "B6"), "containers_per_h_dir": T(1800, "containers/h/direction", "[CST]", "B7"),
            "containers_per_day_system": T(60000, "containers/day whole system", "[CST]", "B8"),
            "eup_per_h_dir": T(1800, "EUP/h/direction", "[CALC]", "B10"), "eup_per_day_system": T(60000, "EUP/day", "[CALC]", "B11"),
            "speed_m_s": T(10, "m/s", "[CST]", "B13"), "speed_km_h": T(36.0, "km/h", "[CALC]", "B14"),
            "transit_min_per_km": T(round(1000 / 10 / 60, 4), "min/km", "[CALC]", "B15"),
            "ref_distance_km": T(50, "km", "[CST]", "B16"),
            "transit_50km_min": T(round(50 * 1000 / 10 / 60, 2), "min", "[CALC]"),
            "single_line_24h_eup": T(1800 * 24, "EUP/day/direction", "[CALC]", "", "60,000/day is system-wide (several lines/directions)"),
        },
        "staff": {
            "gross_wage": T(58300, "CHF/yr (13 salaries)", "[CST]", "8_Staff_Emissions B6 lohncheck Q1 2026"),
            "social": T(0.19, "share of gross", "[CST]", "B7"),
            "paid_hours": T(1900, "h/yr", "[CST]", "B8 planning assumption"),
            "staff_cost_per_h": T(round(STAFF_COST_H, 3), "CHF/h", "[CALC]", "B9 = B6*(1+B7)/B8"),
            "staff_cost_per_productive_h": T(round(STAFF["gross_wage"] * 1.19 / 1650, 2), "CHF/h", "[ASSUMPTION]", "",
                                             "if only ~1650 h/yr are productive (holidays, sickness, training)"),
            "market_rate": T(94, "CHF/h incl. margin", "[CST]", "B10 Citytrans 04/2025"),
            "market_off_hours_surcharge": T(0.5, "% of hourly rate", "[CST]", "1_Road_Baseline B28", "relevant before 07:00"),
        },
        "user_sheets_empty": {
            "6_Hub_and_Area": T(None, "", "[CST: not provided]", "", "City, location, location type, catchment, floor space: all 'Your assumption'"),
            "7_Volumes": T(None, "", "[CST: not provided]", "", "Product group, EUP/day, chilled share, drop size, window, segment: all 'Your assumption'"),
        },
        "assumptions": {k: {"low": v[0], "base": v[1], "high": v[2], "unit": v[3], "tag": "[ASSUMPTION]", "reasoning": v[4]}
                        for k, v in ASSUMPTIONS.items()},
        "bases": basis_comparison(),
    }
    return p


def basis_comparison():
    m = HS["mid"]["full"]
    return {
        "handling_cost_mid_full": m,
        "handling_market": 7.0,
        "implied_markup_handling_vs_mid": round(7 / m - 1, 4),
        "implied_margin_on_price_handling_vs_mid": round(1 - m / 7, 4),
        "implied_markup_vs_low": round(7 / HS["low"]["full"] - 1, 4),
        "implied_markup_vs_high": round(7 / HS["high"]["full"] - 1, 4),
        "staff_cost": round(STAFF_COST_H, 3), "staff_market": 94.0,
        "implied_markup_staff": round(94 / STAFF_COST_H - 1, 4),
        "implied_margin_on_price_staff": round(1 - STAFF_COST_H / 94, 4),
        "recommended": "cost",
        "why": "Road baseline (1_Road_Baseline, 2_Vehicle_Costs) is an ASTAG own-fleet full-cost calculation without margin; "
               "comparing like with like needs full cost on the hub side as well.",
    }


def tables():
    rows = []
    for basis in ("cost", "market"):
        for lvl in ("low", "mid", "high"):
            for rent_name, rent in (("city_edge", 130), ("inner_city", 205)):
                for v in (100, 300, 1000):
                    r = hub_chain_cost_per_pallet(basis=basis, level=lvl, space_cost_per_m2=rent, daily_volume=v)
                    rows.append((basis, lvl, rent_name, v, r["total"], r["breakdown"]["handling"], r["breakdown"]["space"]))
    return rows


if __name__ == "__main__":
    params = build_params()
    (HERE / "params_hub.json").write_text(json.dumps(params, indent=2, ensure_ascii=False))
    print("handling sums", json.dumps(HS, indent=1))
    print("staff CHF/h", round(STAFF_COST_H, 3))
    print("newbuild", json.dumps(newbuild_calc(), indent=1))
    print("bases", basis_comparison())
    print("market move excl building", round(MARKET_MOVE_EXCL_BUILDING, 3))
    print("\nbasis level rent vol total handling space")
    for r in tables():
        print(*r)
    print("\nspace only CHF/EUP (base m2 model, 300 d)")
    for rent in (90, 130, 140, 205, 230, 260):
        print(rent, [round(hub_m2(v) * rent / (v * 300), 2) for v in (20, 50, 100, 300, 1000)])
    print("\nchains (cost mid, city edge 130, 300 EUP/d)")
    for name, st in CHAINS.items():
        print(name, hub_chain_cost_per_pallet(steps=st, daily_volume=300)["total"],
              hub_chain_cost_per_pallet(steps=st, basis="market", daily_volume=300)["total"])
    print("\nchilled 50 %:", hub_chain_cost_per_pallet(chilled_share=0.5, daily_volume=300))
    print("bottom-up staff 4 x 8h, 300 EUP, 50% night:", hub_chain_cost_per_pallet(staff=4, daily_volume=300, night_share=0.5))
    print("bottom-up staff 2 x 5h, 20 EUP:", hub_chain_cost_per_pallet(staff=2, shift_hours=5, daily_volume=20))
    print("transit", funicular_transit(50), funicular_transit(20), funicular_transit(50, level="high"))
    for x in (30, 100, 300, 1800, 2000):
        print("dock", x, dock_capacity_check(x, docks=2))
    print("infra example", infra_annual(n_docks=4, n_pallet_trucks=4, n_evan_chargers=10))
