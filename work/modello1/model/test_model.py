"""Self-check: python model/test_model.py"""
from hub import haversine_km, locate
from osm import _area_m2
from params import PRODUCTS, STAFF_COST_H, VEHICLES, Params, capacity_eup, new_build_m2_year
from vrp import solve

p = Params()
# Zurigo HB -> Berna ~95 km in linea d'aria
assert 94 < haversine_km((47.3779, 8.5403), (46.9490, 7.4391)) < 97
# quadrato di ~100 m di lato
sq = [dict(lat=47.0, lon=8.0), dict(lat=47.0009, lon=8.0), dict(lat=47.0009, lon=8.00132), dict(lat=47.0, lon=8.00132)]
assert 9500 < _area_m2(sq) < 10500
# capacita': con i componenti da cantiere (0.5 t/EUP) il peso limita l'e-truck, la superficie il diesel
c, pk = PRODUCTS["construction"], PRODUCTS["parcels"]
assert capacity_eup("e-truck 18t", c) == 13.5 and capacity_eup("diesel truck 18t", c) == 15
assert capacity_eup("e-van 3.5t", pk) == 2 and capacity_eup("e-cargo bike", pk) == 0.5
assert p.zone(1.0) == "inner city" and p.zone(5) == "city edge" and p.zone(20) == "periphery"
assert p.rent("city edge") == 130
# derivati dal Data Pack: personale 36.5 CHF/h, nuova costruzione ~149 rurale / ~156 citta'
assert abs(STAFF_COST_H - 36.52) < 0.01
assert 148 < new_build_m2_year("rural") < 150 and 155 < new_build_m2_year("city") < 158
# un movimento a costo pieno resta nella forchetta A escluso affitto [CST 4]: 3.45-7.30 CHF/EUP
assert 3.45 <= p.handling_cost_move(0, p.min_per_move) <= 7.30
# tour calculator d'esempio [CST 2]: e-truck 60 km, 8 h, 12 pallet = 71.27 CHF/pallet
v = VEHICLES["e-truck 18t"]
assert abs((v["c_km"] * 60 + v["c_h"] * 8) / 12 - 71.27) < 0.01

# hub: con due POI simmetrici vince il candidato in mezzo, non quello sbilanciato
pois = {"parcels": [dict(lat=47.37, lon=8.50, name=""), dict(lat=47.37, lon=8.58, name="")]}
cands = [dict(id="mid", name="", lat=47.37, lon=8.54, site_m2=10**6),
         dict(id="side", name="", lat=47.37, lon=8.505, site_m2=10**6)]
assert locate(p, pois, cands)[0]["id"] == "mid"

# VRP: 2 clienti da 1 unita', capacita' 1 -> servono 2 veicoli, nessuno scartato
d = [[0, 1, 1], [1, 0, 2], [1, 2, 0]]
t = [[0, 300, 300], [300, 0, 600], [300, 600, 0]]
fleet = [dict(name="e-van 3.5t", cap=1, fixed_cost=10, earliest_s=0)] * 3
routes, unserved = solve(d, t, [0, 1, 1], [(0, 86400)] * 3, [0, 60, 60], fleet, 9 * 3600, seconds=1)
assert len(routes) == 2 and not unserved
print("ok")
