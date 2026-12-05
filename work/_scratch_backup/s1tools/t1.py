import sys, json, time
sys.path.insert(0, sys.argv[1])
import s1_model as m
cust = m.load_customers(); c = m.load_candidates()
for cc in c:
    t=time.time()
    r = m.evaluate_location(cc["lat"], cc["lon"], cc["location_type"], cc["rent_mid"], cust, solver_time_s=None)
    print(cc["id"], round(time.time()-t,1), json.dumps({k: r[k] for k in ("cost_per_eup","road_chf_per_eup","max_main_haul_chf_per_eup","lead_time_h","vehicles","trips_by_type","staff","docks","km","co2","solver","flags")}, indent=0))
    for t in r["trip_list"]: print("  ", t)
print(json.dumps(r["road"], indent=1))
