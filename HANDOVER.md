# HANDOVER

## Stato (2026-12-05)
- **Repo riordinata (5 dic, sera)**: FINAL unito su main (solo in locale). README riscritto attorno al prodotto
  (`out/hook.html` + `out/app.html`, script in `scripts/`), indice in `docs/README.md`. Spostati `AGENT_PLAN.md` ->
  `docs/agent_plan.md` e `scripts/costruisci_destinazioni.py` -> `data/`. Cartelle di codice non spostate: `app/`,
  `demo/`, `pitch/` restano dove sono e il README le segna come generazioni precedenti.
- **Digital twin (5 dic, ultimo lavoro, non committato)**: `out/twin.html` da `model/twin_template.html`, scritto da
  `story_data.py` insieme a story.html. Scenari Normale / Picco +50% (VRP rifatto, `run_twin`, chiave `twin` in
  story_data.json) / Guasto mezzo (stima JS) / Blocco CST (giri road). `routes()` ora mette anche la ripartenza
  (arrivo + servizio) come 5° campo di ogni fermata. Picco: 0 non servite, 191 giri invece di 140 (flotta illimitata).
  Geometria dei giri del picco scaricata con `road_geometry.py` (poi `story_data.py --html`). Link "Digital twin" nel
  menu di story.html. Verifica: screenshot headless con `?s=<base|peak|fault|cst>&t=<ora>`.
  Verificato: base 0 fermate >300 m dal percorso (data-split-warn=0); guasto -> 7 consegne in ritardo; blocco CST 0.
  Geometria completa (716 giri, nessun giro senza strada); picco verificato (1415 consegne, 0 ritardi).
  Non committato: chiedere all'utente prima di commit/push. Da fare a mano: provare clic e play in un browser vero.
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
  - **Divieto notturno (VRV art. 91a, verificato 2026-12-05):** esenti i freschi (lett. g, data di consumo <= 30 g;
    lett. i, deperibili entro 24 h, dal 1.7.2026). Nel modello `night_ban_exempt=True` solo per `food` (camion diretto
    e flotta dedicata); farmaci, Posta e carichi misti sulla flotta farmacie restano sotto divieto (`chain.night_ban_h`).
    Effetto a 50 km: road alimenti 75.3 -> 63.4 CHF/EUP, max MH alimenti 21.3 -> 8.6, camion evitati 33 -> 25.
  - **Posta (pacchi + lettere + giornali), prodotto `parcels`:** funicolare -> hub -> 36 uffici postali OSM (i centri di
    distribuzione Posta non sono in OSM). Volumi dal mercato postale CH 2024 (PostCom: 2.6 mrd invii, 1.6 mrd lettere),
    quota Zurigo 5%, split CEP 300 mio / giornali 700 mio e invii per RC [ASS] -> ~739 EUP/g (20.5 per ufficio).
    A 50 km: road 40.0, CST 30.5, max MH 9.5 CHF/EUP (fermate grandi = camion diretto efficiente).
  - **Hub ricalcolato con la Posta (richiesta utente 2026-12-05):** Schlachthofareal (city edge, lotto 55'125 m2),
    superficie richiesta 8'802 m2. Prima era Busgarage Hardau (farmacie + alimenti).
  - **Griglia demo 2026-12-05 (120 scenari, hub Schlachthofareal, tutto attivo, 0 restock):** margine/g 10 km -10'949,
    20 km -4'946, 30 km +723, 40 km +6'689, 50 km +12'367 (13'403 con 5 restock). 1'136 EUP/g, magazzino 7'652 m2
    (stoccaggio 4'252 + parcheggi 3'400), 87 camion evitati. Prossimo passo richiesto: guardare i dati ed estendere ad altri prodotti.
  - **Edilizia (solo componenti minori) e ricambi auto (`auto_parts`, OSM `garages` = shop=car_repair, 117)** aggiunti
    2026-12-05; assunzioni in `params.py` e `docs/fonti.md`. Quick 50 km: edilizia road 65.0 vs CST 54.3 (max 11/EUP,
    ~101 EUP/g), ricambi 154.6 vs 96.8 (max 58/EUP, ~47 EUP/g). Hub resta Schlachthofareal, superficie 10'022 m2.
    Demo ora generica: prodotti opzionali `OPTIONAL` in demo_data.py, distanze solo 30 e 50 km (richiesta utente).
  - **Restock extra anche per i ricambi auto** (stesso meccanismo farmacie: 30% officine, 1 RC, 50 CHF/consegna,
    stesso slider). Crew in hub condivisa con le farmacie (non si somma). Esito: in perdita con 50 CHF/consegna
    (1/3/5 restock: -451/-553/-231 CHF/g prima della crew condivisa): van pieni a 3 RC per il peso (0.5 t/EUP), officine sparse.
  - **Ricavo restock ricambi = 60 CHF** (`restock_fee_chf` per prodotto in params, richiesta utente). Griglia finale
    192 scenari (30/50 km). Tutto attivo, 0/5 restock: 30 km 2'236 / 5'464 CHF/g; 50 km 16'333 / 18'901 CHF/g.
    Restock farmacie+ricambi con 5/g: +3'228 (30 km), +2'568 (50 km). 1'284-1'454 EUP/g, ~9'000 m2, 106 camion evitati.
  - **Gastronomia** (richiesta utente): due prodotti in params, `horeca` (2'580 locali OSM, 15%/g, 0.5 EUP) e
    `institutions` (82 ospedali/case di cura/mense, 1 EUP/g); query OSM su bbox (l'area va in 504). Nella demo una sola
    voce "gastro" (somma; costi per pallet pesati). Totale nel grafico margine ora in inchiostro neutro, gastro = series-1.
    Singoli: 30 km horeca +685 / ist. +908 CHF/g; 50 km +3'790 / +3'303. Griglia demo 384 scenari.
  - **Restock officine 7:30-17** (`restock_hours` per prodotto, confermato dall'utente); prob 30% e 3 h restano globali.
    Crew restock condivisa sull'unione delle fasce (7:30-20) in demo_data. Self-check ok.
  - **`docs/overview.md`**: spiegazione completa per stage con tutte le assunzioni. Sezione 10 = risultati
    della griglia da 384 scenari (fascia officine 7:30-17). Tutto attivo, 0/5 restock: 30 km 3'656 / 7'197 CHF/g;
    50 km 23'242 / 26'127 CHF/g. 1'560-1'730 EUP/g, ~11'000 m2, 135-137 veicoli evitati. Da committare (l'utente
    aveva gia' pushato la versione senza risultati, commit 39e8a9f su modello1).
  - **Velocita' urbana tornata a 20 km/h** (36 era la velocita' della funicolare). Run demo 50 km, 0-8 restock, 288 scenari: tutto attivo 24'172 (0 rs) -> 28'333 (8 rs) CHF/g,
    CO2 16.1 -> 0.4-0.7 t/g; overview §10 aggiornata; json/csv estratti dall'HTML. e **cantieri 50%** (era 30%), richieste dell'utente.
  - **Emissioni** (solo calcolate, NON nell'obiettivo VRP): co2_km in VEHICLES da [CST 8] + mobitool v3.1
    (xlsx scaricato in scratchpad, non nel repo; g/tkm x carico rif., catena energetica elettrici -> ewz).
    compare() restituisce road/hub/restock_co2_kg_day; demo: tile "CO2 al giorno strada -> CST" (co2_day,
    co2_year_t per record). Funicolare ed edificio esclusi (nessun consumo nel Data Pack). Doc: overview §6.8.
    Griglia rifatta (384): tutto attivo 0/5 restock 30 km 1'916 / 8'155; 50 km 20'700 / 25'693 CHF/g;
    CO2 30 km 9.9 -> 0.4 t/g, 50 km 15.4 -> 0.4 t/g. Risultati in overview §10.
  - **Demo solo 50 km, restock 0-8** (richiesta utente): 288 scenari; grafico margine con x = restock al giorno,
    slider distanza tolto.
    `demo_data.py` scrive anche `out/demo_data.json` (stesso oggetto D della demo) e `out/demo_scenarios.csv`
    (una riga per scenario, 57 colonne, senza serie orarie) per altre demo. Restock >3/g: finestre sovrapposte, flotta/parcheggi sottostimati (shortcut in chain.py).
  - **Sensitivita'** `python model/sensitivity.py` -> `out/sensitivity.csv` (scritto dopo ogni run): 11 prove una alla
    volta, approvate dall'utente, base 50 km / 3 restock / hub fisso. Nuovo param `origin_handling_min` (0 = base;
    prova 7 lo mette a 3 min: la "+1 handling" alla stazione di partenza che il modello base non conta).
    `auto_restock_gain` estratta in demo_data (usata da demo e sensitivita'). Risultati in overview §10b: decidono costo reale del camion (±20% -> ±85%) e distanza
    (30/70 km -> -78%/+74%); +1 handling partenza -40%; CST vince con drop piccoli; bundling sottostimato (anche la strada raggruppa).
  - **Demo what-if** (idea utente: slider su tutte le assunzioni con stima "catchy"): `python model/whatif_data.py`
    (dopo sensitivity.py e demo_data.py) -> `out/whatif.html` + `out/whatif_data.json`. Template `model/whatif_template.html`.
    Effetti interpolati linearmente fra i 2-3 punti di sensitivity.csv e SOMMATI (niente interazioni); restock/giorno
    dalla griglia esatta, effetti sui restock scalati n/3. v2: 24 slider (sensitivity.py ora 24 prove, 47 casi, 8 processi in parallelo ~10 min, con CO2 per prodotto),
    slider continui (500 passi, snap alla base entro mezzo passo), tile CO2, grafico CO2 per prodotto, barre HTML
    con transizioni, numeri animati. Verificato con stub node + screenshot Chrome headless.
    v3 (richiesta utente): tema bianco solo chiaro, colori neutri (barre grigio scuro, negativi rosso spento), font
    Inter/Helvetica leggero; tolti trattini della base e il grafico emissioni per prodotto (restano i tile CO2).
    v4: font Space Grotesk, colori soffici per prodotto (validati), slider mostrano valori reali o +/-%
    (DISPLAY in whatif_data.py), mappa Leaflet (tile OSM in grigio) con animazione dei giri del mattino.
    3 hub: model/hubs.py -> out/hubs.json (base completa + giri). Schlachthofareal 24'968, Swissmill (centro)
    23'982, periferia ovest Dietikon 4'146 CHF/g. Per Swissmill/Dietikon le variazioni degli slider sono quelle
    dello Schlachthofareal (shortcut). evaluate() di sensitivity.py accetta routes={} per i giri; compare()
    restituisce routes/xy/node_prod. Tolto "(mattino)" da Farmacie.
    Limite: due assunzioni forti insieme si sommano troppo (camion -20% + 30 km = -15'836, irrealistico).
  - **Fonti:** `docs/fonti.md` (CST / EXT / ASS) — aggiornarlo a ogni nuovo dato o assunzione.
  - **Demo con slider:** `python model/demo_data.py` (griglia 10-50 km × 0-5 restock × alimenti sì/no × Posta sì/no, solver 4 s,
    ~10 min; `--quick` = 10/50 km × 0/2 restock) → `out/demo.html` autonomo e offline (template `model/demo_template.html`).
    KPI: margine MASSIMO/g vs strada (+ grafico per distanza; niente prezzo funicolare: lo decide CST), pallet/g in funicolare,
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

## Stato al 2026-12-05 (fine sessione what-if v4)
- Test: model/test_model.py "ok"; JS di out/whatif.html passa node --check; screenshot Chrome headless verificato (mappa, tile, barre).
- File nuovi non committati: model/hubs.py, model/whatif_data.py, model/whatif_template.html, out/hubs.json, out/whatif*.
- Ordine di rigenerazione: sensitivity.py (~10 min) -> demo_data.py -> hubs.py (~2 min) -> whatif_data.py.
- Pendenti: commit/push solo su ordine esplicito; Data Pack nel repo (rendere privato).
- v5: mappa e animazione TOLTE su richiesta utente (non piaceva). Restano i 3 pulsanti hub in una card "Sito dell'hub".
  Codice dei giri per la mappa rimosso (pack/routes in sensitivity.py, chain.py, hubs.py); hubs.json senza routes;
  overview §10b descrive i 3 hub. whatif.html rigenerato, test_model ok.
- v6 (richiesta utente): stile di whatif come pi.website/blog/pi05: sfondo carta #f5f4ef, titoli serif (Newsreader al
  posto di Signifier, commerciale), testo Source Sans 3, etichette mono, riquadri bordo nero + ombra 3px, palette
  pastello dei grafici del sito. Solo CSS e intestazione cambiati in whatif_template.html; demo.html non toccata.
- **Pagina-racconto `out/story.html`** v2 (richiesta utente: le 6 domande non piacevano). 7 sezioni: 1 mappa (SEGNAPOSTO,
  da fare), 2 margine = whatif.html incorporata in iframe (`?embed` nasconde intestazione e CO2, altezza via postMessage),
  3 handling (slider + scenari, stessa formula del modello: story_data.handling_check la verifica con assert),
  4 tempi camion vs CST per distanza 20-70 km + restock in giornata, 5 norme (anche "niente robot/veicoli autonomi")
  + emissioni, 6 Gantt dei giri e turni hub, 7 partner (ricerca web: Galexis/Amedis/Voigt, Coop/Migros, Transgourmet/
  Pistor, SAG/ESA, Debrunner/Wurth, Posta, Planzer/Galliker/Camion Transport/Cargo Domizil) e tecnologie.
  `python model/story_data.py` (~3 min, base + 5 distanze) o `--html`. Fonti partner nelle schede (alcune del 2018-2021).
- **Verifica norme (2026-12-05, ricerca web):** lavoro notturno 23-06 regolare (>=25 notti/anno) = permesso SECO + visita
  medica; compensazione = 10% di TEMPO (art. 17b cpv. 2), il 25% di salario vale solo per il notturno temporaneo.
  Il modello usa +25% salario (NIGHT_SUPPLEMENT_COST): l'utente ha deciso di NON cambiarlo e di non scriverlo nell'html.
  Patente: C oltre 3.5 t (+ certificato di capacita' CZV per merci), B fino a 3.5 t, 4.25 t se elettrico. Pagina corretta.
- story.html: tolto il footer delle fonti; whatif ?embed con pannello assunzioni compatto, alto quanto i grafici e scorrevole.
- **Stato fine sessione (2026-12-05):** whatif ?embed misura .viz-root (non documentElement, che in iframe non scende)
  per l'altezza; footer e CSS footer tolti da story.html. Test: test_model "ok", JS di whatif/story passa node --check,
  screenshot Chrome headless controllati. Pendenti: mappa della sezione 1 (segnaposto), prova a larghezza telefono,
  commit/push solo su ordine esplicito (tutto nel working tree: story_data.py, story_template.html, whatif_*, hubs.py).
- **Commit 140071b pushato su origin/modello1** (su ordine utente). Poi: presi da `origin/davide/setup` solo `design/`
  (kit di Davide: tourmap.js/css, README, INTEGRATION_NOTES) e `pitch/vendor/plotly.min.js`. Sezione 1 di story.html =
  CSTTourMap con i NOSTRI giri (story_data esporta le fermate di ogni giro: lat, lon, nome, arrivo; e le fermate non
  servite). Pillole per prodotto, switch CST / camion diretto (deposito = uscita A1). Plotly e kit incorporati nella
  pagina da story_data.py. Linee dritte: manca la geometria stradale (serve chiave ORS, vedi design/INTEGRATION_NOTES.md).
  Etichette del kit in inglese ("Tour", "stops"). In corso: rigenerazione story_data (~3 min), poi controllo screenshot.
- **Mappa sezione 1 (fine 2026-12-05):** story_data rigenerato, lista dei giri verificata (8 giri farmacie, 122 km,
  nomi e orari reali). NON verificato il disegno della mappa: in Chrome headless resta vuota anche l'esempio di
  Davide (WebGL/MapLibre). Da file:// la console dice "Refused to cross-origin redirects of the top-level worker
  script": aprire con `python -m http.server` dalla radice -> http://127.0.0.1:8000/out/story.html, oppure provare
  doppio clic. Non committati: design/, pitch/vendor/plotly.min.js, modifiche a story_*.
- **Mappa sezione 1 risolta:** Plotly/MapLibre restava bianco da file:// (worker bloccato). Ora la mappa e' Leaflet 1.9.4
  (cdnjs) nel template, con aspetto e lista del kit di Davide (tourmap.css incorporato, testi in italiano) e tessere
  Esri World Light Gray (CARTO/OSM da file:// danno "API key required"). Plotly tolto (pagina 0.3 MB). Verificato con
  screenshot headless: giri, fermate, hub e lista corretti. Non committati: design/ (staged), story_*.
- **Percorsi sulle strade (in corso):** `model/road_geometry.py` scarica da OSRM pubblico (router.project-osrm.org,
  senza chiave, 1 richiesta/s, profilo auto) la geometria dei 282 giri (CST + camion) in `data/road_geometry.json`
  (cache, salvata ogni 10 giri: se si interrompe, rilanciare e riparte da dove era). Poi `python model/story_data.py --html`:
  ogni giro riceve il percorso come 7° elemento, il template lo usa al posto della linea dritta.
- **Stato percorsi:** download interrotto dall'utente a 230/282 giri (cache in data/road_geometry.json). La pagina usa i
  230 su strada, gli altri 52 a linee dritte. Per completare: `python model/road_geometry.py` (riprende dalla cache,
  ~1 min) poi `python model/story_data.py --html`. Pushati su richiesta utente anche out/story.html e out/whatif.html
  (forzati: out/ e' in .gitignore; contengono dati CST, repo privata).
- **Percorsi completi:** 282/282 giri su strada (data/road_geometry.json), out/story.html rigenerata e verificata con
  screenshot (farmacie: giri lungo le strade). Da committare/pushare: cache, story.html, story_data.json non tracciato.
- **Mappa con 3 hub (in corso):** story_data.py ha `--hubs` (giri CST da Swissmill e Dietikon, chiave `hub_tours`
  in story_data.json, ~2 min). Template: pillole "Sito dell'hub" nella sezione 1; camion e fermate grigie uguali per
  tutti. road_geometry.py include i giri dei nuovi hub: download in corso (~280 giri). Poi `story_data.py --html`,
  screenshot e, se richiesto, push.
- **Mappa con 3 hub fatta:** 562 giri su strada in cache (base 282 + Swissmill 141 + Dietikon 139). Cambiando sito
  la mappa inquadra hub e giri (fitBounds). Verificato screenshot della vista iniziale; il cambio sito non e' cliccabile
  in headless. Non committato.
