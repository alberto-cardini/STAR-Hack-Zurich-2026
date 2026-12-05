"""Digital twin of the CST city hub: one pharmacy morning, simulated event by event (SimPy).

It takes the route plan the engine made the evening before (`h` from chain.compare) and plays the morning:
  1. Funicular: one container = 1 EUP [CST 5]. Containers arrive at the hub between `arrive` (hours), in the order the
     tours need them (earliest departure first, decided at the consolidation hub). During an outage nothing arrives;
     afterwards the backlog arrives at full line speed (one container every 2 s [CST 5]).
  2. Unloading: the night crew unloads a container in p.unload_min_per_container minutes [ASS].
  3. Loading: when all pallets of a tour are unloaded, one crew member loads the vehicle (p.min_per_move per EUP [ASS]).
     Loading vehicles goes before unloading containers (vehicles have a deadline, containers do not).
  4. Departure: at the planned time, or later if the load is not ready; never before the night ban ends for > 3.5 t.
  5. Driving: the planned tour; traffic stretches every time offset of the tour.

The plan does not know about outages, absences or traffic: the twin shows plan against reality.
Deterministic and fast (well under a second): the page simulates, then replays the event log.
"""
import math

import simpy

CYCLE_H = 2 / 3600            # [CST 5] one container every 2 s per direction at full speed
SAMPLE_H = 5 / 60


def simulate(h, p, crew, arrive=(3.0, 4.5), outage=None, peak=0.0, traffic=0.0, window_end=8.0, ban_end=5.0,
             heavy=True):
    """h: CST chain result (routes with start_s, arrivals_s, span_h, eup, nodes). outage: (start_h, minutes) or None.
    peak: extra volume share (0.4 = +40 %), the plan is unchanged. traffic: speed loss (0.3 = -30 %).
    Returns dict(tours, series, events, kpi)."""
    env = simpy.Environment()
    tours = []
    for i, rt in enumerate(h["routes"]):
        eup = rt["eup"] * (1 + peak)
        tours.append(dict(i=i, planned=rt["start_s"] / 3600, eup=eup, containers=max(1, math.ceil(eup - 1e-9)),
                          offsets=[(a - rt["start_s"]) / 3600 for a in rt["arrivals_s"]], span=rt["span_h"],
                          service=[m / 60 for m in rt.get("service_min", [0.0] * len(rt["nodes"]))],
                          nodes=list(rt["nodes"]), ready=0, departure=None, loaded=None, arrivals=[]))
    order = sorted(range(len(tours)), key=lambda i: tours[i]["planned"])
    seq = [i for i in order for _ in range(tours[i]["containers"])]       # earliest departure first
    n = len(seq)
    a0, a1 = arrive
    step = (a1 - a0) / max(1, n - 1) if n > 1 else 0.0
    g0, g1 = (outage[0], outage[0] + outage[1] / 60) if outage and outage[1] > 0 else (None, None)
    staff = simpy.PriorityResource(env, capacity=max(1, int(crew)))
    state = dict(arrived=0, unloaded=0, queue=0, busy_h=0.0, delivered=0)
    events = []
    ready_ev = {"ev": env.event()}
    f = 1 / max(0.2, 1 - traffic)

    def log(t, kind, text):
        events.append(dict(t=t, kind=kind, text=text))

    def signal():
        ready_ev["ev"].succeed()
        ready_ev["ev"] = env.event()

    def unload(i):
        with staff.request(priority=1) as req:
            yield req
            yield env.timeout(p.unload_min_per_container / 60)
            state["busy_h"] += p.unload_min_per_container / 60
        state["queue"] -= 1
        state["unloaded"] += 1
        tours[i]["ready"] += 1
        signal()

    def funicular():
        if g0 is not None:
            log(g0, "outage", f"Funicular stops for {outage[1]:.0f} min")
            log(g1, "resume", "Funicular running again")
        for k, i in enumerate(seq):
            planned = a0 + k * step
            if g0 is not None and g0 <= planned < g1:
                planned = g1
            t = max(planned, env.now + (CYCLE_H if planned <= env.now else 0.0))
            yield env.timeout(t - env.now)
            state["arrived"] += 1
            state["queue"] += 1
            env.process(unload(i))

    def vehicle(t):
        while t["ready"] < t["containers"]:
            yield ready_ev["ev"]
        with staff.request(priority=0) as req:
            yield req
            dur = t["eup"] * p.min_per_move / 60
            yield env.timeout(dur)
            state["busy_h"] += dur
        t["loaded"] = env.now
        dep = max(env.now, t["planned"], ban_end if heavy else 0.0)
        yield env.timeout(dep - env.now)
        t["departure"] = dep
        late_by = (dep - t["planned"]) * 60
        if late_by > 1:
            log(dep, "late departure", f"Tour {t['i'] + 1} leaves {late_by:.0f} min late (load not ready)")
        for k, off in enumerate(t["offsets"]):
            arr = dep + off * f
            yield env.timeout(max(0.0, arr - env.now))
            late = arr > window_end + 1e-9
            t["arrivals"].append((arr, late))
            state["delivered"] += 1
            if late:
                log(arr, "late delivery", f"Tour {t['i'] + 1}, stop {k + 1}: delivered at {hhmm(arr)}, after "
                                          f"{hhmm(window_end)}")
        t["return"] = dep + t["span"] * f

    series = []

    def sample():
        while True:
            series.append(dict(t=env.now, queue=state["queue"], arrived=state["arrived"], unloaded=state["unloaded"],
                               delivered=state["delivered"]))
            yield env.timeout(SAMPLE_H)

    env.process(funicular())
    for t in tours:
        env.process(vehicle(t))
    env.process(sample())
    start = min(a0, min((t["planned"] for t in tours), default=a0)) - 0.25
    env.run(until=start)                       # nothing happens before; keeps the series short
    series.clear()
    env.run(until=14.0)

    arr = [a for t in tours for a in t["arrivals"]]
    stops = sum(len(t["offsets"]) for t in tours)
    open_h = (max((t.get("return", 0) for t in tours), default=a1) - a0)
    kpi = dict(
        stops=stops, on_time=sum(1 for _, late in arr if not late), delivered=len(arr),
        last=max((a for a, _ in arr), default=0.0),
        late_tours=sum(1 for t in tours if t["departure"] is not None and t["departure"] - t["planned"] > 1 / 60),
        queue_max=max((s["queue"] for s in series), default=0),
        unload_done=max((s["t"] for s in series if s["unloaded"] < n), default=a0) + SAMPLE_H,
        crew_busy=state["busy_h"] / (max(1, int(crew)) * max(0.5, open_h)),
        containers=n,
    )
    return dict(tours=tours, series=series, events=sorted(events, key=lambda e: e["t"]), kpi=kpi)


def legs_along(geo, waypoints):
    """Split a street polyline into one leg per hop: hub → stop 1 → … → hub.
    geo: [[lon, lat], ...] from OpenRouteService, or None (then straight hops). waypoints: [(lat, lon), ...].
    Each stop is matched to the closest polyline point after the previous one, so legs follow the street order."""
    if not geo or len(geo) < 2:
        return [[a, b] for a, b in zip(waypoints, waypoints[1:])]
    pts = [(g[1], g[0]) for g in geo]
    kx = math.cos(math.radians(pts[0][0])) ** 2
    idx, j0 = [0], 0
    for w in waypoints[1:-1]:
        j = min(range(j0, len(pts)), key=lambda k: (pts[k][0] - w[0]) ** 2 + kx * (pts[k][1] - w[1]) ** 2)
        idx.append(j)
        j0 = j
    idx.append(len(pts) - 1)
    return [pts[i:j + 1] if j > i else [pts[i], pts[j]] for i, j in zip(idx, idx[1:])]


def _along(leg, w):
    """Point at fraction w (0..1) of the length of a polyline."""
    if len(leg) < 2 or w <= 0:
        return leg[0]
    seg = [math.dist(a, b) for a, b in zip(leg, leg[1:])]
    goal, run = w * sum(seg), 0.0
    for (a, b), d in zip(zip(leg, leg[1:]), seg):
        if run + d >= goal and d > 0:
            f = (goal - run) / d
            return (a[0] + f * (b[0] - a[0]), a[1] + f * (b[1] - a[1]))
        run += d
    return leg[-1]


def position(t, tour, legs, hub):
    """Where a vehicle is at time t (hours): waiting at the hub, driving along the street, or unloading at a stop."""
    dep = tour["departure"]
    if dep is None or t <= dep or not tour["arrivals"]:
        return hub
    arr = [a for a, _ in tour["arrivals"]]
    leave = [a + s for a, s in zip(arr, tour["service"])]
    ret = max(tour.get("return", leave[-1]), leave[-1])
    starts = [dep] + leave                  # leg k starts here …
    ends = arr + [ret]                       # … and ends here
    for k, (t0, t1) in enumerate(zip(starts, ends)):
        if t < t0:                           # still unloading at the previous stop
            return legs[k][0]
        if t <= t1:
            return _along(legs[k], 1.0 if t1 <= t0 else (t - t0) / (t1 - t0))
    return hub


def hhmm(x):
    m = int(round(x * 60))
    return f"{(m // 60) % 24:02d}:{m % 60:02d}"


def crew_needed(h, p, max_crew=8, **kw):
    """Smallest crew that keeps every delivery on time in this scenario (None if even max_crew is not enough)."""
    for c in range(1, max_crew + 1):
        k = simulate(h, p, c, **kw)["kpi"]
        if k["on_time"] == k["stops"]:
            return c
    return None
