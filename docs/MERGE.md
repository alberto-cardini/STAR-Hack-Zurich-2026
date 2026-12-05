# Repo unito: modello1 + rete città (06_network)

## Struttura
- `model/` = **modello1** (Gabriele): motore e parametri. `params.py` contiene ogni valore CST con la sua fonte; `vrp.py` VRPTW OR-Tools; `chain.py` catena CST vs camion diretto (`run_chain`, `compare`); `hub.py` scelta e spazio dell'hub; `demo_data.py` griglia e demo. Lo trattiamo come libreria **in sola lettura**: non si modifica da `work/`.
- `data/` = cache OSM condivise (`osm_*.json` di modello1, `zh_pois.json` della città di Zurigo).
- `work/06_network/` = **rete città** costruita sopra: `citymodel.py` importa `model/params.py` (e `model/vrp.py` per la verifica) tramite `REPO/model`, legge i punti da `data/`. Risultati in `work/06_network/results/`.
- `docs/overview.md` = spiegazione completa di modello1; `work/06_network/README.md` + `results/readme_add_*.md` = rete città.

## Come si lancia (requisiti: `pip install -r model/requirements.txt`)
- modello1: `python model/run.py --products pharmacy,food` (report), `python model/demo_data.py [--quick]` (demo), `python model/test_model.py` (self-check).
- rete città, da `work/06_network/`:
  - `python citymodel.py` scelta degli hub e sistema completo -> `results/city.json`, `results/city_hubs.json`;
  - `python citymodel.py --headline [--out PATH]` numeri di testa (18.62 CHF/EUP, 64'816 CHF/giorno; 64'815 nella tabella sensitività, arrotondamento) -> `results/headline.json` (con `--out` scrive altrove, per le verifiche);
  - `python citymodel.py --a2` / `--a3` sensitività -> `results/sensitivity.json`;
  - `python citymodel.py --merged` **modello unito** -> `results/merged.json` (~1 min, 2 processi).
- Il modello unito ha interruttori in `MERGE` (`night`, `cool`, `newsegs`, `one_tour`; nei casi si passano come `m_night` ecc.). Tutti spenti = base vecchia, identica al numero.

## Quale modello risponde a quale domanda
- **modello1**: un prodotto alla volta, un hub, giri ottimi VRPTW, base COSTI e PREZZI, restock, matrice WTP e demo con slider. Risponde: "quanto vale CST per le farmacie (o i pacchi) da un hub?", "quanto paga il mercato?".
- **Rete città**: tutta Zurigo (5'721 punti, 9 segmenti + 2 nuovi), 3 hub, flotta in pool con turno minimo, varianti strada a/b/c/d, occupazione della funicolare, sensitività. Risponde: "quanto margine per il main haul su tutta la città, segmento per segmento, e quanto pieno va la funicolare?".
- **Modello unito** (`--merged`): rete città con le regole di modello1 (notte, box per prodotto, ricambi auto e istituzioni), verifica di spazio con `hub.py`, verifica dei giri con `vrp.py`. È la base da usare per il pitch: 23.56 CHF/EUP, 84'373 CHF/giorno (dettagli e avvertenze in `work/06_network/results/readme_add_merged.md`).

## Convenzioni comuni
- Base **COSTI** per il margine; i PREZZI (Citytrans, Post, restock) mai nella stessa somma (regola 6 del handbook).
- CHF per EUP (pallet europeo) IVA esclusa; margine = strada − catena CST senza funicolare = main haul massimo.
- Nessun valore CST scritto a mano: tutto da `model/params.py`. Etichette: [CST foglio], [OSM], [modello1 ASS], [OURS], [CALC].
- Notte: +25 % (LL art. 17b) sulla quota autista 60 % della tariffa oraria e sul personale hub, ore prima delle 06:00, su entrambe le catene.
- Box isotermici solo sulla catena CST: farmaci 8, freschi 3, gastronomia e istituzioni 5 CHF per EUP refrigerato.
- Divieto notturno 22-05 per i veicoli > 3.5 t; esenti solo gli alimenti freschi (VRV art. 91a).
- Spazio hub: EUP/giorno × 5 m² + veicoli × 40 m² (params `m2_per_eup_day`, `m2_per_vehicle`) contro il lotto OSM.
- Non uniti di proposito: un giro per veicolo (noi facciamo pool), ricavo restock (doppio conteggio con freqmarkets).
