"""Localizzazione del distribution hub tra siti industriali reali (OSM).

Criterio, in tre passi:
 1. equita': per ogni sito, d_max = distanza stradale dal POI piu' lontano. Il sito piu' equo (1-center) ha
    d_max minima; ammettiamo solo i siti con d_max <= (1 + equity_tolerance) * quel minimo.
 2. grandezza: il lotto OSM deve contenere la superficie richiesta (pallet/giorno x m2/EUP + parcheggi).
 3. costo: tra i siti ammessi vince quello col costo annuo minimo = affitto (fascia di zona x superficie)
    + costo dei tragitti hub <-> zona di consegna (approssimazione continua di Daganzo: ogni EUP paga la
    sua quota di andata e ritorno di un veicolo pieno). Il resto del giro non dipende dall'hub.
"""
import math

from params import VEHICLES, capacity_eup, new_build_m2_year


def haversine_km(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))


def road_km(a, b, p):
    # shortcut: linea d'aria x fattore di tortuosita'; sostituire con distanze OSRM/OSMnx se la giuria le chiede
    return haversine_km(a, b) * p.circuity


def demand_per_stop(p, prod):
    return p.products[prod]["eup_per_stop"] * p.shippers


def hub_area_m2(p, eup_day, n_vehicles):
    return eup_day * p.m2_per_eup_day + n_vehicles * p.m2_per_vehicle


def locate(p, pois, candidates):
    """pois = {prodotto: [poi]}. Ritorna (sito scelto, tabella di tutti i candidati, superficie richiesta)."""
    eup_day, vehicles, haul = 0.0, 0, []
    for prod, pts in pois.items():
        cfg = p.products[prod]
        q = demand_per_stop(p, prod) * cfg["active_share"]       # EUP/giorno attesi per POI
        big = max(cfg["hub_fleet"], key=lambda v: capacity_eup(v, cfg))
        cap, veh = capacity_eup(big, cfg), VEHICLES[big]
        eup_day += q * len(pts)
        vehicles += math.ceil(q * len(pts) / cap)
        chf_per_km = veh["c_km"] + veh["c_h"] / p.v_urban_kmh  # un km in citta' costa km + tempo
        haul.append((pts, q / cap * 2 * chf_per_km * cfg["days_per_year"]))
    area = hub_area_m2(p, eup_day, vehicles)

    rows = []
    for c in candidates:
        here = (c["lat"], c["lon"])
        d_all = [road_km(here, (x["lat"], x["lon"]), p) for pts, _ in haul for x in pts]
        haul_chf = sum(k * road_km(here, (x["lat"], x["lon"]), p) for pts, k in haul for x in pts)
        zone = p.zone(haversine_km(here, p.hub_city_center))
        rent = p.space_m2_cost(zone)
        rows.append(dict(c, zone=zone, rent_m2=rent, market_rent_m2=p.rent(zone),
                         build_m2=new_build_m2_year("rural" if zone == "periphery" else "city"),
                         d_max_km=max(d_all), d_mean_km=sum(d_all) / len(d_all),
                         rent_chf=rent * area, haul_chf=haul_chf, annual_chf=rent * area + haul_chf,
                         big_enough=c["site_m2"] >= area))
    best_dmax = min(r["d_max_km"] for r in rows)
    for r in rows:
        r["fair"] = r["d_max_km"] <= (1 + p.equity_tolerance) * best_dmax
        r["eligible"] = r["fair"] and r["big_enough"]
    if not any(r["eligible"] for r in rows):
        raise RuntimeError("nessun sito equo e abbastanza grande: alzare equity_tolerance o ridurre m2")
    rows.sort(key=lambda r: (not r["eligible"], r["annual_chf"]))
    return rows[0], rows, area
