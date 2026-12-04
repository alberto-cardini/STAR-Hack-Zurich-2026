"""V7: independent SimPy check of the S0 'no buffer' robustness claim (share of EUP on time after a funicular delay).
Takes the model's own day plan (tours, legs, windows) at the validated site, then re-simulates the portal with
explicit container arrivals, a funicular stoppage, portal workers as a SimPy resource, vehicle re-use and the
05:00 night ban. Differences to the model's metric (slack-to-window >= delay):
  + the 15-min sync slack and idle time before 05:00 absorb part of the delay (model ignores this: pessimistic)
  - knock-on delay to a vehicle's 2nd tour and worker queueing after the stoppage (model ignores: optimistic)."""
import json, random, simpy
import v_common as V
m = V.m
OUT = V.HERE / "results"; OUT.mkdir(exist_ok=True)


def extract(site, cs, **ov):
    r, P, pool = V.plan(site, V.CUST[cs], **ov)
    vehicles = []
    for vkey, vs_list in pool.items():
        v = m._veh(vkey, P)
        for vs in vs_list:
            if not vs["tours"]:
                continue
            tours = []
            for t, run in zip(vs["tours"], vs["runs"]):
                tours.append(dict(eup=t["eup"], dock_h=t["dock_h"], load_start=run["load_start"], dep=run["dep"],
                                  legs_h=[k / t["speed"] for k in t["legs_km"]], back_h=t["back_km"] / t["speed"],
                                  stop_h=t["stop_h"], stops=[(s["eup"], s["window"]) for s in t["stops"]]))
            vehicles.append(dict(vkey=vkey, legal=m._legal_dep(v, P), tours=sorted(tours, key=lambda x: x["load_start"])))
    return r, P, vehicles


def simulate(r, P, vehicles, stop_start_h=None, stop_len_min=0.0, workers=None):
    """Funicular stoppage [stop_start, stop_start+len]: containers due inside arrive at its end (1 per 2 s)."""
    env = simpy.Environment()
    driver_discharge = r["discharge_by"] == "driver"
    nw = workers or max(1, r["staff"]["portal_peak_workers"])
    crew = simpy.Resource(env, capacity=nw)
    slack = P["sync_slack_min"] / 60
    unload_h = P["unload_min"] / 60
    T0 = 0.0
    res = dict(on_time=0.0, late=0.0, max_late_h=0.0)
    queue_end = [None]

    def arrival(t_plan):
        if stop_start_h is not None and stop_start_h <= t_plan < stop_start_h + stop_len_min / 60:
            base = stop_start_h + stop_len_min / 60
            queue_end[0] = max(queue_end[0] or base, base) + 2 / 3600
            return queue_end[0]
        return t_plan

    def tour_ready(t):
        """process: containers arrive, are discharged by the crew (or driver), returns time all EUP are on the lane"""
        n = max(1, round(t["eup"]))
        arr = arrival(t["load_start"] - slack)
        yield env.timeout(max(0.0, arr - env.now))
        if driver_discharge:
            yield env.timeout(max(0.0, arr - env.now))
            return arr
        done = []
        def one():
            yield env.timeout(max(0.0, arr - env.now))
            with crew.request() as rq:
                yield rq
                yield env.timeout(unload_h)
            done.append(env.now)
        procs = [env.process(one()) for _ in range(n)]
        yield simpy.AllOf(env, procs)
        return max(done)

    def vehicle(vh):
        free = None
        procs = [env.process(tour_ready(t)) for t in vh["tours"]]   # containers flow independently of the vehicle
        for t, ready_proc in zip(vh["tours"], procs):
            ready = yield ready_proc
            # loading by driver (dock_h incl. own discharge if driver mode) can start when vehicle is back and the
            # first container is there; it cannot finish before the last container is discharged + one movement
            start = max(t["load_start"], free if free is not None else 0.0,
                        arrival(t["load_start"] - slack) if driver_discharge else ready - unload_h * 0)
            end = max(start + t["dock_h"], ready + P["load_min_per_eup"] / 60)
            dep = max(end, vh["legal"], t["dep"])
            clock = dep
            for i, (e, w) in enumerate(t["stops"]):
                clock += t["legs_h"][i]
                clock = max(clock, w[0])
                clock += t["stop_h"][i]
                if clock <= w[1] + 1e-6:
                    res["on_time"] += e
                else:
                    res["late"] += e
                    res["max_late_h"] = max(res["max_late_h"], clock - w[1])
            free = clock + t["back_h"]
            yield env.timeout(max(0.0, free - env.now))

    for vh in vehicles:
        env.process(vehicle(vh))
    env.run(until=30.0)
    tot = res["on_time"] + res["late"]
    return round(res["on_time"] / tot, 3), round(res["max_late_h"] * 60, 1)


out = {}
for site, cs, ov in (("BINZ_c", "2_shippers", {}), ("BINZ_c", "1_shipper_20eup", {}), ("BINZ_c", "3_shippers_100eup", {}),
                     ("BINZ_c", "2_shippers", {"sync_slack_min": 30.0}), ("BINZ_orig", "2_shippers", {"__model": 1})):
    mode = "model" if "__model" in ov else "osrm"
    ov = {k: v for k, v in ov.items() if k != "__model"}
    if mode == "model":
        r, P, pool = None, None, None
        import copy
        lat, lon, lt, rent = V.SITES[site]
        Pm = {**m.P0, **ov}
        r = m.evaluate_location(lat, lon, lt, rent, V.CUST[cs], **ov)
        Pm["discharge_by"] = r["discharge_by"]
        stops = m._make_stops(V.CUST[cs], Pm); groups = m._waves(stops, Pm)
        pool, *_ = m._best_day_plan((lat, lon), groups, Pm)
        P = Pm
        vehicles = []
        for vkey, vs_list in pool.items():
            v = m._veh(vkey, P)
            for vs in vs_list:
                if vs["tours"]:
                    vehicles.append(dict(vkey=vkey, legal=m._legal_dep(v, P), tours=sorted([dict(eup=t["eup"], dock_h=t["dock_h"], load_start=run["load_start"], dep=run["dep"],
                        legs_h=[k / t["speed"] for k in t["legs_km"]], back_h=t["back_km"] / t["speed"], stop_h=t["stop_h"],
                        stops=[(s["eup"], s["window"]) for s in t["stops"]]) for t, run in zip(vs["tours"], vs["runs"])], key=lambda x: x["load_start"])))
    else:
        r, P, vehicles = extract(site, cs, **ov)
    first = min(t["load_start"] for vh in vehicles for t in vh["tours"]) - P["sync_slack_min"] / 60
    key = f"{site}|{cs}|{ov or ''}|{mode}"
    row = dict(model_claim=r["robustness_on_time_share_after_funicular_delay"], discharge=r["discharge_by"],
               workers=r["staff"]["portal_peak_workers"], first_container_h=round(first, 2))
    base_sim = simulate(r, P, vehicles)
    row["no_delay"] = base_sim
    for d in (15, 30, 60, 90):
        row[f"stop_{d}min_at_wave1"] = simulate(r, P, vehicles, stop_start_h=first - 1e-6, stop_len_min=d)
    # Monte Carlo: one stoppage per day starting uniformly 02:00-10:00, length ~ exponential(mean 20 min), 10 % of days
    rnd = random.Random(42); acc = []
    for _ in range(200):
        if rnd.random() < 0.10:
            acc.append(simulate(r, P, vehicles, stop_start_h=rnd.uniform(2.0, 10.0), stop_len_min=rnd.expovariate(1 / 20))[0])
        else:
            acc.append(base_sim[0])
    row["MC_10pct_days_exp20min_mean_on_time"] = round(sum(acc) / len(acc), 4)
    row["MC_share_days_with_any_late"] = round(sum(1 for a in acc if a < 0.999) / len(acc), 4)
    out[key] = row
    print(key, row)
(OUT / "v7_simpy.json").write_text(json.dumps(out, indent=1))
