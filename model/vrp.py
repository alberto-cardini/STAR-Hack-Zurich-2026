"""VRPTW eterogeneo con OR-Tools: capacita' in EUP, finestre orarie, turno massimo, divieto notturno >3.5 t."""
from ortools.constraint_solver import pywrapcp, routing_enums_pb2

from params import VEHICLES


def solve(dist_km, time_s, demand, windows_s, service_s, fleet, max_span_s, seconds=10, allowed=None):
    """Nodo 0 = deposito. fleet = lista di dict(name, cap, earliest_s, fixed_cost).
    Costo in milli-CHF: c_km * km sugli archi + c_h * durata del giro (attese incluse).
    allowed: per nodo, lista degli indici di veicolo ammessi (None = tutti).
    Ritorna (routes, unserved) dove route = dict(vehicle, nodes, km, span_h, arrivals_s, start_s, index)."""
    n = len(dist_km)
    man = pywrapcp.RoutingIndexManager(n, len(fleet), 0)
    rt = pywrapcp.RoutingModel(man)

    arc_cb = {}
    for v, f in enumerate(fleet):
        c_km = VEHICLES[f["name"]]["c_km"]
        if c_km not in arc_cb:
            m = [[int(round(c_km * 1000 * d)) for d in row] for row in dist_km]
            arc_cb[c_km] = rt.RegisterTransitCallback(lambda i, j, m=m: m[man.IndexToNode(i)][man.IndexToNode(j)])
        rt.SetArcCostEvaluatorOfVehicle(arc_cb[c_km], v)
        rt.SetFixedCostOfVehicle(int(f["fixed_cost"] * 1000), v)

    t_cb = rt.RegisterTransitCallback(
        lambda i, j: time_s[man.IndexToNode(i)][man.IndexToNode(j)] + service_s[man.IndexToNode(i)])
    horizon = 24 * 3600
    rt.AddDimension(t_cb, 3 * 3600, horizon, False, "Time")
    td = rt.GetDimensionOrDie("Time")
    for node in range(1, n):
        td.CumulVar(man.NodeToIndex(node)).SetRange(*windows_s[node])
    for v, f in enumerate(fleet):
        td.CumulVar(rt.Start(v)).SetRange(f["earliest_s"], horizon)
        td.SetSpanUpperBoundForVehicle(max_span_s, v)
        td.SetSpanCostCoefficientForVehicle(int(round(VEHICLES[f["name"]]["c_h"] * 1000 / 3600)), v)
        rt.AddVariableMinimizedByFinalizer(td.CumulVar(rt.Start(v)))
        rt.AddVariableMinimizedByFinalizer(td.CumulVar(rt.End(v)))

    d_cb = rt.RegisterUnaryTransitCallback(lambda i: demand[man.IndexToNode(i)])
    rt.AddDimensionWithVehicleCapacity(d_cb, 0, [f["cap"] for f in fleet], True, "Load")

    # un nodo non servibile (finestra impossibile) non blocca il modello: penalita' altissima e lo riportiamo
    for node in range(1, n):
        rt.AddDisjunction([man.NodeToIndex(node)], 10**9)
        if allowed and allowed[node] is not None:
            rt.VehicleVar(man.NodeToIndex(node)).SetValues([-1] + list(allowed[node]))  # -1 = non servito

    sp = pywrapcp.DefaultRoutingSearchParameters()
    sp.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    sp.local_search_metaheuristic = routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    sp.time_limit.seconds = seconds
    sol = rt.SolveWithParameters(sp)
    if sol is None:
        raise RuntimeError("VRP senza soluzione")

    routes, served = [], set()
    for v, f in enumerate(fleet):
        idx = rt.Start(v)
        if rt.IsEnd(sol.Value(rt.NextVar(idx))):
            continue
        start = sol.Value(td.CumulVar(idx))
        nodes, arrivals, km, prev = [], [], 0.0, 0
        idx = sol.Value(rt.NextVar(idx))
        while not rt.IsEnd(idx):
            node = man.IndexToNode(idx)
            km += dist_km[prev][node]
            nodes.append(node)
            arrivals.append(sol.Value(td.CumulVar(idx)))
            prev, idx = node, sol.Value(rt.NextVar(idx))
        km += dist_km[prev][0]
        served.update(nodes)
        routes.append(dict(vehicle=f["name"], index=v, nodes=nodes, km=km, start_s=start, arrivals_s=arrivals,
                           span_h=(sol.Value(td.CumulVar(idx)) - start) / 3600))
    return routes, [i for i in range(1, n) if i not in served]
