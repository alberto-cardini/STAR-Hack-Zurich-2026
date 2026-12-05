"""Confronto per EUP: catena CST (funicolare -> hub -> ultimo miglio) contro camion diretto dal consolidation hub.

Ogni voce del Data Pack entra in una delle due basi (mai sommate fra loro, regola 6):
  COST : tariffe ASTAG, +25% notturno di legge, congestione e carburante, handling A con personale lohncheck,
         spazio in affitto o costruzione, colonnine, refrigerato +20%.
  PRICE: le stesse ore veicolo con il +50% fuori orario Citytrans, tutti i supplementi Swiss Post Cargo,
         handling Citytrans 7 CHF/movimento, goods receipt, piece picking, personale 94 CHF/h, affitto di mercato.
"""
import random

from hub import demand_per_stop, hub_area_m2, road_km
from params import (COLD_STORAGE_MIN, DRIVER_SHARE_OF_HOURLY, HANDLING_B, NIGHT_END_H, NIGHT_SUPPLEMENT_COST, STAFF, STAFF_COST_H,
                    SURCHARGES as S, SYSTEM, VEHICLES, capacity_eup)
from vrp import solve


def active_stops(p, prod, pts):
    """Cantieri attivi oggi: campione fisso (seed) cosi' gli scenari restano confrontabili."""
    k = max(1, round(p.products[prod]["active_share"] * len(pts)))
    return list(pts) if k >= len(pts) else random.Random(42).sample(pts, k)


def restock_waves(p, prod, pts):
    """Restock EXTRA: consegne che oggi non si fanno e che la funicolare rende possibili.
    La giornata (restock_hours) e' divisa in `restocks` fasce uguali; in ognuna la richiesta arriva a un'ora
    casuale, e ogni farmacia chiede 1 roll container con probabilita' restock_prob. Seed fisso: scenari riproducibili.
    shortcut: oltre ~3 onde le finestre di 3 h si sovrappongono; il nolo e' pagato a ore per giro (corretto), ma la
    flotta (max per tipo fra le onde) e i parcheggi possono essere sottostimati. Contare i veicoli in parallelo se serve."""
    waves, (t0, t1) = [], p.products[prod].get("restock_hours", p.restock_hours)   # fascia per prodotto se indicata
    slot = (t1 - t0) / max(1, p.restocks)
    for k in range(p.restocks):
        rng = random.Random(1000 * p.restocks + k)
        t_h = t0 + slot * k + rng.uniform(0, max(0.0, slot - p.restock_deadline_h))
        stops = [(x, p.products[prod]["unit_eup"]) for x in pts if rng.random() < p.restock_prob]
        waves.append(dict(t_h=t_h, stops=stops))
    return waves


def run_chain(p, prod, pts, hub_xy, road, wave=None):
    """Un giro di consegne. wave=None: giro grosso del mattino; altrimenti un restock extra (t_h, stops),
    solo catena CST: la merce parte alla richiesta, fa la funicolare e la sosta in hub, poi il giro."""
    cfg = p.products[prod]
    names = cfg["road_fleet"] if road else cfg["hub_fleet"]
    caps = {v: capacity_eup(v, cfg) for v in names}
    if wave is None:
        requests = [(x, demand_per_stop(p, prod)) for x in active_stops(p, prod, pts)]
        win_h, ready_h, services = cfg["window"], 0.0, cfg["services"]
    else:
        requests = wave["stops"]
        win_h = (wave["t_h"], wave["t_h"] + p.restock_deadline_h)
        ready_h = wave["t_h"] + funicular_min(p) / 60 + p.hub_dwell_min / 60
        services = []
    # unita' intere da mezzo EUP (= 1 roll container) per il solver; consegne oltre la capacita' vengono divise
    stops, max_u = [], round(2 * max(caps.values()))
    for x, q in requests:
        left = round(q * 2)
        while left > 0:
            stops.append((x, min(left, max_u)))
            left -= min(left, max_u)

    xy = [None] + [(x["lat"], x["lon"]) for x, _ in stops]
    n = len(xy)
    dist = [[0.0] * n for _ in range(n)]
    hours = [[0.0] * n for _ in range(n)]
    for i in range(1, n):
        for j in range(i + 1, n):
            dist[i][j] = dist[j][i] = road_km(xy[i], xy[j], p)
            hours[i][j] = hours[j][i] = dist[i][j] / p.v_urban_kmh
        if road:  # autostrada fino all'ingresso in citta', poi traffico urbano
            urb = road_km(p.city_entry, xy[i], p)
            dist[0][i] = dist[i][0] = p.road_haul_km + urb
            hours[0][i] = hours[i][0] = p.road_haul_km / p.v_highway_kmh + urb / p.v_urban_kmh
        else:
            dist[0][i] = dist[i][0] = road_km(hub_xy, xy[i], p)
            hours[0][i] = hours[i][0] = dist[0][i] / p.v_urban_kmh
    time_s = [[round(h * 3600) for h in row] for row in hours]
    demand = [0] + [u for _, u in stops]
    win = (round(win_h[0] * 3600), round(win_h[1] * 3600))
    windows = [(0, 24 * 3600)] + [win] * (n - 1)
    service = [0] + [round((cfg["service_fixed_min"] + cfg["service_min_per_eup"] * u / 2) * 60) for _, u in stops]

    # limite superiore: un veicolo per fermata (i carichi parziali frammentano la capacita');
    # il costo fisso per veicolo spinge il solver a usarne il meno possibile.
    # shortcut: un solo giro per veicolo al giorno; aggiungere multi-trip se la finestra si allarga.
    fleet = [dict(name=v, cap=round(2 * caps[v]), fixed_cost=VEHICLES[v]["c_h"] * p.vehicle_prep_h,
                  earliest_s=round(max(ready_h, night_ban_h(p, v, cfg)) * 3600))
             for v in names for _ in range(n - 1)]
    routes, unserved = solve(dist, time_s, demand, windows, service, fleet,
                             round(p.max_shift_h * 3600), p.solver_seconds)
    for r in routes:
        r["services"] = services
        r["eup"] = sum(demand[nd] for nd in r["nodes"]) / 2
        r["service_min"] = [service[nd] / 60 for nd in r["nodes"]]
        r["units"] = [demand[nd] for nd in r["nodes"]]
    eup = sum(r["eup"] for r in routes)
    # lead time: mattino dalla partenza del veicolo (la funicolare si aggiunge dopo); restock dalla richiesta
    lead = sum((a - (r["start_s"] if wave is None else wave["t_h"] * 3600)) / 60 * demand[nd] / 2
               for r in routes for nd, a in zip(r["nodes"], r["arrivals_s"])) / eup
    return dict(routes=routes, xy=xy, unserved=len(unserved), eup=eup, lead_min=lead,
                km=sum(r["km"] for r in routes), co2=sum(VEHICLES[r["vehicle"]]["co2_km"] * r["km"] for r in routes),
                vehicles={v: sum(r["vehicle"] == v for r in routes) for v in {r["vehicle"] for r in routes}})


def night_ban_h(p, vehicle, cfg):
    """Ora da cui un veicolo puo' partire. Divieto notturno 22-05 per i veicoli > 3.5 t [CST 1], salvo i prodotti
    esenti: VRV art. 91a cpv. 1 lett. g (alimenti con data di consumo <= 30 giorni) e lett. i (beni deperibili
    entro 24 h, dal 1.7.2026). Farmaci, pacchi e merce a lunga conservazione non sono esenti."""
    return p.heavy_earliest_h if VEHICLES[vehicle]["heavy"] and not cfg.get("night_ban_exempt") else 0.0


def origin_handling(p, night_share):
    """Carico nel container CST alla stazione di partenza: la '+1 handling' del consolidation hub (handbook, regola 5).
    0 minuti = non contato (base attuale); la sensitivita' lo accende."""
    return p.handling_cost_move(night_share, p.origin_handling_min) if p.origin_handling_min else 0.0


def funicular_min(p):
    """[CST 5] 50 km a 10 m/s = 83 minuti."""
    return p.road_haul_km * 1000 / SYSTEM["speed_ms"] / 60


def vehicle_cost(p, r, cfg, night_rate):
    """Costo di un giro: km + ore (prep inclusa) + supplemento notturno sulle ore prima delle 06 + refrigerato."""
    v = VEHICLES[r["vehicle"]]
    start_h = r["start_s"] / 3600 - p.vehicle_prep_h
    night_h = max(0.0, min(NIGHT_END_H, start_h + r["span_h"] + p.vehicle_prep_h) - max(0.0, start_h))
    base = v["c_km"] * r["km"] + v["c_h"] * (r["span_h"] + p.vehicle_prep_h) + night_rate * v["c_h"] * night_h
    return base * vehicle_chill(cfg)


def vehicle_chill(cfg):
    """[CST 1] veicolo refrigerato +20%. GDP farmaci: tutto il veicolo e' a temperatura controllata.
    Senza obbligo GDP si paga solo la quota refrigerata (shortcut: in realta' il veicolo e' o non e' frigo)."""
    return 1 + S["chilled"] * (1.0 if cfg["temp_vehicle"] else cfg["chilled_share"])


def freight(p, chain, cfg, basis):
    """Nolo di una catena di veicoli nella base indicata, piu' i supplementi % sul nolo."""
    total = 0.0
    for r in chain["routes"]:
        v = VEHICLES[r["vehicle"]]
        # COST: +25% di legge sul solo salario autista; PRICE: +50% Citytrans sull'intera tariffa oraria
        night = NIGHT_SUPPLEMENT_COST * DRIVER_SHARE_OF_HOURLY if basis == "cost" else S["off_hours"]
        c = vehicle_cost(p, r, cfg, night)
        pct = S["congestion"] + (S["fuel_diesel"] if v["diesel"] else 0)
        if basis == "price" and cfg["pallet_exchange"]:
            pct += S["pallet_exchange"]
        total += c * (1 + pct)
    return total


def shipment_charges(p, chain, cfg, shippers, stop_eup):
    """PRICE: supplementi Swiss Post Cargo per spedizione. Una spedizione = un mittente a una fermata.
    Una fermata divisa su piu' veicoli paga i supplementi per spedizione una volta sola (quota per carico);
    l'attesa invece si paga a ogni visita."""
    out = dict(services=0.0, waiting=0.0, dangerous=0.0, floor=0.0)
    for r in chain["routes"]:
        per_ship_freight = freight(p, dict(routes=[r]), cfg, "price") / max(1e-9, r["eup"] / stop_eup * shippers)
        for units, svc_min in zip(r["units"], r["service_min"]):
            t = units / 2 * cfg["t_per_eup"]
            ships = shippers * units / 2 / stop_eup
            out["waiting"] += max(0.0, svc_min - S["waiting_free_min_per_t"] * t) / 60 * S["waiting_h"]
            out["floor"] += ships * cfg["floor_share"] * max(S["floor_min"], S["floor_per_100kg"] * t / ships * 10)
            out["services"] += ships * sum(S[s] for s in r["services"])
            dg = min(S["dangerous_max"], max(S["dangerous_min"], S["dangerous"] * per_ship_freight))
            out["dangerous"] += ships * cfg["dangerous_share"] * dg
    return out


def compare(p, prod, pts, hub_row):
    cfg = p.products[prod]
    hub_xy = (hub_row["lat"], hub_row["lon"])
    h = run_chain(p, prod, pts, hub_xy, road=False)
    r = run_chain(p, prod, pts, hub_xy, road=True)
    h["lead_min"] += funicular_min(p) + h["eup"] / SYSTEM["per_hour_dir"] * 60 / 2 + p.hub_dwell_min
    eup, days, night = h["eup"], cfg["days_per_year"], cfg["hub_night_share"]

    # ---- restock extra: solo catena CST; i veicoli del mattino si riusano (flotta = massimo per tipo)
    rs = dict(eup=0.0, ships=0, freight=0.0, lead=0.0, unserved=0, km=0.0, co2=0.0)
    h["waves"] = []   # per la demo: (ora di arrivo in hub, [(partenza giro, EUP)])
    fleet = dict(h["vehicles"])
    for w in restock_waves(p, prod, pts):
        hw = run_chain(p, prod, pts, hub_xy, False, w)
        rs["freight"] += freight(p, hw, cfg, "cost")
        rs["eup"] += hw["eup"]
        rs["ships"] += len(w["stops"]) - hw["unserved"]
        rs["lead"] += hw["lead_min"] * hw["eup"]
        rs["unserved"] += hw["unserved"]
        rs["km"] += hw["km"]
        rs["co2"] += hw["co2"]
        h["waves"].append((w["t_h"] + funicular_min(p) / 60,
                           [(rt["start_s"] / 3600, rt["eup"]) for rt in hw["routes"]]))
        for v, k in hw["vehicles"].items():
            fleet[v] = max(fleet.get(v, 0), k)
    n_veh = sum(h["vehicles"].values())
    n_ev = sum(n for v, n in fleet.items() if not VEHICLES[v]["diesel"])
    # spazio: l'hub contiene il picco (giro del mattino, l'onda piu' grande), ma mai piu' di quanto la
    # funicolare scarica in un'ora [CST 5]. Lo spazio libero non si valorizza (decisione del team).
    area = hub_area_m2(p, min(eup, SYSTEM["per_hour_dir"] * SYSTEM["eup_per_container"]), n_veh)
    shipments_day = len(active_stops(p, prod, pts)) * p.shippers
    chill = 1 + S["chilled"] * cfg["chilled_share"]

    # ---- COST basis
    handling_cost = (p.handling_cost_move(night, p.unload_min_per_container) / SYSTEM["eup_per_container"]
                     + p.handling_cost_move(night, p.min_per_move) + origin_handling(p, night)) * chill
    cold_extra = cfg["chilled_share"] * max(0.0, COLD_STORAGE_MIN - hub_row["rent_m2"])
    space_cost = (area * (hub_row["rent_m2"] + cold_extra) + n_ev * p.charger_chf_year) / (eup * days)
    road_cost = freight(p, r, cfg, "cost") / r["eup"]
    lm_cost = freight(p, h, cfg, "cost") / eup
    cool_box = cfg["chilled_share"] * cfg["cool_box_chf_eup"]   # solo catena CST (funicolare non refrigerata)
    # squadra minima: il personale costa almeno hub_min_crew persone per tutte le ore di apertura.
    # Il personale "a minuti" e' gia' nell'handling: qui si aggiunge solo la differenza.
    min_per_eup = p.unload_min_per_container + p.min_per_move
    m0, m1 = p.morning_ops_h
    m_night_h = max(0.0, min(m1, NIGHT_END_H) - m0)
    crew_morning = p.hub_min_crew * STAFF_COST_H * ((m1 - m0) + NIGHT_SUPPLEMENT_COST * m_night_h)
    crew_extra_morning = max(0.0, crew_morning - eup * min_per_eup / 60 * STAFF_COST_H * (1 + NIGHT_SUPPLEMENT_COST * night))
    crew_morning_eup = crew_extra_morning / eup
    crew_morning_price_eup = crew_extra_morning / STAFF_COST_H * STAFF["market_h"] / eup
    vf = vehicle_chill(cfg)

    # ---- PRICE basis
    off = 1 + S["off_hours"] * night
    gr = sum(HANDLING_B["goods_receipt"]) / 2 * p.order_lines_per_shipment * shipments_day / eup
    pick = (HANDLING_B["pick_first"] + HANDLING_B["pick_next"] * (cfg["picks_per_eup"] - 1)
            if cfg["picks_per_eup"] else 0.0)
    unload_price = STAFF["market_h"] * p.unload_min_per_container / 60   # nessuna tariffa di mercato: tempo x 94
    handling_price = (unload_price + HANDLING_B["move"]) * off * chill + gr + pick
    market_rent = p.rent(hub_row["zone"]) + cold_extra
    space_price = (area * market_rent + n_ev * p.charger_chf_year) / (eup * days)
    q = demand_per_stop(p, prod)
    sr, sh = shipment_charges(p, r, cfg, p.shippers, q), shipment_charges(p, h, cfg, p.shippers, q)
    road_price = (freight(p, r, cfg, "price") + sum(sr.values())) / r["eup"]
    lm_price = (freight(p, h, cfg, "price") + sum(sh.values())) / eup

    # ---- restock: guadagno netto COST = ricavo - (ultimo miglio + handling diurno + box isotermici).
    # Niente spazio in piu' (passano dall'hub senza sosta lunga). Il main haul si paga dopo, sul margine totale.
    rs_handling = (p.handling_cost_move(0, p.unload_min_per_container) / SYSTEM["eup_per_container"]
                   + p.handling_cost_move(0, p.min_per_move) + origin_handling(p, 0)) * chill
    rs_revenue = rs["ships"] * cfg.get("restock_fee_chf", p.restock_fee_chf)   # ricavo per prodotto se indicato
    rh = cfg.get("restock_hours", p.restock_hours)
    day_h = (rh[1] + p.restock_ops_extra_h - rh[0]) if p.restocks else 0.0
    rs_crew_extra = max(0.0, p.hub_min_crew * day_h * STAFF_COST_H - rs["eup"] * min_per_eup / 60 * STAFF_COST_H)
    rs_cost = rs["freight"] + rs["eup"] * (rs_handling + cool_box) + rs_crew_extra
    rs_gain = rs_revenue - rs_cost

    # ---- flotta [CST 2] e personale [CST 8]
    capex = sum(VEHICLES[v]["price"] * k for v, k in fleet.items())
    km_use = max((rt["km"] * days / VEHICLES[rt["vehicle"]]["km_y"] for rt in h["routes"]), default=0)
    staff_h_day = (eup + rs["eup"]) * (p.unload_min_per_container + p.min_per_move) / 60

    out = dict(
        product=prod, shippers=p.shippers, eup_per_stop=demand_per_stop(p, prod),
        active_share=cfg["active_share"], stops=len(active_stops(p, prod, pts)), eup_day=eup,
        # COST
        road_eup=road_cost, lastmile_eup=lm_cost, handling_eup=handling_cost, hub_space_eup=space_cost,
        cool_box_eup=cool_box,
        hub_crew_extra_eup=crew_morning_eup, restock_crew_extra_day=rs_crew_extra,
        max_main_haul_eup=road_cost - lm_cost - handling_cost - space_cost - cool_box - crew_morning_eup,
        # PRICE
        road_price_eup=road_price, lastmile_price_eup=lm_price, handling_price_eup=handling_price,
        hub_space_price_eup=space_price,
        max_main_haul_price_eup=road_price - lm_price - handling_price - space_price - cool_box - crew_morning_price_eup,
        # catena del freddo (COST), gia' inclusa nelle voci sopra: qui solo per mostrarla
        cold_road_vehicle_eup=road_cost * (1 - 1 / vf), cold_hub_vehicle_eup=lm_cost * (1 - 1 / vf),
        cold_handling_eup=handling_cost * (1 - 1 / chill),
        cold_space_eup=area * cold_extra / (eup * days),
        service_premium_eup=sr["services"] / r["eup"],          # WTP: quanto paga oggi il mittente per la finestra
        road_waiting_eup=sr["waiting"] / r["eup"], road_dangerous_eup=sr["dangerous"] / r["eup"],
        # tempi
        road_lead_min=r["lead_min"], hub_lead_min=h["lead_min"],
        # restock extra
        restocks=p.restocks, restock_ships_day=rs["ships"], restock_eup_day=rs["eup"],
        restock_revenue_day=rs_revenue, restock_cost_day=rs_cost, restock_gain_day=rs_gain,
        restock_cost_ship=rs_cost / rs["ships"] if rs["ships"] else 0.0,
        restock_lead_min=rs["lead"] / rs["eup"] if rs["eup"] else 0.0,
        restock_unserved=rs["unserved"],
        funicular_eup_day=eup + rs["eup"],
        funicular_containers_day=(eup + rs["eup"]) / SYSTEM["eup_per_container"],
        funicular_share_pct=100 * (eup + rs["eup"]) / SYSTEM["per_day"],
        # pubblico
        road_co2_kg_eup=r["co2"] / r["eup"], hub_co2_kg_eup=h["co2"] / eup,
        # emissioni al giorno (solo calcolate): giro diretto, giro CST del mattino, restock (solo CST, oggi non esistono)
        road_co2_kg_day=r["co2"], hub_co2_kg_day=h["co2"], restock_co2_kg_day=rs["co2"],
        road_trucks=sum(r["vehicles"].values()), road_vehicles=str(r["vehicles"]), hub_vehicles=str(fleet),
        hub_heavy_vehicles=sum(n for v, n in fleet.items() if VEHICLES[v]["heavy"]),
        # operativo
        hub_area_m2=area,
        hub_staff_fte=max(staff_h_day, p.hub_min_crew * ((m1 - m0) + day_h)) * days / STAFF["hours_year"],
        hub_staff_cost_check_eup=STAFF_COST_H * (p.unload_min_per_container + p.min_per_move) / 60,
        fleet_capex_chf=capex, max_fleet_km_use_pct=100 * km_use,
        unserved=h["unserved"] + r["unserved"],
    )
    # margine giornaliero = risparmio sul giro del mattino + guadagno netto dei restock extra.
    # E' il budget massimo al giorno per la funicolare; diviso per tutti i pallet trasportati da' il max per EUP.
    out["morning_margin_day_chf"] = out["max_main_haul_eup"] * eup
    out["margin_day_chf"] = out["morning_margin_day_chf"] + rs_gain
    out["max_main_haul_all_eup"] = out["margin_day_chf"] / (eup + rs["eup"])
    return out, h, r


def food_on_shared_fleet(p, ph_pts, food_pts, hub_row, ph_morning):
    """Alimenti freschi in parallelo alle farmacie, per riempire la funicolare.
    Un solo VRPTW del mattino: le farmacie le serve solo la flotta A (i veicoli del giro farmacie, gia' pagati);
    gli alimenti salgono sulla flotta A se c'e' posto, altrimenti sulla flotta B dedicata (e-truck refrigerati).
    Costo alimenti = costo del giro congiunto - costo del giro farmacie da solo (incrementale)."""
    ph, fd = p.products["pharmacy"], p.products["food"]
    hub_xy = (hub_row["lat"], hub_row["lon"])
    a_names = [v for v, k in ph_morning["vehicles"].items() for _ in range(k)]

    def cap(v):  # carico misto: vale la capacita' piu' prudente fra i due prodotti
        return min(capacity_eup(v, ph), capacity_eup(v, fd))

    max_u = round(2 * max(cap(v) for v in a_names + fd["hub_fleet"]))
    jobs = []   # (poi, unita' da mezzo EUP, prodotto)
    for prod, pts in (("pharmacy", active_stops(p, "pharmacy", ph_pts)), ("food", active_stops(p, "food", food_pts))):
        for x in pts:
            left = round(demand_per_stop(p, prod) * 2)
            while left > 0:
                jobs.append((x, min(left, max_u), prod))
                left -= min(left, max_u)

    xy = [hub_xy] + [(x["lat"], x["lon"]) for x, _, _ in jobs]
    n = len(xy)
    dist = [[road_km(xy[i], xy[j], p) if i != j else 0.0 for j in range(n)] for i in range(n)]
    time_s = [[round(d / p.v_urban_kmh * 3600) for d in row] for row in dist]
    cfgs = [None] + [p.products[prod] for _, _, prod in jobs]
    demand = [0] + [u for _, u, _ in jobs]
    windows = [(0, 24 * 3600)] + [(round(c["window"][0] * 3600), round(c["window"][1] * 3600)) for c in cfgs[1:]]
    service = [0] + [round((c["service_fixed_min"] + c["service_min_per_eup"] * u / 2) * 60)
                     for c, u in zip(cfgs[1:], demand[1:])]

    def earliest(v, cfg):
        return round(night_ban_h(p, v, cfg) * 3600)

    # flotta A = veicoli farmacie: il farmaco non e' esente, quindi il carico misto resta sotto divieto (prudente)
    fleet = [dict(name=v, cap=round(2 * cap(v)), fixed_cost=0.0, earliest_s=earliest(v, ph)) for v in a_names]
    food_u = sum(u for _, u, prod in jobs if prod == "food")
    for v in fd["hub_fleet"]:
        copies = min(sum(prod == "food" for _, _, prod in jobs), 2 * round(food_u / (2 * cap(v))) + 2)
        fleet += [dict(name=v, cap=round(2 * cap(v)), fixed_cost=VEHICLES[v]["c_h"] * p.vehicle_prep_h,
                       earliest_s=earliest(v, fd))] * copies
    n_a = len(a_names)
    allowed = [None] + [list(range(n_a)) if prod == "pharmacy" else None for _, _, prod in jobs]
    routes, unserved = solve(dist, time_s, demand, windows, service, fleet,
                             round(p.max_shift_h * 3600), p.solver_seconds, allowed)

    food_on = dict(A=0, B=0)
    for r in routes:
        r["eup"] = sum(demand[nd] for nd in r["nodes"]) / 2
        food_on["A" if r["index"] < n_a else "B"] += sum(demand[nd] for nd in r["nodes"] if jobs[nd - 1][2] == "food") / 2
    food_eup = food_on["A"] + food_on["B"]
    b_fleet = {}
    for r in routes:
        if r["index"] >= n_a:
            b_fleet[r["vehicle"]] = b_fleet.get(r["vehicle"], 0) + 1
    days = fd["days_per_year"]

    # ---- costi alimenti (COST), tutti incrementali rispetto alle sole farmacie
    lm = (freight(p, dict(routes=routes), fd, "cost") - freight(p, ph_morning, ph, "cost")) / food_eup
    chill = 1 + S["chilled"] * fd["chilled_share"]
    handling = (p.handling_cost_move(fd["hub_night_share"], p.unload_min_per_container)
                + p.handling_cost_move(fd["hub_night_share"], p.min_per_move)
                + origin_handling(p, fd["hub_night_share"])) * chill
    n_b = sum(b_fleet.values())
    cold_rent = max(hub_row["rent_m2"], COLD_STORAGE_MIN)   # tutto in cella fredda [CST 3]
    space = (hub_area_m2(p, food_eup, n_b) * cold_rent + n_b * p.charger_chf_year) / (food_eup * days)
    cover = fd["chilled_share"] * fd["cool_box_chf_eup"]
    road = run_chain(p, "food", food_pts, hub_xy, road=True)
    # per la demo: ogni giro del mattino con partenza e pallet di farmacie / alimenti
    profile = [(r["start_s"] / 3600,
                sum(demand[nd] for nd in r["nodes"] if jobs[nd - 1][2] == "pharmacy") / 2,
                sum(demand[nd] for nd in r["nodes"] if jobs[nd - 1][2] == "food") / 2) for r in routes]
    road_eup = freight(p, road, fd, "cost") / road["eup"]
    return dict(
        profile=profile,
        food_stops=len(active_stops(p, "food", food_pts)), food_eup_day=food_eup,
        food_on_pharmacy_fleet_eup=food_on["A"], food_on_dedicated_fleet_eup=food_on["B"],
        dedicated_fleet=str(b_fleet), unserved=len(unserved),
        lastmile_incr_eup=lm, handling_eup=handling, cold_space_eup=space, cover_eup=cover,
        road_eup=road_eup, road_trucks=sum(road["vehicles"].values()),
        max_main_haul_eup=road_eup - lm - handling - space - cover,
        road_co2_kg_day=road["co2"],
        hub_co2_kg_day=sum(VEHICLES[r["vehicle"]]["co2_km"] * r["km"] for r in routes) - ph_morning["co2"],
    )
