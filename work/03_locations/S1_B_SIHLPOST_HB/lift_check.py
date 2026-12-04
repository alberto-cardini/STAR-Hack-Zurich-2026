"""Vertical transfer (underground CST terminal -> service level -1) capacity check [CALC on ASSUMPTIONS].
cycle_min = full lift cycle per load (5/10/15 min, thread brief); platform = EUP per cycle
(1 = container-size lift; 4 = 5 t goods lift, ~2.5 x 4.5 m platform [ASSUMPTION]).
Demand: daily EUP fed 23:00-05:00 (6 h, s1_model inbound_window) and a JIT 'wave 1' peak: the pre-07 share must
arrive in the 1.5 h before the first vans leave (~03:45-05:15) if the hub does NOT buffer overnight."""
import json, math
pre07_share = (20 + 4*0.5 + 6*1.0) / 55     # [CALC] base customers: café 20 + F&V pre-07 (4x0.5 + 6x1.0) of 55 EUP
rows = []
for vol in (20, 55, 62.5, 100, 300):
    for cyc in (5, 10, 15):
        for plat in (1, 4):
            cap = 60 / cyc * plat
            need_6h = vol / 6; need_peak = vol * (pre07_share if vol != 20 else 1.0) / 1.5
            rows.append(dict(eup_day=vol, cycle_min=cyc, eup_per_cycle=plat, lift_cap_eup_h=round(cap, 1),
                             demand_6h_eup_h=round(need_6h, 1), lifts_6h=math.ceil(need_6h / cap),
                             demand_jit_peak_eup_h=round(need_peak, 1), lifts_jit_peak=math.ceil(need_peak / cap),
                             hours_one_lift=round(vol / cap, 1)))
json.dump(dict(pre07_share=round(pre07_share, 3), rows=rows), open("results/lift_check.json", "w"), indent=1)
print(f"pre07 share {pre07_share:.2f}")
for r in rows: print(r)
