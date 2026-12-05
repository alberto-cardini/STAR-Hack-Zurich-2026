# Fase 0: organizzazione

## Ruoli (4 persone, nomi da assegnare)
| Ruolo | Responsabile | Cosa consegna | File principali |
|---|---|---|---|
| 1. Numeri | _da assegnare_ | modello dei costi, max funicolare, break-even, bundling, sensibilità | `archive/v1_streamlit/src/cst/cost_model.py`, `data/ipotesi.csv` |
| 2. Giri e dati | _da assegnare_ | volumi (D11), punti di smistamento (D13), VRPTW con OR-Tools | `archive/v1_streamlit/src/cst/routing.py` |
| 3. Simulazione e digital twin | _da assegnare_ | SimPy della giornata tipo, scenari, app Streamlit e mappa | `archive/v1_streamlit/src/cst/simulation.py`, `app/` |
| 4. Business e pitch | _da assegnare_ | WTP, ricavi extra, beneficio pubblico, pilota, slide, contatto mentor | slide, `docs/` |

## Tappe
⚠️ Da allineare: `docs/01 §7` pianifica su 3 giorni, ma la durata indicata è ~36 ore.
Le ore qui sotto sono riferite a 36 ore.

| Ora | Tappa | Ruolo |
|---|---|---|
| 1 | D1–D13 fissate o assegnate; ipotesi aperte in `data/ipotesi.csv` | tutti |
| 6 | domande ai mentor (D6, D7, D9, D13, Posta) | 4 |
| 12 | modello dei costi verificato a mano su un caso | 1 |
| 14 | SimPy gira senza interfaccia e produce il registro eventi | 3 |
| 18 | VRPTW su punti reali di Zurigo | 2 |
| 20 | twin: riproduzione su mappa con KPI | 3 |
| 26 | scenari del twin funzionanti; altrimenti scenari precalcolati | 3 |
| 28 | WTP, pilota e beneficio pubblico pronti | 4 |
| 30 | stop alle funzioni nuove; solo correzioni | tutti |
| 30–36 | slide e prove della demo | tutti |

## Regole di lavoro
- Branch personale per ciascuno (`nome/argomento`), pull request verso `main`, niente push diretti.
- `data/ipotesi.csv` è l'unica fonte dei parametri: niente numeri scritti nel codice.
- Il modello dei costi (35% del voto) ha priorità sul twin (bonus).
- Una base di costo coerente (D5): costo pieno ovunque, prezzi di mercato solo per la WTP.

## Note sui dati
- Costo pieno della movimentazione ricalcolato dalle 9 voci di `4_Handling A`:
  **4.05–9.30 CHF/EUP**, **3.25–7.30 escluso l'affitto**.
  In `docs/01` §2 compare 4.25 e 3.45: da correggere lì.
