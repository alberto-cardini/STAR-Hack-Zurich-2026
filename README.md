# STAR-Hack-Zurich-2026

Case CST (Cargo sous terrain): ultimo miglio dal distribution hub, competitivo per pallet con il camion diretto.

> ⚠️ `CST_Data_Pack/` contiene dati riservati: la repo deve restare privata. Da cancellare dopo l'evento.

## Documenti
- [`docs/01_analisi_e_decisioni.md`](docs/01_analisi_e_decisioni.md): analisi del case, scenario, decisioni aperte D1–D13.
- [`docs/00_organizzazione.md`](docs/00_organizzazione.md): ruoli, tappe, regole di lavoro.
- [`docs/02_scenario.md`](docs/02_scenario.md): scenario, benchmark del camion diretto.
- [`docs/03_volumi_e_ipotesi.md`](docs/03_volumi_e_ipotesi.md): destinazioni, volumi, ipotesi.
- [`docs/04_modello_costi.md`](docs/04_modello_costi.md): modello dei costi, risultati, domande ai mentor.
- [`docs/05_giri.md`](docs/05_giri.md): giri reali con OR-Tools su distanze stradali.
- [`docs/06_simulazione_twin.md`](docs/06_simulazione_twin.md): simulazione della notte all'hub, scenari e digital twin.
- [`docs/07_business.md`](docs/07_business.md): beneficio pubblico, disponibilità a pagare, ricavi aggiuntivi, pilota.
- [`data/ipotesi.csv`](data/ipotesi.csv): registro unico di dati CST e nostre ipotesi.
- [`HANDOVER.md`](HANDOVER.md): stato corrente.

## Struttura
```
app/streamlit_app.py   app (modello live, mappa giri, digital twin)
src/cst/params.py      lettura del registro delle ipotesi
src/cst/cost_model.py  livello A: costi per EUP, max funicolare, break-even
src/cst/routing.py     livello B: VRPTW con OR-Tools
src/cst/simulation.py  SimPy, scenari e registro eventi per il twin
src/cst/business.py    beneficio pubblico, ricavi aggiuntivi, pilota
data/ipotesi.csv       parametri (dati CST + nostre ipotesi)
```

## Avvio
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
streamlit run app/streamlit_app.py
```

Test (modello dei costi, giri, simulazione):
```bash
.venv/bin/python -m pytest -q tests
```

## Regole
- Niente push diretti su `main`: ognuno lavora sul proprio branch e si unisce con una pull request.
- Ogni numero nuovo entra in `data/ipotesi.csv` con tipo (CST o nostra) e fonte.
