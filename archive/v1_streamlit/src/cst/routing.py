"""Livello B (docs/01 §6): VRPTW eterogeneo multi-viaggio con OR-Tools.

Giri dall'hub di distribuzione ai 16 micro-hub (segmento B) per una giornata tipo:
- distanze stradali reali da OSRM (data/raw/osrm_tabella.json); senza matrice, linea d'aria × fattore (R03);
- mezzi: camion 18 t elettrico, furgone elettrico, bici cargo, con capacità in roll container (RC) × riempimento;
- finestra di consegna ai micro-hub (D10c, 04:00–08:00); il multi-viaggio è modellato con R08 viaggi per mezzo;
- costo di ogni arco = km × tariffa variabile + ore × tariffa fissa, come nel modello dei costi (stessa funzione).

Il segmento A (depositi) non serve un VRP: sono navette piene a 1 fermata, già calcolate in cost_model.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import pandas as pd
from ortools.constraint_solver import pywrapcp, routing_enums_pb2

from cst import cost_model as cm

ROOT = Path(__file__).resolve().parents[4]   # repo root (archive/v1_streamlit/src/cst)
SCALA = 10  # RC in decimi (OR-Tools vuole interi)


def _coord(testo: str) -> tuple[float, float]:
    lat, lon = (float(x) for x in str(testo).split(";"))
    return lat, lon


def _haversine_km(a, b) -> float:
    (la1, lo1), (la2, lo2) = (map(math.radians, a), map(math.radians, b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def _finestra_min(testo: str) -> tuple[int, int]:
    """'04:00-08:00' -> minuti dall'inizio finestra (0, 240) e ora di inizio in minuti."""
    a, b = str(testo).split("-")
    m = lambda s: int(s.split(":")[0]) * 60 + int(s.split(":")[1])  # noqa: E731
    return m(a), m(b)


def rete(p: dict, posizione: str | None = None) -> dict:
    """Nodi (hub + micro-hub), coordinate, domanda in RC e matrice delle distanze in km."""
    urbano = str(posizione or p.get("L04", "bordo città")).startswith("urb")
    hub_id = "HUB-URBANO" if urbano else "HUB-BORDO"
    hub_xy = _coord(p["R02"] if urbano else p["R01"])
    dest = pd.read_csv(ROOT / "data" / "destinazioni.csv")
    mh = dest[dest.tipo == "micro-hub"].reset_index(drop=True)
    rc_b = cm._base(p)["rc_giorno"] * p["D11b"]
    domanda = list(mh.quota_popolazione * rc_b)
    ids = [hub_id] + list(mh.id)
    xy = [hub_xy] + list(zip(mh.lat, mh.lon))

    fonte = "linea d'aria × fattore R03"
    dist = [[_haversine_km(a, b) * p["R03"] for b in xy] for a in xy]
    f = ROOT / "data" / "raw" / "osrm_tabella.json"
    if f.exists():
        t = json.loads(f.read_text())
        idx = {k: i for i, k in enumerate(t["ids"])}
        if all(k in idx for k in ids):
            dist = [[t["distanze_m"][idx[a]][idx[b]] / 1000 for b in ids] for a in ids]
            fonte = "OSRM (strade OpenStreetMap)"
    return dict(ids=ids, xy=xy, domanda_rc=[0.0] + domanda, dist_km=dist, fonte_distanze=fonte,
                nomi=["Hub"] + list(mh.nome))


def _mezzi(p: dict, supplementi: bool) -> list[dict]:
    tipi = [
        ("camion 18 t elettrico", p["D07e"], p["C03"], p["C04"], p["X02"], int(p["R05"]), True),
        ("furgone elettrico", p["D07f"], p["C05"], p["C06"], p["X02"], int(p["R06"]), True),
        ("bici cargo", p["D07c"], p["D07h"], p["D07g"], p["X05"], int(p["R07"]), False),
    ]
    out = []
    for nome, cap, var, fisso, vel, n, strada in tipi:
        tariffa = cm._tariffa(fisso, p, utilizzo=True)
        if supplementi:
            tariffa_eff = tariffa * (1 + p["C23"] * p["S04"]) * (1 + p["C08"] if strada else 1)
            var_eff = var * (1 + p["C08"] if strada else 1)
        else:
            tariffa_eff, var_eff = tariffa, var
        for mezzo in range(n):
            for viaggio in range(int(p["R08"])):
                out.append(dict(tipo=nome, mezzo=mezzo, viaggio=viaggio, cap=int(cap * p["D06c"] * SCALA),
                                var=var_eff, tariffa=tariffa_eff, vel=vel, pesante=nome.startswith("camion")))
    return out


def risolvi(p: dict, supplementi: bool = False, posizione: str | None = None, secondi: float | None = None) -> dict:
    """Risolve il VRPTW della giornata tipo e restituisce giri, totali e costo per EUP dell'ultimo miglio B."""
    r = rete(p, posizione)
    mezzi = _mezzi(p, supplementi)
    cap_max = max(m["cap"] for m in mezzi) / SCALA

    # nodi: hub + micro-hub; una domanda più grande del mezzo più capiente si divide in più consegne
    nodi, dom = [0], [0]
    for i in range(1, len(r["ids"])):
        resto = r["domanda_rc"][i]
        while resto > 1e-9:
            pezzo = min(resto, cap_max)
            nodi.append(i)
            dom.append(int(round(pezzo * SCALA)))
            resto -= pezzo
    n = len(nodi)
    t0, t1 = _finestra_min(p["D10c"])
    finestra = t1 - t0

    def servizio(k):  # minuti al nodo: tempo fisso + scarico, più il carico all'hub degli stessi RC
        return 0 if k == 0 else p["L05"] + 2 * dom[k] / SCALA * p["D09e"]

    manager = pywrapcp.RoutingIndexManager(n, len(mezzi), 0)
    routing = pywrapcp.RoutingModel(manager)

    tempi_cb, costi_cb = [], []
    for v, m in enumerate(mezzi):
        def tempo(i, j, m=m):
            a, b = manager.IndexToNode(i), manager.IndexToNode(j)
            return int(round(r["dist_km"][nodi[a]][nodi[b]] / m["vel"] * 60 + servizio(a)))

        def costo(i, j, m=m):
            a, b = manager.IndexToNode(i), manager.IndexToNode(j)
            km = r["dist_km"][nodi[a]][nodi[b]]
            ore = km / m["vel"] + servizio(a) / 60
            return int(round((km * m["var"] + ore * m["tariffa"]) * 100))

        tc, cc = routing.RegisterTransitCallback(tempo), routing.RegisterTransitCallback(costo)
        tempi_cb.append(tc)
        costi_cb.append(cc)
        routing.SetArcCostEvaluatorOfVehicle(cc, v)

    dom_cb = routing.RegisterUnaryTransitCallback(lambda i: dom[manager.IndexToNode(i)])
    routing.AddDimensionWithVehicleCapacity(dom_cb, 0, [m["cap"] for m in mezzi], True, "carico")
    routing.AddDimensionWithVehicleTransits(tempi_cb, finestra, finestra + 120, False, "tempo")
    tempo_dim = routing.GetDimensionOrDie("tempo")
    for k in range(1, n):
        tempo_dim.CumulVar(manager.NodeToIndex(k)).SetRange(0, finestra)
        routing.AddDisjunction([manager.NodeToIndex(k)], 10**7)  # consegna saltata = penalità alta, segnalata

    # i viaggi dello stesso mezzo non si sovrappongono: il viaggio v+1 parte dopo il ritorno del viaggio v
    # divieto notturno per i mezzi oltre 3,5 t (22:00–05:00, foglio 1): i camion partono non prima della fine del divieto
    fine_divieto = 5 * 60 - t0
    for v, m in enumerate(mezzi):
        if m["pesante"] and fine_divieto > 0:
            tempo_dim.CumulVar(routing.Start(v)).SetMin(fine_divieto)

    solver = routing.solver()
    for v in range(1, len(mezzi)):
        a, b = mezzi[v - 1], mezzi[v]
        if a["tipo"] == b["tipo"] and a["mezzo"] == b["mezzo"]:
            solver.Add(tempo_dim.CumulVar(routing.Start(v)) >= tempo_dim.CumulVar(routing.End(v - 1)))

    par = pywrapcp.DefaultRoutingSearchParameters()
    par.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    par.local_search_metaheuristic = routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    par.time_limit.FromMilliseconds(int((secondi or p["R04"]) * 1000))
    sol = routing.SolveWithParameters(par)
    if sol is None:
        raise RuntimeError("Nessuna soluzione trovata per il VRP")

    giri, servite = [], set()
    for v, m in enumerate(mezzi):
        i = routing.Start(v)
        if routing.IsEnd(sol.Value(routing.NextVar(i))):
            continue
        seq, km, rc, costo = [], 0.0, 0.0, 0.0
        partenza = sol.Value(tempo_dim.CumulVar(i))
        while not routing.IsEnd(i):
            j = sol.Value(routing.NextVar(i))
            a, b = manager.IndexToNode(i), manager.IndexToNode(j)
            km += r["dist_km"][nodi[a]][nodi[b]]
            costo += routing.GetArcCostForVehicle(i, j, v) / 100
            if b != 0:
                seq.append(nodi[b])
                rc += dom[b] / SCALA
                servite.add(b)
            i = j
        ritorno = sol.Value(tempo_dim.CumulVar(i))
        giri.append(dict(tipo=m["tipo"], mezzo=m["mezzo"] + 1, viaggio=m["viaggio"] + 1, fermate=[r["ids"][k] for k in seq],
                         sequenza=[0] + seq + [0], km=km, rc=rc, eup=rc / cm.RC_PER_EUP, costo=costo,
                         partenza=t0 + partenza, ritorno=t0 + ritorno))

    # numera i viaggi di ogni mezzo in ordine di partenza (1, 2, ...)
    for chiave in {(g["tipo"], g["mezzo"]) for g in giri}:
        propri = sorted((g for g in giri if (g["tipo"], g["mezzo"]) == chiave), key=lambda g: g["partenza"])
        for k, g in enumerate(propri, 1):
            g["viaggio"] = k
    giri.sort(key=lambda g: (g["tipo"], g["mezzo"], g["viaggio"]))

    eup = sum(g["eup"] for g in giri)
    costo = sum(g["costo"] for g in giri)
    ore = {}
    for g in giri:
        ore[g["tipo"]] = ore.get(g["tipo"], 0) + (g["ritorno"] - g["partenza"]) / 60
    return dict(
        giri=giri,
        costo_eup=costo / eup if eup else float("nan"),
        costo_totale=costo, eup=eup, km=sum(g["km"] for g in giri),
        mezzi_usati={t: len({g["mezzo"] for g in giri if g["tipo"] == t}) for t in ore},
        ore_per_tipo=ore,
        non_servite=[r["ids"][nodi[k]] for k in range(1, n) if k not in servite],
        rete=r,
    )
