# Fase 6: business (beneficio pubblico, disponibilità a pagare, ricavi, pilota)

Codice: `archive/v1_streamlit/src/cst/business.py`. Test: `archive/v1_streamlit/tests/test_business.py` (9 verifiche). Pagina live: `archive/v1_streamlit/app/pages/4_Business.py`.
Parametri nuovi nel registro: E01–E05 (emissioni), B01–B10 (ricavi e premi), P01–P07 (pilota).

## 1. Beneficio pubblico (caso base: hub al bordo città, solo Posta)
| Al giorno | Camion diretti | Catena hub |
|---|---|---|
| Viaggi pesanti | 16 (10 semirimorchi 40 t diesel + 6 camion 18 t diesel) | **26** (camion 18 t elettrici) |
| Km su strada | 2.203 | 406 |
| Km in città | 258 | 406 |
| Km diesel | 2.203 | **0** |
| CO₂ all'anno (solo strada) | 1.004 t | 55 t |

- **CO₂ evitata: circa 950 t all'anno** (intervallo 760–1.200 t), 10 kg per EUP. Ma va letta in due parti:
  - **in città: 63 t all'anno.** Poco, perché all'hub al bordo città i camion elettrici fanno più km in città (406 contro 258);
  - **tratta principale: 886 t, lorde**, perché la funicolare conta zero (il Data Pack non dà il suo consumo).
    Il risparmio resta finché la funicolare consuma meno di **8,6 kWh per container-km**: un camion 18 t elettrico ne usa circa
    0,1 per EUP-km, quindi il margine è molto ampio. La costruzione del tunnel è esclusa.
- **Hub urbano + 4 corrieri:** 1.260 t all'anno (1.030–1.580), di cui **154 t in città**, e i **km in città scendono** (424 → 265).
- **Onestà sui numeri:** la catena hub fa *più* viaggi pesanti in città, perché un camion 18 t elettrico porta meno di un
  semirimorchio 40 t. Il messaggio giusto per la città è **meno diesel, meno km, niente semirimorchi in centro, mezzi silenziosi**,
  non "meno camion".
- **Fattori di emissione (aperti):** il Data Pack dà solo furgone diesel, camion 3,5–7,5 t ed elettricità ewz. Per 18 t, 40 t e mezzi
  elettrici rimanda a mobitool v3.1, che non siamo riusciti a scaricare. Abbiamo usato stime con intervallo, sullo stesso perimetro
  (ciclo di vita). **Da fare:** scaricare mobitool v3.1 e aggiornare E01–E05; il segno del risultato non cambia, la grandezza sì.

## 2. Matrice della disponibilità a pagare
Chi paga: i **mittenti del trasporto** (corrieri, e attraverso loro l'e-commerce). Chi beneficia: **riceventi e città**.

| Segmento | Ruolo | Finestra garantita | Emissioni zero | Merce pronta prima delle 7 | Niente magazzino in città |
|---|---|---|---|---|---|
| Corrieri (Posta, Planzer, DPD, DHL) | paga la tariffa dell'hub | media | media | alta | alta |
| Mittenti e-commerce | paga, attraverso il corriere | bassa | media | media | nessuna |
| Gestori di micro-hub e punti di ritiro | beneficia | alta | bassa | alta | media |
| Destinatari finali | beneficia | bassa | media | bassa | nessuna |
| Città di Zurigo | beneficia; paga con spazio, permessi, contratto | nessuna | alta | media | alta |

**Premi quantificati** (solo dove l'hub fa meglio del camion diretto):
- **Finestra garantita:** listino 50 CHF per finestra di 2 ore (Data Pack) × 16 fermate × 20% che la compra = **0,5 CHF per EUP**.
  Il camion diretto può consegnare entro le 08:00 anche lui: il valore dell'hub è una consegna unica per tutti i corrieri.
- **Emissioni zero:** 0,15 CHF per pacco × 20% dei pacchi verso i micro-hub = **0,75 CHF per EUP**.

## 3. Ricavi aggiuntivi (CHF per EUP spedito in andata, sommabili al costo massimo della funicolare)
| Voce | Caso base | Nel totale | Calcolo |
|---|---|---|---|
| Resi sulla funicolare (direzione vuota) | 0,28 | sì | 8% resi × (14 CHF di mercato − 10,56 di costo pieno per 2 movimenti) |
| Servizi per la città | 0 | sì | contratto (B10), 0 nel caso base |
| Premio finestra garantita | 0,52 | sì, come premio | sezione 2 |
| Premio emissioni zero | 0,75 | sì, come premio | sezione 2 |
| Roll container vuoti | 0,64 | **no** | lo scambio pallet (4% del nolo) lo fattura anche il camion diretto, e il servizio ha un costo che non abbiamo |
| Spazio libero dell'hub | 0,38 | **no** | quei m² fanno parte della superficie minima H02. Con un hub costruito il Data Pack prevede superfici complementari da affittare (10.300 m² nell'hub di città) |

**Costo massimo della funicolare per EUP:**
- caso base: −3,3 a costo pieno → −3,0 con i ricavi → **−1,7 con ricavi e premi**;
- hub urbano + 4 corrieri: +3,9 → +4,2 → **+5,4**. Circa 140–170 mila CHF di ricavi e premi all'anno.
- **I ricavi aggiuntivi non cambiano la conclusione:** quello che decide è dove va la merce (micro-hub) e quanti corrieri aderiscono.

**Non sommato, di proposito:**
- *Flotta di giorno:* il modello assume già 2.000 ore all'anno (L06). Se i camion lavorassero solo di notte il margine scenderebbe
  di 2,9 CHF per EUP: i contratti diurni (ricambi, fiori, servizi comunali) coprono questo rischio, non creano margine nuovo.
- *Spazio dell'hub:* l'affitto è già nel costo; si conta solo lo spazio libero.
- *Resi:* diluiscono anche il costo fisso dell'hub, ma non lo sommiamo due volte.

## 4. Minimum Viable Pilot
- **Dove:** hub urbano a Zürich-West; micro-hub di Kreis 4, 5 e 9: Sihlpost, Industriequartier, Altstetten, Albisrieden
  (24% della popolazione della città).
- **Quanto:** 6 mesi. 1 di avvio, 2 con la sola Posta (52 giorni), 3 con un secondo corriere, Planzer (78 giorni).
- **Senza funicolare:** il primo tratto CST è sospeso, quindi un semirimorchio porta i roll container da Härkingen all'hub.
  Il pilota misura ultimo miglio, movimentazione e bundling: i parametri che decidono la scala.
- **Volumi:** circa 18–20 EUP al giorno, 4,6–4,9 EUP per fermata, 2.490 EUP in tutto. La navetta è un semirimorchio al giorno, non pieno.

| CHF per EUP | Navetta su strada | Movimentazione | Ultimo miglio | Variabile hub | Catena hub | Camion diretto oggi |
|---|---|---|---|---|---|---|
| Solo Posta | 33,5 | 15,8 | 17,0 | 32,8 | 66,3 | 47,2 |
| Posta + Planzer | 30,9 | 15,8 | 16,2 | 32,0 | 63,0 | 52,2 |

- **Costi fissi:** avvio 120.000, progetto 60.000, spazio 30.750, supervisore 34.675 CHF, cioè circa 100 CHF per EUP del pilota.
- **Costo lordo 405.000 CHF, costo netto 280.000 CHF** (tolti i camion diretti che il pilota sostituisce).
- **Cosa misura il pilota, onestamente:** il costo variabile della catena hub (movimentazione + ultimo miglio) scende poco col secondo
  corriere (32,8 → 32,0). Il vantaggio del bundling nel modello viene soprattutto dal benchmark: Planzer da solo oggi paga circa 52 CHF
  per EUP perché le sue fermate sono piccole. Il pilota deve quindi misurare **anche il costo attuale del secondo corriere**.
  I costi fissi del pilota non dicono nulla sulla scala e non entrano nei criteri.

**KPI e criteri di successo**
| KPI | Obiettivo | Perché |
|---|---|---|
| Costo variabile della catena hub (movimentazione + ultimo miglio) | ≤ 35 CHF per EUP | modello: 32,8 con la Posta, 32,0 con due corrieri |
| Costo attuale del secondo corriere verso gli stessi micro-hub | ≥ 45 CHF per EUP, dai suoi dati | è da qui che viene il vantaggio del bundling (modello: 52) |
| Tempo per roll container, scarico e carico | ≤ 1 min (D09e) | decide gli addetti di notte (docs/06) |
| Scarico di un container CST di prova | ≤ 4 min (D09a) | solo se CST fornisce prototipi di container; altrimenti resta un'ipotesi |
| Costo di movimentazione per movimento | ≤ 5,28 CHF (H01) | il parametro che pesa di più |
| EUP per fermata ai micro-hub | ≥ 4 | modello: 4,6 con la Posta, 4,9 con due corrieri |
| Consegne tra le 04:00 e le 08:00 | ≥ 98% | finestra D10c |
| Corrieri aderenti | 2 dal mese 4, lettera d'intenti del 3° | break-even a circa 3 corrieri |
| Km di camion diesel in città evitati | misurati contro la settimana prima | beneficio pubblico |
| Gestori dei micro-hub soddisfatti | ≥ 4 su 5 | disponibilità a pagare dei riceventi |

**Go per la scala** se, con 2 corrieri: costo variabile della catena hub ≤ 35 CHF per EUP, costo attuale del secondo corriere ≥ 45,
puntualità ≥ 98%, ≤ 1 min per roll container e lettera d'intenti di un terzo corriere.

**Partner (tutti proposti, nessuno ancora contattato):** Posta (corriere di base e filiali come micro-hub), Planzer (secondo corriere),
Città di Zurigo (permessi, finestre, spazi), CST (dati e accompagnamento), ewz (ricarica).

## Limiti
- Fattori di emissione stimati (vedi sopra); rumore e inquinanti locali solo in modo qualitativo.
- I livelli della matrice sono nostre valutazioni: vanno validati con 3–4 interviste (Posta, Planzer, un gestore di filiale, la città).
- Premi e ricavi hanno prezzi di riferimento dal Data Pack, ma quote di adozione nostre (B04, B07, B09).
- Il costo del pilota non include l'eventuale contributo della città o di CST.

## Come usarlo
```bash
.venv/bin/python -m pytest -q tests
```
Pagina **Business** nell'app, con quattro schede. Nella barra laterale: posizione dell'hub, corrieri e ipotesi di ricavo.
