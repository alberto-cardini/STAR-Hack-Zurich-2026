"""Tutti i parametri del modello. Ogni valore porta la fonte: [CST <foglio>] = Data Pack, [ASS] = nostra assunzione.

Due basi, mai mescolate (regola 6 del handbook):
  COST  = costi pieni: tariffe ASTAG, handling A (personale da salario lohncheck), affitti/costruzione.
          -> TCO e max main haul ufficiale.
  PRICE = prezzi di mercato con margine: Citytrans, Swiss Post Cargo, personale 94 CHF/h.
          -> quanto il mercato paga oggi, cioe' quanto CST puo' farsi pagare e la matrice WTP.
"""
from dataclasses import dataclass, field

# ---------------------------------------------------------------- veicoli [CST 1_Road_Baseline, 2_Vehicle_Costs]
# floor_eup [ASS]. Il c_h include gia' l'autista.
# co2_km = kg CO2-eq per km, ciclo di vita (diretto + catena energetica + manutenzione + veicolo + fine vita + strada).
#   Furgone diesel: 0.38 [CST 8]. Gli altri: mobitool v3.1 (2025-04-08) come chiede [CST 8], g/tkm x carico di
#   riferimento mobitool (t), trasporto merci <150 km, EURO-6 / BEV 2020. Per gli elettrici la catena energetica
#   del mix svizzero e' sostituita dal mix ewz di Zurigo 0.017 kg/kWh [CST 8] x consumo mobitool (kWh/km).
#   Solo calcolate, non entrano nell'ottimizzazione dei giri.
VEHICLES = {
    "diesel van 3.5t":  dict(c_km=0.49, c_h=67.51, payload_t=0.85, price=82000, life_y=5, km_y=40000, h_y=2000,
                             floor_eup=4, diesel=True, heavy=False, co2_km=0.38),            # [CST 8] (mobitool: 1086.9 g/tkm x 0.35 t)
    "e-van 3.5t":       dict(c_km=0.48, c_h=69.02, payload_t=0.85, price=102000, life_y=5, km_y=40000, h_y=2000,
                             floor_eup=4, diesel=False, heavy=False, co2_km=0.1416),         # (516.3 - 124.9 g/tkm) x 0.35 t + 0.27 kWh/km x ewz
    "diesel truck 18t": dict(c_km=1.36, c_h=90.92, payload_t=8.0, price=215000, life_y=10, km_y=52000, h_y=2000,
                             floor_eup=15, diesel=True, heavy=True, co2_km=0.9895),          # 324.4 g/tkm x 3.05 t
    "e-truck 18t":      dict(c_km=1.23, c_h=97.68, payload_t=6.8, price=385000, life_y=10, km_y=52000, h_y=2000,
                             floor_eup=15, diesel=False, heavy=True, co2_km=0.2178),         # (113.2 - 46.9) x 3.05 + 0.926 kWh/km x ewz
    "diesel semi 40t":  dict(c_km=1.80, c_h=93.01, payload_t=26, price=236000, life_y=10, km_y=78000, h_y=2000,
                             floor_eup=33, diesel=True, heavy=True, co2_km=1.6845),          # 190.8 g/tkm x 8.83 t
    "e-semi 40t":       dict(c_km=1.71, c_h=101.62, payload_t=24, price=456000, life_y=10, km_y=78000, h_y=2000,
                             floor_eup=33, diesel=False, heavy=True, co2_km=0.5684),         # (88.7 - 27.3) x 8.83 + 1.559 kWh/km x ewz
    # e-cargo bike: tutto [ASS] (il Data Pack lo lascia a noi). Rider 28 CHF/h lordo x 1.19 sociali [CST 8] = 33.3,
    # + bici 12'000 CHF su 3 anni e 2000 h = 2 CHF/h, + rimorchio/manutenzione 4.7 -> 40 CHF/h; 0.05 CHF/km.
    "e-cargo bike":     dict(c_km=0.05, c_h=40.0, payload_t=0.25, price=12000, life_y=3, km_y=8000, h_y=2000,
                             floor_eup=0.5, diesel=False, heavy=False, co2_km=0.0116),       # mobitool cargo bike: (12.77 - 1.36) g + 0.0096 kWh/km x ewz
}

# ---------------------------------------------------------------- supplementi road [CST 1_Road_Baseline]
SURCHARGES = dict(
    congestion=0.0728,          # % del nolo, costo reale del traffico -> entra anche in COST
    fuel_diesel=0.08,           # % del nolo, solo diesel -> entra anche in COST
    advance_notice=5,           # CHF/ordine
    appointment=5,              # CHF/ordine
    slot_booking=20,            # CHF/ordine
    by_0800=80, by_1000=50, by_1200=30,   # CHF/spedizione
    fixed_time_30min=80,        # CHF/spedizione
    window_2h=50,               # CHF/spedizione
    floor_per_100kg=20, floor_min=30,     # CHF
    waiting_h=130,              # CHF/h oltre 5 min ogni 1000 kg
    waiting_free_min_per_t=5,   # [CST] riferimento tempi Swiss Post Cargo
    pallet_exchange=0.04,       # % del nolo
    dangerous=0.10, dangerous_min=21, dangerous_max=55,
    off_hours=0.50,             # % della tariffa oraria, ore veicolo e personale (notte, weekend) -> PRICE
    chilled=0.20,               # % della tariffa veicolo
)
NIGHT_SUPPLEMENT_COST = 0.25    # [ASS] LL art. 17b: +25% salario per lavoro notturno temporaneo -> COST
DRIVER_SHARE_OF_HOURLY = 0.60   # [ASS] quota autista nella tariffa oraria ASTAG: il +25% si applica solo a questa
NIGHT_END_H = 6.0               # [ASS] notte 23-06 (LL)

# ---------------------------------------------------------------- spazio [CST 3_Hub_Space]
RENT = {"inner city": (150, 260), "city edge": (110, 150), "periphery": (70, 110)}
COLD_STORAGE_MIN = 200
NEW_BUILD = {  # investimento CHF, superficie lorda m2, quota uso complementare CHF, superficie complementare m2
    "rural": dict(invest=89_500_000, gf_m2=30281, compl_chf=20_450_000, compl_m2=5890),
    "city":  dict(invest=80_280_000, gf_m2=25940, compl_chf=35_760_000, compl_m2=10300),
}
NEW_BUILD_LIFE_Y, NEW_BUILD_RATE = 40, 0.04

# ---------------------------------------------------------------- handling [CST 4_Handling]
HANDLING_A = {  # CHF/EUP, (min, max)
    "personnel": (1.5, 2.5), "equipment": (0.3, 0.8), "energy": (0.1, 0.3), "consumables": (0.05, 0.2),
    "building": (0.8, 2.0), "it": (0.5, 1.5), "admin": (0.4, 1.0), "safety": (0.2, 0.5), "reserve": (0.2, 0.5),
}
HANDLING_B = dict(move=7.0, cross_dock=14.0, goods_receipt=(1.5, 2.5), pick_first=1.5, pick_next=0.5)

# ---------------------------------------------------------------- sistema [CST 5_System]
SYSTEM = dict(eup_per_container=1, rc_per_container=2, cycle_s=2, speed_ms=10, per_hour_dir=1800, per_day=60000)

# ---------------------------------------------------------------- personale [CST 8_Staff_Emissions]
STAFF = dict(gross_year=58300, social=0.19, hours_year=1900, market_h=94.0)
STAFF_COST_H = STAFF["gross_year"] * (1 + STAFF["social"]) / STAFF["hours_year"]   # 36.52 CHF/h
EWZ_KG_KWH = 0.017

# ---------------------------------------------------------------- prodotti, tutto [ASS] salvo dove indicato
PRODUCTS = {
    # Pacchi e lettere della Posta: dalla funicolare all'hub, dall'hub agli uffici postali di Zurigo (i centri di
    # distribuzione della Posta non sono in OpenStreetMap). Mercato postale svizzero 2024: 2.6 mrd invii, di cui
    # 1.6 mrd lettere [PostCom, Rapporto annuale 2024]; il resto (1.0 mrd) = pacchi/CEP + giornali.
    # [ASS] quota citta' di Zurigo 5% (popolazione), 300 giorni; ripartizione del miliardo: 300 mio CEP (tutti gli
    # operatori, import incluso) + 700 mio giornali/riviste. Per roll container (RC = 0.5 EUP): 40 pacchi,
    # 8'000 lettere, 600 giornali. Al giorno: lettere 266'700 -> 17 EUP, pacchi 50'000 -> 625 EUP,
    # giornali 116'700 -> 97 EUP. Totale ~739 EUP/giorno su 36 uffici = ~20.5 EUP per ufficio.
    "parcels": dict(
        osm="post_offices",
        eup_per_stop=20.5,
        unit_eup=0.5,             # roll container di pacchi o di vaschette di lettere
        t_per_eup=0.40,           # RC da ~200 kg
        window=(5.0, 7.0),        # prima della partenza dei postini
        service_fixed_min=5, service_min_per_eup=2,
        active_share=1.0, days_per_year=300,
        hub_fleet=["e-van 3.5t", "e-truck 18t"],
        road_fleet=["diesel truck 18t"],   # 40 t: solo sensitivita', non entra negli uffici di quartiere
        chilled_share=0.0, dangerous_share=0.0, pallet_exchange=False, floor_share=0.0, picks_per_eup=0,
        services=[],              # logistica interna della Posta: nessun supplemento orario
        hub_night_share=1.0,      # smistamento in hub di notte
        night_ban_exempt=False,   # pacchi e lettere non sono esenti dal divieto notturno (da verificare)
    ),
    # Edilizia, SOLO componenti minori: niente cemento, inerti, laterizi, acciaio (sfusi o troppo pesanti per i
    # container). Ferramenta e fissaggi, materiale elettrico, idraulica e sanitari, isolanti in rotoli, sigillanti,
    # vernici, attrezzi e consumabili, DPI: oggi arrivano dai fornitori (Würth, Debrunner Acifer, Sanitas Troesch...)
    # con furgoni o camion leggeri. Tutto [ASS].
    "construction": dict(
        osm="construction",
        eup_per_stop=1.0,         # 2 roll container o mezzi pallet di componenti per cantiere servito al giorno
        unit_eup=0.5,
        t_per_eup=0.50,           # merce densa (viti, raccordi, cavi): ~250 kg per RC
        window=(6.5, 10.0),       # i cantieri aprono alle 07:00, la merce serve entro la mattinata
        service_fixed_min=10, service_min_per_eup=4,   # scarico a mano o con transpallet, firma del capocantiere
        active_share=0.50, days_per_year=250,          # 50% dei 337 cantieri OSM riceve merce in un giorno, lun-ven
        hub_fleet=["e-van 3.5t", "e-truck 18t"],
        road_fleet=["diesel van 3.5t", "diesel truck 18t"],   # oggi furgoni e camion leggeri dei fornitori
        chilled_share=0.0,
        dangerous_share=0.10,     # vernici, solventi, bombole (ADR quantita' limitate)
        pallet_exchange=False, floor_share=0.0, picks_per_eup=0,
        services=["by_1000", "advance_notice"],
        hub_night_share=0.5,      # carico 05:00-07:00
        night_ban_exempt=False,
    ),
    # Ricambi auto per officine e garage: filtri, freni, batterie, olio, pneumatici esclusi (troppo voluminosi).
    # Oggi i grossisti (ESA, Technomag, Derendinger) consegnano con furgoni piu' volte al giorno; qui modelliamo
    # solo la consegna del mattino. Tutto [ASS].
    "auto_parts": dict(
        osm="garages",
        eup_per_stop=0.5,         # 1 roll container di vaschette per officina
        unit_eup=0.5,
        t_per_eup=0.50,           # batterie e olio: ~250 kg per RC
        window=(6.0, 7.5),        # prima dell'apertura dell'officina
        service_fixed_min=5, service_min_per_eup=4,
        active_share=0.80, days_per_year=250,          # 80% delle 117 officine OSM ordina ogni giorno, lun-ven
        hub_fleet=["e-van 3.5t", "e-truck 18t"],
        road_fleet=["diesel van 3.5t", "diesel truck 18t"],
        chilled_share=0.0,
        dangerous_share=0.15,     # batterie, oli, spray
        pallet_exchange=False, floor_share=0.0, picks_per_eup=0,
        services=["by_0800"],
        hub_night_share=1.0,
        night_ban_exempt=False,
        restock_hours=(7.5, 17.0),   # [ASS] le officine aprono presto e chiedono pezzi dopo aver smontato l'auto
        restock_fee_chf=60.0,     # [ASS] consegna urgente in giornata: un'auto ferma in officina vale piu' dei 50 CHF base
    ),
    # Gastronomia (HoReCa): ristoranti, caffe', bar, pub, fast food. Fresco, surgelato e secco dai grossisti
    # food-service (Transgourmet/Prodega, Saviva, Pistor); bevande ESCLUSE (distributori propri, casse pesanti).
    # Carico misto fresco + surgelato + secco: il secco e il surgelato durano piu' di 30 giorni -> non esente dal
    # divieto notturno (VRV 91a lett. g vale solo per i freschi). Tutto [ASS].
    "horeca": dict(
        osm="horeca",
        eup_per_stop=0.5,         # 1 roll container (~150-200 kg) per consegna
        unit_eup=0.5,
        t_per_eup=0.40,
        window=(6.0, 10.0),       # prima della mise en place, cucine aperte dalle 09-10
        service_fixed_min=8, service_min_per_eup=4,    # accesso dal retro, cantina, controllo merce
        # 15% dei 2'580 locali OSM (bbox di Zurigo) servito al giorno via CST: ~40% riceve un grossista in un giorno (2-3 volte a
        # settimana) x ~40% dei volumi dei grossisti che aderisce a CST
        active_share=0.15, days_per_year=300,
        hub_fleet=["e-van 3.5t", "e-truck 18t"],
        road_fleet=["diesel van 3.5t", "diesel truck 18t"],
        chilled_share=0.60,       # fresco 2-8 gradi + surgelato -18: cella fredda in hub, handling +20%
        temp_vehicle=True,        # veicoli multi-temperatura +20% [CST 1]
        cool_box_chf_eup=5.0,     # box isotermici in funicolare: piastre -18 per il surgelato, piu' care dei 3 CHF dei freschi
        dangerous_share=0.0, pallet_exchange=False, floor_share=0.0, picks_per_eup=0,
        services=["by_1000"],
        hub_night_share=1.0,
        night_ban_exempt=False,
    ),
    # Ospedali, case di cura e mense: stessi grossisti, consegna quotidiana piu' grossa e presto (colazione).
    # OSM (bbox di Zurigo): 82 strutture fra ospedali, case di cura e mense (le mense aziendali e scolastiche in OSM mancano quasi tutte).
    # Tutto [ASS].
    "institutions": dict(
        osm="institutions",
        eup_per_stop=1.0,         # media: ospedale ~4 EUP, casa di cura ~0.5 -> ~1 EUP con ~1 ospedale ogni 6 strutture
        unit_eup=0.5,
        t_per_eup=0.40,
        window=(5.5, 8.0),        # la cucina riceve prima della colazione
        service_fixed_min=10, service_min_per_eup=4,   # baia di carico, controllo HACCP
        active_share=1.0, days_per_year=300,           # consegna lun-sab
        hub_fleet=["e-van 3.5t", "e-truck 18t"],
        road_fleet=["diesel van 3.5t", "diesel truck 18t"],
        chilled_share=0.60, temp_vehicle=True, cool_box_chf_eup=5.0,
        dangerous_share=0.0, pallet_exchange=False, floor_share=0.0, picks_per_eup=0,
        services=["by_0800"],
        hub_night_share=1.0,
        night_ban_exempt=False,   # carico misto, come la gastronomia
    ),
    # Farmacie: rifornite dai grossisti (Galexis Niederbipp, Amedis, Voigt) lungo l'asse A1, cioe' a monte del
    # consolidation hub: la merce nasce fuori citta'. Arriva in vaschette (tote) su roll container.
    "pharmacy": dict(
        osm="pharmacies",
        eup_per_stop=0.5,         # 1 roll container (~12-15 vaschette) per farmacia per consegna
        unit_eup=0.5,
        t_per_eup=0.30,           # RC da ~150 kg
        window=(6.0, 8.0),        # prima dell'apertura delle 08:00
        service_fixed_min=5, service_min_per_eup=4,    # consegna, firma, controllo temperatura GDP
        active_share=1.0, days_per_year=300,           # lun-sab, un giro al mattino (il secondo giro e' fuori modello)
        hub_fleet=["e-cargo bike", "e-van 3.5t", "e-truck 18t"],
        road_fleet=["diesel van 3.5t", "diesel truck 18t"],   # oggi i grossisti usano furgoni
        # --- catena del freddo ---
        chilled_share=0.10,       # quota a 2-8 gradi (insuline, vaccini, biologici): area fredda, handling +20%
        temp_vehicle=True,        # GDP: anche il 15-25 gradi viaggia in veicoli a temperatura controllata
                                  # -> +20% tariffa veicolo [CST 1 "chilled vehicle"] su tutti i veicoli, road e hub
        cool_box_chf_eup=8.0,     # solo catena CST: il container della funicolare non e' refrigerato, quindi il
                                  # 2-8 gradi viaggia in box isotermici con piastre eutettiche (riuso, ricondizionamento)
        dangerous_share=0.02,     # disinfettanti alcolici
        pallet_exchange=False, floor_share=0.0, picks_per_eup=0,
        services=["by_0800"],
        hub_night_share=1.0,      # smistamento in hub 03:00-06:00
    ),
    # Alimenti freschi a 2-8 gradi per supermercati e mercati: non per il margine ma per il VOLUME in funicolare.
    # Riusano la catena del freddo delle farmacie. Prodotti lungo il corridoio (latticini, carne, verdura regionali).
    "food": dict(
        osm="food",
        eup_per_stop=2.0,         # 4 RC di freschi al giorno per punto vendita: la quota che passa da CST
        unit_eup=0.5,
        t_per_eup=0.40,           # RC da ~200 kg
        window=(5.0, 7.5),        # prima dell'apertura (07:00-08:00)
        service_fixed_min=10, service_min_per_eup=4,   # ricevimento merce in negozio
        active_share=1.0, days_per_year=300,
        hub_fleet=["e-truck 18t"],                     # flotta B dedicata: e-truck refrigerati (un van = 1 negozio)
        road_fleet=["diesel truck 18t"],
        chilled_share=1.0,        # tutto a 2-8 gradi: cella fredda in hub, handling +20%
        temp_vehicle=True,        # veicoli refrigerati +20% [CST 1]
        cool_box_chf_eup=3.0,     # [ASS] coperture isotermiche per RC sulla funicolare (piu' economiche dei box farmaci)
        dangerous_share=0.0, pallet_exchange=False, floor_share=0.0, picks_per_eup=0,
        services=["by_0800"],
        hub_night_share=1.0,
        shared_with="pharmacy",   # puo' viaggiare sui veicoli delle farmacie (vano multi-temperatura) se c'e' posto
        night_ban_exempt=True,    # VRV art. 91a cpv. 1 lett. g: freschi con data di consumo <= 30 giorni
    ),
}
for _cfg in PRODUCTS.values():  # pacchi e cantieri: nessuna catena del freddo
    _cfg.setdefault("temp_vehicle", False)
    _cfg.setdefault("cool_box_chf_eup", 0.0)


@dataclass
class Params:
    # --- rete e tempi ---
    circuity: float = 1.30            # [ASS] km stradali / linea d'aria, tipico urbano (Ballou et al. 2002: 1.2-1.4)
    v_urban_kmh: float = 20.0         # [ASS] media in citta' incluso traffico, uguale per tutti i veicoli (36 km/h = velocita' della funicolare, non del traffico)
    v_highway_kmh: float = 70.0       # [ASS] camion su A1 inclusi raccordi
    road_haul_km: float = 50.0        # [CST handbook] consolidation hub -> citta'
    city_entry: tuple = (47.3895, 8.4880)   # [ASS] uscita A1 Zurigo-Altstetten
    heavy_earliest_h: float = 5.0     # [CST 1] divieto notturno >3.5 t 22-05
    max_shift_h: float = 9.0          # [ASS, OLR 1] guida giornaliera massima
    vehicle_prep_h: float = 0.75      # [ASS] carico, controlli, ricarica: ore pagate fuori dal giro
    # --- hub ---
    hub_city_center: tuple = (47.3779, 8.5403)  # Zurigo HB
    rent_zones_km: tuple = (2.5, 10.0)          # [ASS] distanza da HB per centro / city edge / periferia
    rent_level: float = 0.5           # 0 = minimo, 1 = massimo della fascia [CST 3]
    hub_mode: str = "rent"            # "rent" | "build" | "cheapest" (costruzione: annualita' [CST 3], terreno escluso)
    m2_per_eup_day: float = 5.0       # [ASS] cross-dock: pallet 0.96 m2 x corsie, buffer, baie
    m2_per_vehicle: float = 40.0      # [ASS] parcheggio + ricarica
    charger_chf_year: float = 2500.0  # [ASS] colonnina ~25k CHF su 10 anni per veicolo elettrico
    equity_tolerance: float = 0.25    # [ASS] d_max al massimo +25% rispetto al sito piu' equo (1-center)
    # --- handling ---
    handling_level: float = 0.5       # 0 = minimo, 1 = massimo della forchetta A [CST 4]
    min_per_move: float = 3.0         # [ASS] un movimento pallet con transpallet elettrico
    origin_handling_min: float = 0.0  # [ASS] carico nel container alla stazione di partenza; 0 = non contato (da decidere)
    unload_min_per_container: float = 2.0   # [ASS] scarico container CST (passo separato, regola 5)
    order_lines_per_shipment: float = 1.0   # [ASS] goods receipt PRICE
    hub_dwell_min: float = 30.0       # [ASS]
    hub_min_crew: int = 1             # [ASS] persone sempre presenti in hub quando e' aperto (GDP: anche controllo merce)
    morning_ops_h: tuple = (3.0, 8.0) # [ASS] hub aperto per il giro del mattino: smistamento 03-06, partenze fino alle 08
    restock_ops_extra_h: float = 2.0  # [ASS] con i restock l'hub resta aperto da inizio richieste a fine richieste + 2 h
    # --- scenario ---
    shippers: int = 1                 # bundling: mittenti che consegnano agli stessi indirizzi
    restocks: int = 0                 # restock EXTRA al giorno (consegne che oggi non si fanno), 0-5
    restock_prob: float = 0.30        # [ASS] quota di farmacie che chiede 1 roll container in un restock
    restock_hours: tuple = (9.0, 18.0)    # [ASS] arco della giornata in cui arrivano le richieste
    restock_deadline_h: float = 3.0   # [ASS] consegna entro 3 h dalla richiesta (la catena CST ne usa ~1.9 per arrivare in hub)
    restock_fee_chf: float = 50.0     # [CST 1] ricavo per consegna: proxy = prezzo Post "finestra di 2 ore" per spedizione
    solver_seconds: int = 10
    products: dict = field(default_factory=lambda: {k: dict(v) for k, v in PRODUCTS.items()})

    def zone(self, km_from_center):
        return ("inner city" if km_from_center < self.rent_zones_km[0]
                else "city edge" if km_from_center < self.rent_zones_km[1] else "periphery")

    def rent(self, zone):
        lo, hi = RENT[zone]
        return lo + self.rent_level * (hi - lo)

    def space_m2_cost(self, zone):
        build = new_build_m2_year("rural" if zone == "periphery" else "city")
        return {"rent": self.rent(zone), "build": build, "cheapest": min(self.rent(zone), build)}[self.hub_mode]

    def handling_cost_move(self, night_share, minutes):
        """COST di un movimento: personale dal salario lohncheck x minuti, piu' le voci A non di personale.
        L'edificio resta fuori: lo spazio e' calcolato a parte (affitto o costruzione), per non contarlo due volte."""
        other = sum(lo + self.handling_level * (hi - lo) for k, (lo, hi) in HANDLING_A.items()
                    if k not in ("personnel", "building"))
        return STAFF_COST_H * minutes / 60 * (1 + NIGHT_SUPPLEMENT_COST * night_share) + other


def annuity(rate, years):
    return rate / (1 - (1 + rate) ** -years)


def new_build_m2_year(ref):
    """[CST 3] costo capitale annuo per m2 di superficie lorda (terreno escluso): ~149 rurale, ~156 citta'."""
    b = NEW_BUILD[ref]
    return b["invest"] / b["gf_m2"] * annuity(NEW_BUILD_RATE, NEW_BUILD_LIFE_Y)


def capacity_eup(vehicle, cfg):
    """EUP caricabili: il minimo fra superficie e peso, arrotondato all'unita' di carico (RC o pallet)."""
    v, unit = VEHICLES[vehicle], cfg["unit_eup"]
    by_weight = int(v["payload_t"] / (cfg["t_per_eup"] * unit) + 1e-9) * unit
    return min(v["floor_eup"], by_weight)
