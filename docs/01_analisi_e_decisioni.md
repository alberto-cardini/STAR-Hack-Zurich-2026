# CST Last Mile: analisi dati, decisioni aperte, modello

Fonte: `CST_Data_Pack/` (handbook EN + Excel EN). **I dati CST non vanno pubblicati**: la repo
deve restare privata (verificato 2026-12-04: API GitHub anonima → 404, quindi privata).

## 1. Cosa chiede davvero il caso

Domanda guida: come organizzare l'ultimo miglio dal distribution hub perché la catena
`consolidation hub → funicolare → distribution hub → last mile` costi per pallet (EUP) e duri
quanto il camion diretto `consolidation hub → cliente`, o meno.

- Il costo della funicolare (main haul) **non è dato**: è l'output. `max main haul/EUP = costo road/EUP − (handling extra + hub + last mile)/EUP`.
- Valutazione: economic validity 35%, feasibility 25%, prototipo 15%, innovazione 15%, pilot 10%.
- Prototipo obbligatorio: cost model **live** (la giuria cambia pallet/stop o salario e vede il
  risultato subito) + **uno tra** route optimization (VRPTW) e simulazione (SimPy). Digital twin bonus.

## 2. Cosa ci danno i dati (e cosa no)

| Dato | Valore chiave | Nota |
|---|---|---|
| Camion road (costo, ASTAG) | 18 t diesel 1.36 CHF/km + 90.92 CHF/h; 40 t 1.80 + 93.01 | autista incluso nel fisso/h |
| Furgoni last mile | e-van 3.5 t: 0.48 CHF/km + 69.02 CHF/h, **payload 0.85 t** | ~2 EUP per peso! |
| Surcharge road (prezzi Post) | congestion 7.28%, fuel 8% (solo diesel), consegna entro 08:00 = 80 CHF/spedizione, finestra 2 h = 50 | sono **prezzi**, non costi |
| Handling (A, full cost) | 4.25–9.30 CHF/EUP (3.45–7.30 escluso affitto) | range industriale |
| Handling (B, prezzo mercato) | 7 CHF/EUP per movimento, cross-dock 14 | Citytrans, con margine |
| Spazio | periferia 70–110, city edge 110–150, centro 150–260, freddo ≥200 CHF/m²/anno | |
| Hub nuovi | costo capitale ≈149 (rurale) / 156 (città) CHF/m²/anno | ~come affittare city edge |
| Personale hub | 36.5 CHF/h (costo) vs 94 CHF/h (prezzo mercato) | |
| Funicolare | 1 EUP o 2 roll container/container, 1800/h per direzione, 10 m/s → 50 km in 83 min | |
| Regole | divieto notturno >3.5 t 22–05, divieto domenicale | e-van ≤3.5 t possono girare di notte |

**Non dati (sono scelte nostre):** città/area, posizione hub, volumi, prodotti, capacità in EUP dei veicoli,
peso medio pallet, e-cargo bike, costo scarico container CST, handling refrigerato, orari hub,
tempi di handling, metri quadri, emissioni per veicoli diversi dal furgone diesel (mobitool v3.1).

## 3. Conti a spanne (per farsi un'idea, da rifare nel modello)

Ipotesi: 50 km hub→città, 15 km in città, 6 stop × 2 EUP, 20 min/stop, 55 km/h extraurbano, 20 km/h urbano.

- **Road** 18 t diesel, 12 EUP: 115 km, ~4.6 h → 572 CHF + 15.3% surcharge ≈ **55 CHF/EUP**.
- **Last mile** e-truck 18 t dal hub urbano, 12 EUP: 15 km, 3 h → **~26 CHF/EUP**.
- **Last mile** e-van (2 EUP per peso): **~32 CHF/EUP**: il payload da 0.85 t è il vincolo che decide.
- **Handling extra CST**: 2–3 movimenti → 14–21 CHF/EUP (prezzo) o ~8–20 (full cost).
- ⇒ **max main haul ≈ 55 − 26 − 14…21 − hub ≈ 5–15 CHF/EUP**. Margine stretto: il caso si vince su
  drop size, bundling e servizi premium (consegna prima delle 7, notte, zero emissioni), dove il road
  paga 50–80 CHF a spedizione.

## 4. Scenario scelto: pacchi (proposta in valutazione, 2026-12-04)

**Criteri di selezione del prodotto** (decisi dal team):
1. Mercato con concorrenza, ma **trasportato in modo inefficiente** nel complesso (un mercato già ottimizzato da un solo grande operatore lascia poco margine).
2. **La merce nasce fuori città**, lungo il corridoio verso il consolidation hub. Portare fuori città e poi riportare dentro merce prodotta in città non ha senso.
3. Deve funzionare con la metrica per pallet (EUP o roll container).

**Scelta: pacchi, con un hub neutro per più corrieri.**
- **Geografia:** il principale centro pacchi della Posta è a Härkingen, che dovrebbe essere anche il punto di partenza del primo tratto CST verso Zurigo (*da verificare con i mentor*).
- **Carico:** i pacchi viaggiano già in roll container, e un container CST ne porta 2 (1 EUP = 2 roll container).
- **Inefficienza da attaccare:** le **reti parallele**. Posta, DPD, DHL, Planzer, UPS e GLS mandano ciascuno i propri camion sulla stessa autostrada e i propri furgoni nelle stesse vie. La rete della Posta da sola è già densa e ottimizzata.
- **Partner:** la Posta dovrebbe essere tra gli azionisti di CST (*da verificare*).

**Dove finisce il nostro ultimo miglio:** il distribution hub CST consegna **roll container interi** ai punti di smistamento in città (depositi urbani dei corrieri, micro-hub neutrali, punti di ritiro e armadietti), **non** al destinatario finale.
La consegna pacco per pacco resta ai corrieri. Così ogni fermata riceve molti pallet e il costo per pallet resta basso; il cliente dell'ultimo miglio è B2B, come chiede il handbook.

| Versione | A: la Posta come cliente | B: hub neutro per tutti i corrieri |
|---|---|---|
| Cosa fa CST | sostituisce il camion Härkingen → depositi della Posta a Zurigo | un hub condiviso; tutti i corrieri caricano a monte e ritirano in città |
| Guadagno dall'unire i flussi | basso: la Posta da sola è già piena | **alto**: è il caso "più fornitori sugli stessi giri" del handbook |
| Fattibilità | alta: un partner solo | media: i concorrenti devono condividere |

**Impostazione: B come visione, A come pilot.** Si parte con i flussi della Posta verso Zurigo; poi entra un secondo corriere (es. Planzer o DPD) e si misura quanto scende il costo per pallet.
**Ricavi aggiuntivi:** resi (flusso inverso sulla funicolare), gestione dei roll container vuoti, spazio affittato nell'hub ai corrieri, armadietti e punti di ritiro per la città.
**Rischi da dichiarare:** i corrieri non amano condividere dati e infrastruttura; la conversione pacchi → roll container → EUP è un'ipotesi da etichettare.

**Opzioni scartate e perché**
| Opzione | Motivo dello scarto |
|---|---|
| Grossisti generalisti per la ristorazione (Transgourmet, Saviva…) | mercato già ottimizzato da grandi operatori |
| Pane e prodotti da forno, frutta e verdura dai mercati urbani | prodotti in città: non ha senso farli passare dal consolidation hub |
| Fornitori specializzati per la ristorazione, fiori, ricambi elettronici | il team ha cambiato prospettiva: concorrenza esistente ma trasporto inefficiente → pacchi. Fiori e ricambi restano possibili flussi aggiuntivi (stessi roll container; ricambi di giorno per usare la flotta ferma) |
| Materiali da costruzione | pallet pesanti oltre 1 t e cantieri che cambiano indirizzo: servono comunque camion |
| Consegna pacchi porta a porta | pochi chili per fermata: il costo per pallet esplode e il destinatario non è B2B |

## 5. Decisioni aperte (da fissare come team)

| # | Decisione | Proposta di default | Perché |
|---|---|---|---|
| D1 | Città / area servita | Zurigo; destinazioni = depositi urbani dei corrieri + micro-hub e armadietti in città | traffico congestionato, open data, primo tratto CST verso Zurigo |
| D2 | Gruppi di prodotto | **pacchi multi-corriere** (vedi §4); fiori e ricambi come flussi aggiuntivi opzionali | criteri §4 |
| D3 | Hub: city edge vs urbano | modellare **entrambi** (è una delle 6 domande); base = city edge | |
| D4 | Distanza consolidation hub → città | 50 km (riferimento CST) | confrontabile con gli altri team |
| D5 | Base di costo | **full cost** (ASTAG + handling A) in tutto il modello; prezzi di mercato solo per la WTP | regola 6: una base coerente |
| D6 | Benchmark road | 18 t diesel, X EUP per giro, Y stop: da fissare | il numero più contestabile in giuria |
| D7 | Capacità veicoli in EUP e peso pallet | 18 t: 15 EUP; e-van: 2 EUP (0.85 t); e-cargo bike: 1 roll container (~250 kg) | non forniti, vanno giustificati |
| D8 | Unità di carico last mile | roll container (2 per container CST, già lo standard dei pacchi); n. pacchi per roll container da fissare | è una delle 6 domande |
| D13 | Punti di smistamento in città (destinazioni del last mile) | depositi urbani di Posta e corrieri + micro-hub neutrali: elenco e coordinate da fissare | definiscono i giri del VRPTW |
| D9 | Handling CST | scarico container ~4 min, costo = full cost di 1 movimento; refrigerato +20% | assunzioni etichettate |
| D10 | Orari | da fissare sul ciclo dei pacchi (smistamento notturno, consegne dal mattino); veicoli ≤3.5 t ammessi di notte | divieto >3.5 t 22–05 |
| D11 | Volumi | pacchi/giorno verso Zurigo da dati pubblici (rapporti annuali Posta, statistiche UST/BFS) → roll container → EUP | va etichettato |
| D12 | Strumenti | Python: cost model + OR-Tools (VRPTW) + SimPy leggero + Streamlit | vedi §6 |

## 6. Formulazione matematica e scelta del solver

**Livello A, cost model (analitico, istantaneo).** Formule chiuse su costo/EUP per road e hub chain.
Serve per la demo live e per break-even e sensitività. Nessun solver: la giuria vuole la risposta subito.

**Livello B, routing operativo: VRPTW eterogeneo multi-viaggio.**
- Insiemi: clienti `i` con domanda `q_i` (EUP, kg, quota refrigerata), finestra `[a_i, b_i]`, tempo di servizio `s_i`;
  tipi di veicolo `k` (e-truck 18 t, e-van, e-bike) con capacità `Q_k` (EUP e kg), costi `c_k^km`, `c_k^h`, turno `T_k`.
- Variabili: `x_ijk ∈ {0,1}` (arco), `t_i` (arrivo), `y_k` (n. veicoli usati).
- Obiettivo: `min Σ c_k^km·d_ij·x_ijk + Σ c_k^h·durata_tour + costo fisso/veicolo`.
- Vincoli: ogni cliente servito una volta (o split delivery se `q_i` > capacità), capacità in EUP e in kg,
  finestre `a_i ≤ t_i ≤ b_i`, durata turno ≤ limiti di legge, divieto >3.5 t 22–05, compatibilità
  refrigerato/ambiente (scomparti o veicoli dedicati).
- **Solver consigliato: Google OR-Tools (routing)**, gratuito e locale, risolve 50–300 stop in secondi;
  è quello che suggerisce il handbook e la giuria lo conosce.
  Un MILP esatto con Gurobi/CPLEX sul VRPTW scala solo fino a ~30–50 stop: inutile per la demo.

**Livello C, design strategico (MILP, qui un solver commerciale ha senso).**
Scelta di posizione hub, mix flotta, numero di turni e personale per minimizzare il costo/EUP a parità di
volume, dati i costi medi dei giri del livello B. Piccolo, quindi Gurobi (licenza accademica gratuita) o HiGHS
(open source) lo risolvono in millisecondi.

**Cloud:** non serve. Le istanze sono piccole e si risolvono sul portatile. La Route Optimization API di
Google è a pagamento e aggiunge una dipendenza di rete alla demo live: la scarterei.

## 7. Piano su 3 giorni (proposta)

1. **G1 mattina:** fissare D1–D13 (chiedere ai mentor CST su D6, D7, D9, D13 e sulla Posta), stima volumi pacchi e punti di smistamento, cost model in Python con parametri.
2. **G1 pomeriggio / G2:** VRPTW OR-Tools su punti di smistamento reali a Zurigo, sweep di sensitività (EUP/stop, salario, volume, n. shipper), max main haul.
3. **G2 sera:** Streamlit: slider → costo/EUP, mappa dei giri, grafico break-even; SimPy leggero (coda all'hub, guasto funicolare) come bonus.
4. **G3:** WTP matrix, pilot (area, durata, costi, KPI, partner), slide, prove della demo.
