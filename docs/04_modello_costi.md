# Fase 3: modello dei costi

Codice: `src/cst/cost_model.py`. Test: `tests/test_cost_model.py` (9 verifiche a mano). Pagina live: `app/pages/1_Modello_dei_costi.py`.
Tutti i numeri vengono da `data/ipotesi.csv`; gli id tra parentesi sono le righe del registro.

## Come è costruito
**Unità.** I carichi sono in roll container (RC); i risultati sono per EUP. 1 EUP = 1 container CST = 2 RC.

**Camion diretto** (benchmark D6). Costo di un viaggio = km × tariffa variabile + ore × tariffa fissa (autista incluso).
- **A, depositi:** semirimorchio 40 t, **54 RC** (non 66: in 13,6 m stanno 3 RC affiancati per 18 file), riempimento 85%, 1 fermata.
- **B, micro-hub:** camion 18 t, 30 RC, più fermate. Il camion porta **solo i pacchi del suo corriere**, quindi le sue fermate sono piccole.

**Catena hub, senza la funicolare** (che è l'incognita):
1. **Movimentazione:** 3 movimenti extra a costo pieno escluso affitto (H01, 5,28 CHF per EUP). Uno al consolidamento e uno di carico
   all'hub di distribuzione (schema del handbook), più lo scarico del container (regola 5).
2. **Spazio hub:** area = max(superficie minima, m² per EUP × EUP al giorno) × affitto, più il personale fisso. Così il volume conta:
   sotto i ~10.000 pacchi al giorno il costo fisso pesa.
3. **Ultimo miglio:**
   - **A:** camion elettrico 18 t pieno verso il deposito.
   - **B:** il modello sceglie il mezzo più economico tra furgone, camion elettrico e bici. L'hub **unisce i corrieri aderenti** (D11e):
     fermate più grandi a parità di destinazioni. È l'effetto bundling.

**Margine funicolare** = costo del camion diretto − costo della catena hub, per segmento. Il **margine pesato** usa la quota di
volume verso i micro-hub (D11b), perché la funicolare è una sola.

**Due viste, sempre affiancate:**
- costo pieno (D5);
- con supplementi. Traffico e carburante si applicano a tutti i tratti su strada; traffico anche all'ultimo miglio; carburante solo ai diesel.
  Il fuori orario prima delle 7 si applica a entrambe le catene, la notte al personale dell'hub.

## Risultati nel caso base
| CHF per EUP | A, depositi | B, micro-hub |
|---|---|---|
| Camion diretto | 25,2 | 48,6 |
| Catena hub: movimentazione | 15,8 | 15,8 |
| Catena hub: spazio | 2,9 | 2,9 |
| Catena hub: ultimo miglio | 18,7 (camion 18 t elettrico) | 22,2 (camion 18 t elettrico, 2 fermate) |
| **Margine funicolare, costo pieno** | **−12,3** | **+7,7** |
| Margine funicolare, con supplementi | −17,6 | +7,9 |
| Tempo di consegna: camion / hub | 151 / 245 min | 150 / 238 min |

**Margine pesato: −7,3 CHF per EUP a costo pieno, −11,3 con i supplementi.** Nel caso base la funicolare non può costare nulla.

## Cosa dicono i numeri
1. **I depositi non si vincono.** Un semirimorchio pieno costa 25 CHF per EUP; la sola movimentazione extra ne costa 16.
2. **I micro-hub sì:** +7,7 CHF per EUP, e il margine resta positivo per ogni dimensione di fermata tra 1 e 12 EUP.
3. **Break-even:** il margine pesato diventa positivo quando **almeno il 74% del volume** va ai micro-hub.
   Per il pitch: CST conviene come rete di distribuzione fine, non come sostituto del camion verso i grandi depositi.
4. **Il parametro che pesa di più è la movimentazione.**
   - Con il costo pieno minimo (3,25 CHF) il margine pesato sale a −1,2.
   - Senza i due movimenti extra il margine pesato è +3,3.
   - Va chiarito con i mentor se il "+1 handling" al consolidamento sostituisce il carico del camion o si aggiunge.
5. **Hub urbano meglio del bordo città.** Margine pesato −3,9 contro −7,3: l'affitto più caro (+0,8 CHF per EUP) è più che compensato
   da un ultimo miglio più corto.
6. **Il bundling aiuta poco nel segmento B:** da +7,7 con 1 corriere a +10,8 con 4. Il camion elettrico è già pieno con 2 fermate.
7. **Tempi:** la catena hub è **circa 1,5 ore più lenta**. La funicolare impiega 108 minuti per 65 km a 36 km/h, contro circa 70 minuti in camion.
   I pacchi viaggiano di notte, quindi conta l'arrivo prima delle 7, non la velocità.

**Il caso migliore realistico** (hub urbano, 4 corrieri, movimentazione a 3,25 CHF, nessun movimento extra al consolidamento):
**+6,5 CHF per EUP** di margine pesato.

## Domande per Stefan Burlet (in ordine di impatto)
1. Il costo pieno del foglio 4A vale per movimento o per passaggio completo? Il "+1 handling" al consolidamento si aggiunge al carico del camion?
2. Quanto costa e quanto dura lo scarico di un container CST?
3. Quanti pacchi per roll container e quale peso medio?
4. Quale quota dei pacchi può andare ai micro-hub o ai punti di ritiro invece che ai depositi dei corrieri?

## Limiti
- L'ultimo miglio è ancora **analitico** (distanze medie L01–L03). La fase 4 lo sostituisce con i giri reali di OR-Tools.
- Le tariffe orarie dei veicoli presuppongono 2.000 ore all'anno; se la flotta lavora solo dalle 4 alle 8 servono 1.200 ore (L06),
  e il margine pesato scende di circa 3,6 CHF.

## Come usarlo
```bash
.venv/bin/python -m pytest -q tests
```

```bash
streamlit run app/streamlit_app.py
```
La pagina **Modello dei costi** è nel menu a sinistra. Se l'app era già aperta, va riavviata per vedere la nuova pagina.
