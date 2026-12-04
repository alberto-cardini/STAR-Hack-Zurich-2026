"""Analytic pieces: (1) 18 t e-truck shuttle C -> transfer bay Central + extra handling; (2) northern funicular approach.
[CALC] from s1_model / hub_model / road_model rates; assumptions labelled."""
import json, math, sys, pathlib
H = pathlib.Path(__file__).parent
sys.path.insert(0, str(H.parents[1] / "02_scenarios/S1")); sys.path.insert(0, str(H.parents[1] / "01_data"))
import s1_model as m, hub_model as hm, road_model as rm
R = lambda n: json.load(open(H / "results" / f"{n}.json"))
out = {}
# ---------- (1) transfer concept ----------
T = m.FLEET["etruck18"]
vol = 55.0
km_ow = m.hav_km((47.4142, 8.5519), (47.3775, 8.5440)) * 1.35          # [OSRM-based detour 1.35]
t_ow = km_ow / T["speed_kmh"] * 60                                     # min, model urban truck speed
dock = rm.DEFAULTS["hub_dock_min"]
shuttles = math.ceil(vol / T["cap_eup"])
h = shuttles * (2 * t_ow + 2 * dock) / 60
cost_time = h * T["fixed_chf_h"] * (1 + rm.OFF_HOURS_PCT)              # shuttles run 05:00-07:00 -> +50 % [CST surcharge as road]
cost_km = shuttles * 2 * km_ow * T["var_chf_km"]
cost_cong = (cost_time + cost_km) * rm.CONGESTION_PCT
chilled = (cost_time + cost_km) * 0.20                                 # every shuttle carries chilled goods [CST +20 %]
shuttle = (cost_time + cost_km + cost_cong + chilled) / vol
move = 5.0                                                             # [CALC S1 README] 1 movement ~ 5.0 CHF/EUP incl. staff
bay = 120 * 225 / 300 / vol                                            # [ASSUMPTION] 120 m2 inner-city bay at 225 CHF/m2, 300 days
lm_bay = R("transfer_bay_central_lastmile")["lastmile"]
hub_C = R("base55_det1.35_r2")["hub"]
tr_total = hub_C + shuttle + move + bay + lm_bay
direct = [R(f"base55_det1.35_r{i}")["total"] for i in (1, 2, 3)]
out["transfer_concept"] = dict(km_one_way=round(km_ow, 1), shuttles=shuttles, truck_h=round(h, 2),
    shuttle_chf_eup=round(shuttle, 2), extra_move_chf_eup=move, bay_rent_chf_eup=round(bay, 2),
    lastmile_from_bay=lm_bay, hub_C=hub_C, total=round(tr_total, 1),
    direct_C_mixed=direct, direct_C_vans_bikes=R("vans_bikes_only")["total"],
    note="the extra transfer adds one handling step (rule 5) and needs an inner-city bay with night unloading = the B noise problem")
# ---------- (2) funicular approach ----------
# distances: C to A (Herdern) and to B (HB) straight, tunnel factor 1.15 [ASSUMPTION as S2_P1]
dCA = m.hav_km((47.4142, 8.5519), (47.3839, 8.507)); dCB = m.hav_km((47.4142, 8.5519), (47.3771, 8.5351))
tf = 1.15
ext_west = dCA * tf          # west approach (Limmattal, via Herdern/Altstetten) extended to C
ext_central = dCB * tf
res = {}
for nm, base_res in (("C_base55", "base55_det1.35_r2"), ("A_ref", "A_ref_base55_det1.4")):
    r = R(base_res); res[nm] = dict(total=r["total"], max_mh=r["max_mh"])
mhC = res["C_base55"]["max_mh"]; mhA = res["A_ref"]["max_mh"]
out["funicular"] = dict(
    tunnel_factor=tf, extra_km_west_approach_to_C=round(ext_west, 1), extra_km_from_B_to_C=round(ext_central, 1),
    west_approach=dict(
        A_max_mh=mhA, A_main_haul_km=50.0, A_allow_chf_per_eup_km=round(mhA / 50, 3),
        C_max_mh=mhC, C_main_haul_km=round(50 + ext_west, 1), C_allow_chf_per_eup_km=round(mhC / (50 + ext_west), 3),
        C_equiv_loss_chf_eup=round(mhA / 50 * ext_west, 1),
        extra_transit_min=round(ext_west * 1000 / hm.SYSTEM["speed_m_s"] / 60, 1)),
    north_approach=dict(
        note="[ASSUMPTION] line from the north (Glattal/airport corridor): C is the first city station, A would need the extension",
        C_main_haul_km=50.0, C_allow_chf_per_eup_km=round(mhC / 50, 3),
        A_main_haul_km=round(50 + ext_west, 1), A_allow_chf_per_eup_km=round(mhA / (50 + ext_west), 3)),
)
json.dump(out, open(H / "results" / "analytic.json", "w"), indent=1)
print(json.dumps(out, indent=1))
