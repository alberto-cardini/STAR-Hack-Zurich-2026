# HANDOVER

## Stato (2026-12-05)
- Repo privata (origin alberto-cardini/STAR-Hack-Zurich-2026). CST_Data_Pack riservato: non pubblicare.
- Analisi e decisioni D1–D13: `docs/01_analisi_e_decisioni.md`.
- **Focus attuale (5 dic, richiesta utente): solo FARMACIE** (101 farmacie OSM a Zurigo). `run.py` di default
  gira solo `pharmacy`; pacchi e cantieri restano nel codice (`--products parcels,construction,pharmacy`).
  - Catena del freddo modellata: veicoli a temperatura controllata GDP (+20% [CST], road e hub), 10% a 2-8 °C
    (cella fredda ≥200 CHF/m² [CST], handling +20% [ASS]), box isotermici solo sulla funicolare (8 CHF/EUP freddo [ASS]).
  - Quick: hub **Busgarage Hardau** (city edge, 412 m², è anche il sito più equo). Max main haul COST +47 CHF/EUP
    (1 grossista, 0.5 EUP/farmacia), scende a +26 / +15 con 2 / 3 grossisti (il road migliora più in fretta).
  - Giro completo fatto (`out/run_pharmacy.txt`): base +47, freddo 5/20% +48/+46, senza GDP +37, 2 grossisti +26, 3 grossisti +15 CHF/EUP.
    Flotta hub = 8 e-truck (finestra di 2 h + capacità: van e bici non convengono). Lead time hub 178 vs road 109 min.
  - Lacune dati CST spiegate in chat: docx mobitool non letto, uso complementare hub non usato, e-semi 40 t inutilizzato.
  - **Restock EXTRA** (richiesta utente, sostituisce il vecchio confronto restock road vs CST, rimosso):
    i corrieri usano già i loro hub, quindi niente risparmio sui 100 km; il valore sono consegne che oggi non si fanno.
    `restocks` = 1-5 al giorno, fasce uguali 9-18 con ora casuale, p = 0.3 per farmacia, 1 RC, entro 3 h, solo CST.
    Guadagno netto = 50 CHF/consegna (proxy Post finestra 2 h) − (ultimo miglio + handling + box isotermici).
    Margine giornaliero = risparmio mattino + guadagno restock. Quick: una consegna extra costa ~44 CHF → guadagno
    sottile. Giro completo (`out/run_pharmacy.txt`): margine giornaliero 2376 (0) → 2508 / 2688 / 2983 / 3349 / 3669 CHF (1-5 restock); costo per consegna extra 44 → 42 CHF. Prossimo: sensitività sul ricavo per consegna, stock in hub.
  - **Squadra minima hub** (1 persona 03-08 + 9-20 con restock): margine giornaliero 2358 / 2137 / 2366 / 2707 /
    3133 / 3494 CHF (0-5 restock): 1 restock è in perdita, 2 in pari, da 3 in su conviene. Funicolare
    50.5 → 131 EUP/g (= container). Autisti restock on-call pagati a ore di giro (deciso con l'utente).
  - Spazio hub (decisione utente): dimensionato sul picco, al massimo la capacità oraria della funicolare;
    lo spazio libero per ora NON si valorizza.
  - Da fare: costi fissi GDP (licenza Swissmedic, persona responsabile, data logger, audit) non ancora nel modello.
  - **Alimenti freschi** (richiesta utente: per il VOLUME della funicolare, non per il margine): 174 supermercati
    e mercati OSM, 2 EUP/punto a 2-8 °C. VRPTW congiunto: flotta A = veicoli farmacie (alimenti se c'è spazio),
    flotta B = e-truck refrigerati dedicati. Giro completo: 348 EUP/g (42 su A, 306 su B con 22 e-truck), max main haul
    alimenti +21.3 CHF/EUP, funicolare 50 → ~398 EUP/g. Output `out/food.csv`. Default run = pharmacy,food.
    Hub ricalcolato su farmacie + alimenti (275 punti, ~3'100 m²): resta Busgarage Hardau (Schlachthofareal a
    +1k CHF/anno). L'utente ha confermato: non cambiarlo.
  - **Demo con slider:** `python model/demo_data.py` (griglia 10-50 km × 0-5 restock × alimenti sì/no, solver 4 s,
    ~10 min; `--quick` = 10/50 km × 0/2 restock) → `out/demo.html` autonomo e offline (template `model/demo_template.html`).
    KPI: margine/g vs strada (+ grafico per distanza), incasso CST con slider prezzo funicolare, pallet/g in funicolare,
    magazzino usato/libero nella giornata, arrivi funicolare ora per ora, camion evitati. Non pubblicare (dati CST).
    Griglia completa generata (60 scenari). Margine/g con alimenti, 0 restock: 10 km -4608, 20 km -1568,
    30 km +1810, 40 km +5541, 50 km +9587 CHF. Pareggio ~27 km (farmacie ~11 km, alimenti ~29 km).
  - Report scritto: `docs/02_modello_farmacie.md` (come funziona, dati CST non usati, limiti). Prossimo: leggere docx mobitool, uso complementare hub.
- Prima: costruzioni (cantieri) e pacchi (uffici postali), risultati sotto.
- **Modello Python in `model/`**: committato e pushato su `origin/modello1` (693682e, 5 dic, su richiesta utente). Nessun commit successivo.
  - `osm.py` Overpass → cache `data/osm_*.json` (36 uffici postali, 337 cantieri, 100 aree industriali candidate con superficie).
  - `params.py` tutti i parametri, etichettati [CST <foglio>] / [ASS]. **Tutti i dati dell'xlsx sono nel modello**,
    divisi in due basi mai sommate (regola 6): COST (ASTAG, +25% notturno di legge sul solo autista, handling A con
    personale lohncheck 36.5 CHF/h, affitto o nuova costruzione ~149/156, refrigerato) e PRICE (Citytrans 7/mov,
    94 CHF/h, off-hours 50%, tutti i supplementi Swiss Post Cargo per spedizione). Capacità funicolare, prezzi
    d'acquisto flotta (capex), km/anno (utilizzo), emissioni: tutti usati. E-cargo bike = assunzione.
  - `hub.py` localizzazione: equità (d_max ≤ 1.25 × 1-center) + lotto abbastanza grande + min(affitto per zona × m² + tragitti Daganzo).
  - `vrp.py` VRPTW OR-Tools eterogeneo (capacità EUP, finestre, turno 9 h, divieto >3.5 t prima delle 05).
  - `chain.py` hub vs camion diretto 50 km → costo/EUP, max main haul, lead time, CO2.
  - `run.py` (`--quick` per la prova veloce) → `out/hub_candidates.csv`, `out/scenarios.csv`, `out/map.html`.
  - `test_model.py` self-check (passa, rilanciato dopo le modifiche farmacie).
- Risultato quick: hub scelto **Schlachthofareal** (city edge, 4'156 m²).
  Max main haul COST: pacchi +12.7, cantieri +11.6 CHF/EUP (fino a +16 con 3 mittenti). PRICE: +8 / +11.
  **Se il road usa semirimorchi 40 t il margine diventa negativo** (-1 pacchi, -20 cantieri): base = 18 t
  perché i 40 t non entrano negli uffici di quartiere e nei cantieri urbani; da confermare con i mentor.
- Output: `out/scenarios.csv`, `out/hub_candidates.csv`, `out/wtp_matrix.csv`, `out/data_pack_6_7.csv`, `out/map.html`.

## Limiti noti
- Distanze = linea d'aria × 1.3 (niente rete stradale reale); un giro per veicolo al giorno; volumi per fermata assunti.
- Il bundling aiuta anche il camion road: il margine CST cresce poco con più mittenti.
- Cantieri: e-truck 6.8 t vs diesel 8 t di portata → 8 vs 10 pallet da 0.8 t; servono 51 e-truck (un giro/veicolo).
- Lead time hub > road (~+60 min): funicolare 83 min + 30 min in hub.

## Prossimi passi
- Validare volumi (pacchi/ufficio, quota cantieri attivi) con i mentor; distanze OSRM; Streamlit per la demo live; SimPy opzionale.
