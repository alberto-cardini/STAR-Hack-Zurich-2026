"""
Road baseline model (direct truck from the consolidation hub to each B2B customer).

Thread A / work/01_data. All numbers are tagged:
  [CST]         = CST data pack (CST_Case_Data_Pack_START_Hack_2026_EN.xlsx)
  [CALC]        = derived here
  [ASSUMPTION]  = own assumption, reasoning given next to it
  [MOBITOOL]    = public mobitool-Faktoren v3.1 (PSI / EnergieSchweiz, 2025-04-08)

Cost basis: the CST vehicle rates are FULL COSTS of an own fleet (ASTAG Selbstkostenrechnung,
no margin). Surcharges and service fees (Swiss Post Cargo, Citytrans) are MARKET PRICES.
Default here = "CST road benchmark as CST tells us to build it": cost of a trip = km x variable
+ h x fixed, plus surcharges (sheet 1_Road_Baseline, A2). Use `margin_pct` to convert the
cost part to a carrier price if your hub chain is on a market-price basis.

Main entry points:
  road_tour(...)               -> full dict (cost components, time line, lead time, CO2)
  road_cost_per_pallet(...)    -> (CHF per EUP, breakdown dict per EUP)
  max_stops_before(...)        -> how many stops fit before a deadline (night ban aware)

Run `python road_model.py` to print the baseline + sensitivity tables and write
baseline_table_road.csv / sensitivity_road.csv next to this file.
"""
from __future__ import annotations

import csv
import math
import os
from dataclasses import dataclass

# --------------------------------------------------------------------------------------
# 1) CST data (sheet 2_Vehicle_Costs == sheet 1_Road_Baseline for the trucks) [CST]
# --------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Vehicle:
    key: str
    label: str
    payload_t: float          # [CST]
    purchase_chf: float       # [CST]
    life_years: float         # [CST]
    km_per_year: float        # [CST]
    hours_per_year: float     # [CST]
    var_chf_km: float         # [CST] variable rate
    fixed_chf_h: float        # [CST] fixed rate, INCLUDES driver
    total_chf_h: float        # [CST] given total per hour
    total_chf_km: float       # [CST] given total per km
    over_3_5t: bool           # [CALC] subject to HGV night/Sunday ban
    electric: bool
    floor_eup: int            # [ASSUMPTION] floor positions, see README_road.md
    ef_kg_km: float           # [MOBITOOL]/[CST] life-cycle kg CO2e per vehicle-km
    ef_energy_kg_km: float    # [MOBITOOL] energy-chain part of ef_kg_km
    kwh_per_100km: float | None = None  # CST (trucks) or mobitool (van) consumption


VEHICLES = {
    # key: Vehicle(...)
    "van_diesel": Vehicle("van_diesel", "Delivery van 3.5 t, diesel", 0.85, 82000, 5, 40000, 2000,
                          0.49, 67.51, 77.25, 3.86, False, False, 4, 0.380, 0.051),
    "van_electric": Vehicle("van_electric", "Delivery van 3.5 t, electric", 0.85, 102000, 5, 40000, 2000,
                            0.48, 69.02, 78.66, 3.93, False, True, 4, 0.181, 0.044, 27.0),
    "truck18_diesel": Vehicle("truck18_diesel", "Truck 18 t, diesel", 8.0, 215000, 10, 52000, 2000,
                              1.36, 90.92, 126.26, 4.86, True, False, 16, 0.989, 0.148),
    "truck18_electric": Vehicle("truck18_electric", "Truck 18 t, electric", 6.8, 385000, 10, 52000, 2000,
                                1.23, 97.68, 129.70, 4.99, True, True, 16, 0.345, 0.143, 150.0),
    "semi40_diesel": Vehicle("semi40_diesel", "Semi-trailer 40 t, diesel", 26.0, 236000, 10, 78000, 2000,
                             1.80, 93.01, 163.15, 4.18, True, False, 33, 1.685, 0.232),
    "semi40_electric": Vehicle("semi40_electric", "Semi-trailer 40 t, electric", 24.0, 456000, 10, 78000, 2000,
                               1.71, 101.62, 168.14, 4.31, True, True, 33, 0.783, 0.241, 250.0),
}
# Aliases so callers can say vehicle="18t", powertrain="diesel"
ALIASES = {"18t": "truck18", "truck18": "truck18", "18 t": "truck18",
           "3.5t": "van", "van": "van", "3.5 t": "van",
           "40t": "semi40", "semi40": "semi40", "40 t": "semi40"}

# Surcharges, sheet 1_Road_Baseline rows 14-29 [CST]
CONGESTION_PCT = 0.0728          # % of freight, all road transport
FUEL_SURCHARGE_PCT = 0.08        # % of freight, diesel only (ASTAG table at CHF 2.40/l)
ADVANCE_NOTICE_CHF = 5.0         # per order
APPOINTMENT_CHF = 5.0            # per order
SLOT_BOOKING_CHF = 20.0          # per order
WINDOW_FEES_CHF = {              # per shipment (= per stop here)
    None: 0.0, "by_08": 80.0, "by_10": 50.0, "by_12": 30.0,
    "fixed_30min": 80.0, "window_2h": 50.0,
}
FLOOR_DELIVERY_CHF_PER_100KG = 20.0   # min CHF 30 per shipment
WAITING_CHF_H = 130.0            # beyond 5 min per 1,000 kg
UNLOAD_ALLOWANCE_MIN_PER_T = 5.0 # included loading/unloading time [CST]
PALLET_EXCHANGE_PCT = 0.04       # % of freight (8 % for new pallets)
DANGEROUS_GOODS_PCT = 0.10       # % of freight, min 21 / max 55 CHF
OFF_HOURS_PCT = 0.50             # % of hourly rate, vehicle + staff hours (night, weekend)
CHILLED_PCT = 0.20               # % of vehicle tariff
NIGHT_BAN = (22.0, 5.0)          # HGV > 3.5 t not allowed on the road 22:00-05:00 [CST]
NIGHT_WORK = (23.0, 6.0)         # 10 % time supplement (as rest time) [CST]
NIGHT_WORK_SUPPLEMENT = 0.10
CST_ELECTRICITY_CHF_KWH = 0.50   # used in CST e-truck variable rate [CST]
EWZ_KG_PER_KWH = 0.017           # ewz Zurich supply mix 2022 [CST]


def fuel_surcharge_from_price(diesel_chf_l: float) -> float:
    """ASTAG national fuel table [CST note E15]: 0 % at CHF 1.64/l, +1 % per CHF 0.09/l,
    bands centred on 1.64 + k*0.09 (8 % from 2.315 to 2.405). [CALC]"""
    k = math.floor((diesel_chf_l - 1.64 + 0.045) / 0.09 + 1e-9)
    return max(0, k) / 100.0


def resolve_vehicle(vehicle: str, powertrain: str | None = None) -> Vehicle:
    if vehicle in VEHICLES:
        return VEHICLES[vehicle]
    base = ALIASES.get(vehicle.lower())
    if base is None or powertrain is None:
        raise KeyError(f"unknown vehicle {vehicle!r}/{powertrain!r}; use one of {list(VEHICLES)}")
    return VEHICLES[f"{base}_{powertrain.lower()}"]


def capacity_eup(v: Vehicle, eup_weight_kg: float = 300.0, chilled: bool = False) -> int:
    """Pallet capacity = min(floor positions, payload/EUP weight). [CALC]
    Chilled box: insulated walls cost about 1 floor position on an 18 t / 40 t [ASSUMPTION]."""
    floor = v.floor_eup - (1 if (chilled and v.over_3_5t) else 0)
    by_weight = int(v.payload_t * 1000 // eup_weight_kg)
    return max(0, min(floor, by_weight))


def _overlap(a0: float, a1: float, w0: float, w1: float) -> float:
    """hours of [a0,a1] (clock hours, may exceed 24) inside the daily window [w0,w1) (wrapping)."""
    total = 0.0
    for day in range(-1, 3):
        if w0 < w1:
            segs = [(w0 + 24 * day, w1 + 24 * day)]
        else:  # wraps midnight
            segs = [(w0 + 24 * day, 24 + w1 + 24 * day)]
        for s0, s1 in segs:
            total += max(0.0, min(a1, s1) - max(a0, s0))
    return total


# --------------------------------------------------------------------------------------
# 2) Tour model
# --------------------------------------------------------------------------------------
DEFAULTS = dict(
    distance_km_one_way=50.0,   # consolidation hub -> city [CST reference ~50 km]
    inter_stop_km=2.5,          # [ASSUMPTION] road km between neighbouring B2B stops in Zurich Kreise 1-12
    linehaul_speed_kmh=55.0,    # [ASSUMPTION] motorway + agglomeration access, off-peak; ~55 min for 50 km
    urban_speed_kmh=18.0,       # [ASSUMPTION] trucks in Zurich city incl. lights; vans use +2 km/h
    hub_dock_min=15.0,          # [ASSUMPTION] dock, papers, securing load at consolidation hub
    stop_fixed_min=10.0,        # [ASSUMPTION] park, tail lift, receipt per stop
    unload_min_per_t=UNLOAD_ALLOWANCE_MIN_PER_T,  # [CST] 5 min / 1,000 kg (tariff allowance used as time)
    waiting_min_per_stop=0.0,   # [ASSUMPTION] extra waiting beyond the allowance
    eup_weight_kg=300.0,        # [ASSUMPTION] mixed food / gastro EUP
)


def max_stops_before(vehicle: str, powertrain: str | None = None, deadline_h: float = 7.0,
                     pallets_per_stop: float = 2, night_ban_exempt: bool = False,
                     earliest_drop_h: float | None = None,
                     **kw) -> tuple[int, float]:
    """Max stops deliverable before `deadline_h` if the vehicle leaves the hub at the earliest
    legal time (05:00 for >3.5 t because of the night ban; vans unrestricted -> 0).
    Returns (stops, earliest_departure_h)."""
    v = resolve_vehicle(vehicle, powertrain)
    p = {**DEFAULTS, **kw}
    dep = NIGHT_BAN[1] if (v.over_3_5t and not night_ban_exempt) else 0.0
    urban = p["urban_speed_kmh"] + (0 if v.over_3_5t else 2.0)
    cf = kw.get("congestion_time_factor", 1.0)
    t = dep + p["distance_km_one_way"] / p["linehaul_speed_kmh"] * cf
    if earliest_drop_h is not None:      # customer not open before this time
        t = max(t, earliest_drop_h)
    stop_h = (p["stop_fixed_min"] + p["waiting_min_per_stop"]
              + p["unload_min_per_t"] * pallets_per_stop * p["eup_weight_kg"] / 1000) / 60
    n = 0
    while True:
        drive = 0 if n == 0 else p["inter_stop_km"] / urban * cf
        if t + drive + stop_h > deadline_h + 1e-9:
            return n, dep
        t += drive + stop_h
        n += 1
        if n > 200:
            return n, dep


def road_tour(vehicle: str = "truck18_diesel", powertrain: str | None = None,
              distance_km_one_way: float | None = None,
              pallets_per_stop: float = 2, stops_per_tour: int | None = None,
              delivery_window: str | None = None,
              congestion_pct: float = CONGESTION_PCT,
              congestion_time_factor: float = 1.0,
              fuel_surcharge: float | None = None, diesel_chf_l: float | None = None,
              off_hours: str | bool = "auto", departure_h: float | None = None,
              deliver_before_h: float | None = None,
              chilled: bool = False,
              advance_notice: bool = False, appointment: bool = False, slot_booking: bool = False,
              pallet_exchange: bool = False,
              night_supplement: bool | None = None, driver_share_of_fixed: float = 0.65,
              margin_pct: float = 0.0,
              kwh_per_100km: float | None = None, electricity_chf_kwh: float = CST_ELECTRICITY_CHF_KWH,
              waiting_charged_at_market: bool = False,
              min_billable_h: float = 0.0,
              electricity_ef: str = "mobitool",
              night_ban_exempt: bool = False,
              earliest_drop_h: float | None = None,
              **kw) -> dict:
    """One direct road tour: consolidation hub -> d km -> stops (round trip) -> hub.

    Cost logic (per tour, CHF):
      base_km   = tour_km x variable rate (e-trucks: adjusted if kwh_per_100km given)
      base_h    = billable_h x fixed rate (fixed rate already includes driver!)
      chilled   = 20 % x (base_km + base_h)                     [Citytrans, "% of vehicle tariff"]
      off_hours = 50 % x fixed rate x hours in off-hours window [Citytrans, "% of hourly rate"]
                  window = 22:00-07:00 [ASSUMPTION: CST note "relevant for deliveries before 07:00"]
      night_sup = 10 % x driver share x fixed x hours 23-06 -- only if off-hours surcharge NOT used
                  (the market off-hours surcharge already pays for night staff; no double count)
      margin    = margin_pct x (all of the above)   (0 = pure cost basis)
      FREIGHT   = sum of the above
      congestion= congestion_pct x FREIGHT          ["% of freight", all vehicles]
      fuel      = fuel_pct x FREIGHT                ["% of freight", diesel only]
      pallet_ex = 4 % x FREIGHT (optional)
      per-stop / per-order fees (time window, notice, slot) added as CHF per stop.
    """
    v = resolve_vehicle(vehicle, powertrain)
    p = {**DEFAULTS, **kw}
    if distance_km_one_way is not None:
        p["distance_km_one_way"] = distance_km_one_way
    d = p["distance_km_one_way"]
    w_eup = p["eup_weight_kg"]
    cap = capacity_eup(v, w_eup, chilled)
    urban = p["urban_speed_kmh"] + (0 if v.over_3_5t else 2.0)   # vans slightly faster [ASSUMPTION]
    cf = congestion_time_factor

    pps = pallets_per_stop
    if pps > cap:
        raise ValueError(f"{pps} EUP per stop exceed capacity {cap} EUP of {v.label}")
    if stops_per_tour is None:
        stops_per_tour = int(cap // pps)
        if deliver_before_h is not None:
            n_max, _ = max_stops_before(v.key, None, deliver_before_h, pps,
                                        night_ban_exempt=night_ban_exempt,
                                        earliest_drop_h=earliest_drop_h,
                                        congestion_time_factor=cf, **{k: p[k] for k in DEFAULTS})
            stops_per_tour = max(1, min(stops_per_tour, n_max))
    n = stops_per_tour
    pallets = n * pps
    if pallets > cap + 1e-9:
        raise ValueError(f"{pallets} EUP on tour exceed capacity {cap} EUP")

    # ---- time line ----
    load_h = (p["hub_dock_min"] + p["unload_min_per_t"] * pallets * w_eup / 1000) / 60
    lh_h = d / p["linehaul_speed_kmh"] * cf
    stop_h = (p["stop_fixed_min"] + p["waiting_min_per_stop"]
              + p["unload_min_per_t"] * pps * w_eup / 1000) / 60
    hop_h = p["inter_stop_km"] / urban * cf
    tour_km = 2 * d + max(0, n - 1) * p["inter_stop_km"]
    drive_h = 2 * lh_h + max(0, n - 1) * hop_h
    tour_h = load_h + drive_h + n * stop_h
    billable_h = max(tour_h, min_billable_h)

    # departure time: if a deadline is set, leave as late as possible but not before night-ban end
    # night_ban_exempt: cantonal/ASTRA exemption permit (e.g. perishable food) [ASSUMPTION, sensitivity]
    earliest_dep = NIGHT_BAN[1] if (v.over_3_5t and not night_ban_exempt) else 0.0
    if departure_h is None:
        if deliver_before_h is not None:
            need = lh_h + n * stop_h + max(0, n - 1) * hop_h
            departure_h = max(earliest_dep, deliver_before_h - need)
            if earliest_drop_h is not None:
                departure_h = max(departure_h, earliest_drop_h - lh_h)
        else:
            departure_h = 8.0   # [ASSUMPTION] normal day tour
    start_load_h = departure_h - load_h
    arrivals = []                # finish time of each stop
    t = departure_h + lh_h
    for i in range(n):
        if i > 0:
            t += hop_h
        t += stop_h
        arrivals.append(t)
    back_h = t + lh_h
    flags = []
    if v.over_3_5t and not night_ban_exempt:
        ban_on_road = _overlap(departure_h, back_h, NIGHT_BAN[0], NIGHT_BAN[1])
        if ban_on_road > 1e-6:
            flags.append(f"NIGHT BAN violated: {ban_on_road:.2f} h on road 22-05 (>3.5 t)")
    if deliver_before_h is not None and arrivals and arrivals[-1] > deliver_before_h + 1e-6:
        flags.append(f"deadline missed: last stop done {arrivals[-1]:.2f} h > {deliver_before_h:.2f} h")

    # ---- costs ----
    var = v.var_chf_km
    if kwh_per_100km is not None and v.electric:
        ref = v.kwh_per_100km if v.kwh_per_100km and v.over_3_5t else None
        if ref:   # CST trucks: 150 / 250 kWh/100 km at CHF 0.50 inside the variable rate
            var = var - ref / 100 * CST_ELECTRICITY_CHF_KWH + kwh_per_100km / 100 * electricity_chf_kwh
    elif v.electric and v.over_3_5t and electricity_chf_kwh != CST_ELECTRICITY_CHF_KWH:
        var = var + v.kwh_per_100km / 100 * (electricity_chf_kwh - CST_ELECTRICITY_CHF_KWH)
    base_km = tour_km * var
    base_h = billable_h * v.fixed_chf_h
    chilled_c = CHILLED_PCT * (base_km + base_h) if chilled else 0.0

    off_h_window = _overlap(start_load_h, start_load_h + billable_h, 22.0, 7.0)
    if off_hours == "auto":
        use_off = off_h_window > 1e-6
    else:
        use_off = bool(off_hours)
        if use_off and off_h_window <= 1e-6:
            off_h_window = billable_h      # forced: whole tour (e.g. weekend)
    off_c = OFF_HOURS_PCT * v.fixed_chf_h * off_h_window if use_off else 0.0
    night_h = _overlap(start_load_h, start_load_h + billable_h, NIGHT_WORK[0], NIGHT_WORK[1])
    if night_supplement is None:
        night_supplement = not use_off
    night_c = (NIGHT_WORK_SUPPLEMENT * driver_share_of_fixed * v.fixed_chf_h * night_h
               if night_supplement else 0.0)
    pre_margin = base_km + base_h + chilled_c + off_c + night_c
    margin_c = margin_pct * pre_margin
    freight = pre_margin + margin_c

    if fuel_surcharge is None:
        fuel_surcharge = 0.0 if v.electric else (
            fuel_surcharge_from_price(diesel_chf_l) if diesel_chf_l is not None else FUEL_SURCHARGE_PCT)
    if v.electric:
        fuel_surcharge = 0.0
    cong_c = congestion_pct * freight
    fuel_c = fuel_surcharge * freight
    pex_c = PALLET_EXCHANGE_PCT * freight if pallet_exchange else 0.0
    per_stop_fee = (WINDOW_FEES_CHF[delivery_window]
                    + (ADVANCE_NOTICE_CHF if advance_notice else 0)
                    + (APPOINTMENT_CHF if appointment else 0)
                    + (SLOT_BOOKING_CHF if slot_booking else 0))
    fees_c = per_stop_fee * n
    wait_c = 0.0
    if waiting_charged_at_market and p["waiting_min_per_stop"] > 0:
        # market price basis: waiting beyond allowance billed at CHF 130/h instead of fixed rate
        wait_c = n * p["waiting_min_per_stop"] / 60 * (WAITING_CHF_H - v.fixed_chf_h)
    total = freight + cong_c + fuel_c + pex_c + fees_c + wait_c

    comps = {
        "distance (km x variable)": base_km,
        "time (h x fixed, incl. driver)": base_h,
        "chilled +20%": chilled_c,
        "off-hours +50% hourly": off_c,
        "night-work 10% supplement": night_c,
        "carrier margin": margin_c,
        "congestion surcharge": cong_c,
        "fuel surcharge": fuel_c,
        "pallet exchange": pex_c,
        "per-stop fees (window/notice/slot)": fees_c,
        "waiting at market rate": wait_c,
    }

    # ---- lead time per pallet (from start of loading at consolidation hub to unloaded at customer)
    per_pallet_lt = [a - start_load_h for a in arrivals]
    lt_avg = sum(per_pallet_lt) / n if n else 0.0

    # ---- emissions ----
    ef = v.ef_kg_km
    if electricity_ef == "ewz" and v.electric:
        kwh = (kwh_per_100km or v.kwh_per_100km or 0) / 100
        ef = v.ef_kg_km - v.ef_energy_kg_km + kwh * EWZ_KG_PER_KWH
    co2_tour = tour_km * ef

    return {
        "vehicle": v.label, "capacity_eup": cap, "stops": n, "pallets": pallets,
        "pallets_per_stop": pps, "tour_km": tour_km, "tour_h": tour_h, "billable_h": billable_h,
        "departure_h": departure_h, "start_loading_h": start_load_h,
        "last_stop_done_h": arrivals[-1] if arrivals else None, "back_at_hub_h": back_h,
        "off_hours_h": off_h_window if use_off else 0.0, "night_work_h": night_h,
        "variable_rate_used": var, "fuel_surcharge_pct": fuel_surcharge,
        "cost_tour_chf": total, "cost_per_eup": total / pallets,
        "components_tour": comps,
        "components_per_eup": {k: c / pallets for k, c in comps.items()},
        "lead_time_avg_h": lt_avg, "lead_time_max_h": max(per_pallet_lt) if per_pallet_lt else 0,
        "lead_time_min_h": min(per_pallet_lt) if per_pallet_lt else 0,
        "co2_kg_tour": co2_tour, "co2_kg_per_eup": co2_tour / pallets,
        "ef_kg_per_km": ef, "flags": flags,
    }


def road_cost_per_pallet(vehicle="truck18_diesel", distance_km_one_way=50.0, pallets_per_stop=2,
                         stops_per_tour=None, delivery_window=None, powertrain=None,
                         congestion_pct=CONGESTION_PCT, fuel_surcharge=None, off_hours="auto",
                         chilled=False, **kw):
    """Convenience wrapper -> (CHF per EUP, {component: CHF per EUP}, lead time avg h)."""
    r = road_tour(vehicle, powertrain, distance_km_one_way, pallets_per_stop, stops_per_tour,
                  delivery_window, congestion_pct, fuel_surcharge=fuel_surcharge,
                  off_hours=off_hours, chilled=chilled, **kw)
    return r["cost_per_eup"], r["components_per_eup"], r["lead_time_avg_h"]


# --------------------------------------------------------------------------------------
# 3) Checks of the CST tables and the tour-cost calculator
# --------------------------------------------------------------------------------------
def check_cst_totals():
    rows = []
    for v in VEHICLES.values():
        v_impl_h = (v.total_chf_h - v.fixed_chf_h) / v.var_chf_km      # from Total CHF/h
        v_impl_km = v.fixed_chf_h / (v.total_chf_km - v.var_chf_km)    # from Total CHF/km
        v_ann = v.km_per_year / v.hours_per_year
        rows.append(dict(vehicle=v.label, speed_from_total_h=v_impl_h, speed_from_total_km=v_impl_km,
                         speed_km_per_year_over_h=v_ann,
                         total_h_recalc=v.fixed_chf_h + v.var_chf_km * v_ann,
                         total_km_recalc=v.var_chf_km + v.fixed_chf_h / v_ann,
                         annual_cost_chf=v.fixed_chf_h * v.hours_per_year + v.var_chf_km * v.km_per_year,
                         depreciation_chf_h=v.purchase_chf / v.life_years / v.hours_per_year))
    return rows


def cst_tour_calculator(vehicle_label="Truck 18 t, electric", km=60, hours=8, pallets=12):
    """Exact replica of 2_Vehicle_Costs!B18:B19."""
    v = next(x for x in VEHICLES.values() if x.label == vehicle_label)
    cost = km * v.var_chf_km + hours * v.fixed_chf_h
    return cost, (cost / pallets if pallets > 0 else 0)


# --------------------------------------------------------------------------------------
# 4) Baseline + sensitivity tables
# --------------------------------------------------------------------------------------
def hm(h):
    if h is None:
        return "-"
    m = int(round(h * 60)) % (24 * 60)
    return f"{m // 60:02d}:{m % 60:02d}"


def baseline_rows():
    rows = []
    for vk in ["truck18_diesel", "truck18_electric", "van_diesel", "van_electric"]:
        v = VEHICLES[vk]
        cap = capacity_eup(v)
        for pps in [1, 2, 4, 8]:
            if pps > cap:
                continue
            cases = [("day (08:00 start)", {}),
                     ("pre-07:00 delivery", {"deliver_before_h": 7.0})]
            if v.over_3_5t:
                cases.append(("pre-07:00, night-ban exemption, drops from 04:00",
                              {"deliver_before_h": 7.0, "night_ban_exempt": True, "earliest_drop_h": 4.0}))
            for case, kwargs in cases:
                r = road_tour(vk, pallets_per_stop=pps, **kwargs)
                rows.append(dict(vehicle=v.label, case=case, eup_per_stop=pps, stops=r["stops"],
                                 eup_on_tour=r["pallets"], tour_km=round(r["tour_km"], 1),
                                 tour_h=round(r["tour_h"], 2), depart=hm(r["departure_h"]),
                                 last_drop=hm(r["last_stop_done_h"]),
                                 off_hours_h=round(r["off_hours_h"], 2),
                                 chf_tour=round(r["cost_tour_chf"], 0),
                                 chf_per_eup=round(r["cost_per_eup"], 1),
                                 lead_avg_h=round(r["lead_time_avg_h"], 2),
                                 lead_max_h=round(r["lead_time_max_h"], 2),
                                 co2_kg_per_eup=round(r["co2_kg_per_eup"], 2),
                                 flags="; ".join(r["flags"])))
    return rows


def sensitivity_rows():
    rows = []
    for pps in [1, 2, 4, 8]:
        for cong in [0.0, 0.0728, 0.15, 0.25]:
            r = road_tour("truck18_diesel", pallets_per_stop=pps, congestion_pct=cong)
            rows.append(dict(param="pallets_per_stop x congestion_pct", eup_per_stop=pps,
                             value=cong, chf_per_eup=round(r["cost_per_eup"], 1)))
    for d in [20, 35, 50, 75, 100]:
        r = road_tour("truck18_diesel", distance_km_one_way=d, pallets_per_stop=2)
        rows.append(dict(param="distance_km_one_way", eup_per_stop=2, value=d,
                         chf_per_eup=round(r["cost_per_eup"], 1)))
    for s in [4, 6, 8]:
        r = road_tour("truck18_diesel", pallets_per_stop=2, stops_per_tour=s)
        rows.append(dict(param="stops_per_tour (2 EUP/stop, partial load)", eup_per_stop=2, value=s,
                         chf_per_eup=round(r["cost_per_eup"], 1)))
    for k in [150, 120, 100]:
        r = road_tour("truck18_electric", pallets_per_stop=2, kwh_per_100km=k)
        rows.append(dict(param="e-truck kWh/100km", eup_per_stop=2, value=k,
                         chf_per_eup=round(r["cost_per_eup"], 1)))
    for w in [200, 300, 400, 500]:
        r = road_tour("van_diesel", pallets_per_stop=1, eup_weight_kg=w)
        rows.append(dict(param="van: EUP weight kg (1 EUP/stop, full by weight)", eup_per_stop=1, value=w,
                         chf_per_eup=round(r["cost_per_eup"], 1)))
    for cf in [1.0, 1.25, 1.5]:
        r = road_tour("truck18_diesel", pallets_per_stop=2, congestion_time_factor=cf)
        rows.append(dict(param="congestion_time_factor (travel time x)", eup_per_stop=2, value=cf,
                         chf_per_eup=round(r["cost_per_eup"], 1)))
    for st in [5, 10, 15, 20]:
        r = road_tour("truck18_diesel", pallets_per_stop=2, stop_fixed_min=st)
        rows.append(dict(param="stop_fixed_min", eup_per_stop=2, value=st,
                         chf_per_eup=round(r["cost_per_eup"], 1)))
    for m in [0.0, 0.10, 0.20]:
        r = road_tour("truck18_diesel", pallets_per_stop=2, margin_pct=m)
        rows.append(dict(param="carrier margin on cost rates", eup_per_stop=2, value=m,
                         chf_per_eup=round(r["cost_per_eup"], 1)))
    for win in ["by_08", "window_2h"]:
        r = road_tour("truck18_diesel", pallets_per_stop=2, delivery_window=win)
        rows.append(dict(param="Post Cargo window fee per stop", eup_per_stop=2, value=win,
                         chf_per_eup=round(r["cost_per_eup"], 1)))
    r = road_tour("truck18_diesel", pallets_per_stop=2, chilled=True)
    rows.append(dict(param="chilled +20%", eup_per_stop=2, value=True, chf_per_eup=round(r["cost_per_eup"], 1)))
    return rows


def _write_csv(path, rows):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    print("CST total checks:")
    for r in check_cst_totals():
        print({k: (round(x, 2) if isinstance(x, float) else x) for k, x in r.items()})
    print("CST tour calculator (18 t e, 60 km, 8 h, 12 EUP):", cst_tour_calculator())
    print("fuel surcharge @2.40 CHF/l:", fuel_surcharge_from_price(2.40))
    base = baseline_rows()
    _write_csv(os.path.join(here, "baseline_table_road.csv"), base)
    sens = sensitivity_rows()
    _write_csv(os.path.join(here, "sensitivity_road.csv"), sens)
    for r in base:
        print(r)
    for r in sens:
        print(r)
    r = road_tour("truck18_diesel", pallets_per_stop=2)
    print("\nBreakdown 18 t diesel, 2 EUP/stop, day:")
    for k, c in r["components_per_eup"].items():
        print(f"  {k:40s} {c:7.2f}")
    r = road_tour("truck18_diesel", pallets_per_stop=2, deliver_before_h=7.0)
    print("\nBreakdown 18 t diesel, 2 EUP/stop, pre-07:", r["stops"], "stops", r["flags"])
    for k, c in r["components_per_eup"].items():
        print(f"  {k:40s} {c:7.2f}")
