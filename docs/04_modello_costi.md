# Fase 3: modello dei costi

Codice: `archive/v1_streamlit/src/cst/cost_model.py`. Test: `archive/v1_streamlit/tests/test_cost_model.py` (11 verifiche, con parametri congelati in `archive/v1_streamlit/tests/fixtures/`).
Pagina live: `archive/v1_streamlit/app/pages/1_Modello_dei_costi.py`. Tutti i numeri vengono da `data/ipotesi.csv`; gli id tra parentesi sono le righe del registro.

## Come è costruito
**Unità.** I carichi sono in roll container (RC); i risultati sono per EUP. 1 EUP = 1 container CST = 2 RC.

**Regole di simmetria tra le due catene**
- Stesso tempo per roll container caricato o scaricato: 1 min (D09e).
- Stesso tempo fisso per fermata: 10 min (L05).
- Stessa distanza tra micro-hub: 2,3 km (L03).
- Stesso riempimento dei mezzi: 85% (D06c).
- Stesso indice salariale (H08), applicato alla quota autista delle tariffe orarie, al personale dell'hub e alla quota personale della movimentazione.
- I supplementi valgono per tutti i tratti su strada di entrambe le catene.

**Camion diretto** (benchmark D6). Costo di un viaggio = km × tariffa variabile + ore × tariffa fissa (autista incluso).
- **A, depositi:** semirimorchio 40 t, 54 RC, 1 fermata.
- **B, micro-hub:** camion 18 t, 30 RC. **Ogni corriere consegna solo i propri pacchi**, quindi le fermate di Planzer, DPD e DHL
  sono molto più piccole di quelle della Posta. Il costo è la media pesata sui volumi dei corrieri aderenti.

**Catena hub, senza la funicolare** (che è l'incognita):
1. **Movimentazione:** 3 movimenti extra a costo pieno escluso affitto (H01, 5,28 CHF per EUP). Uno al consolidamento e uno di carico
   all'hub di distribuzione (schema del handbook), più lo scarico del container (regola 5).
2. **Spazio hub:** area = max(superficie minima, m² per EUP × EUP al giorno) × affitto, più il personale fisso.
3. **Ultimo miglio:**
   - **A:** camion elettrico 18 t pieno verso il deposito.
   - **B:** il modello sceglie il mezzo più economico tra furgone, camion elettrico e bici. L'hub unisce i corrieri aderenti (D11e),
     quindi le sue fermate sono più grandi di quelle di ogni singolo corriere: è l'effetto bundling.

**Margine funicolare** = costo del camion diretto − costo della catena hub. Il **margine pesato** usa la quota di volume verso i
micro-hub (D11b), perché la funicolare è una sola. Le due viste, costo pieno e con supplementi, sono sempre affiancate.

## Risultati nel caso base (solo Posta, hub al bordo città)
| CHF per EUP | A, depositi | B, micro-hub |
|---|---|---|
| Camion diretto | 26,7 | 47,2 |
| Catena hub: movimentazione | 15,8 | 15,8 |
| Catena hub: spazio | 2,9 | 2,9 |
| Catena hub: ultimo miglio | 15,5 (camion 18 t elettrico) | 18,9 (camion 18 t elettrico, 2 fermate) |
| **Margine funicolare, costo pieno** | **−7,5** | **+9,6** |
| Margine funicolare, con supplementi | −10,4 | +10,8 |
| Tempo di consegna: camion / hub | 173 / 231 min | 146 / 217 min |

**Margine pesato: −3,3 CHF per EUP a costo pieno, −5,1 con i supplementi.** Nel caso base la funicolare non lascia margine,
ma ci va vicino.

## Le leve
| Scenario | Margine pesato, costo pieno | Con supplementi |
|---|---|---|
| Caso base | −3,3 | −5,1 |
| Hub urbano invece che al bordo città | −0,6 | −0,9 |
| 4 corrieri aderenti invece della sola Posta | +1,2 | +0,5 |
| Hub urbano + 4 corrieri | **+3,9** | **+4,8** |
| Movimentazione al costo pieno minimo (3,25 CHF) | +2,8 | +2,1 |
| Senza i due movimenti extra (H04 e H06) | +7,3 | +7,4 |
| Flotta usata solo dalle 4 alle 8 (1.200 ore all'anno) | −6,2 | −9,7 |

## Break-even, sui tre assi del handbook
- **Pallet per fermata:** nel segmento B il margine resta **positivo tra 0,5 e 12 EUP per fermata**. Nel segmento A resta negativo.
- **Distanza tra le fermate:** quasi nessun effetto (da −3,3 a −3,1 tra 1 e 6 km). Pesa su entrambe le catene allo stesso modo.
- **Volume giornaliero:** il margine migliora col volume ma **resta negativo fino a 120.000 pacchi al giorno**. Sotto i 10.000 pacchi
  al giorno il costo fisso dell'hub lo fa crollare (−9,2 a 10.000, −30 a 3.000).
- **Quota verso i micro-hub:** margine pesato positivo dal **45%**. Oltre il 40% però ogni micro-hub riceve circa 8 EUP al giorno o più,
  e non è più una fermata piccola: leggere il dato con cautela.
- **Corrieri aderenti:** margine pesato positivo da **circa 3 corrieri** (3,5 con i supplementi).

## Cosa dicono i numeri
1. **I depositi non si vincono.** Un semirimorchio pieno costa 27 CHF per EUP; la sola movimentazione extra ne costa 16.
2. **I micro-hub sì, e il bundling moltiplica il vantaggio:** il margine B passa da +9,6 con la sola Posta a **+25,7 con 4 corrieri**.
   I corrieri più piccoli oggi consegnano fermate minuscole a costi alti.
3. **Il messaggio per il pitch:** CST conviene come rete di distribuzione neutra e condivisa verso destinazioni piccole,
   non come sostituto del camion verso i grandi depositi.
4. **Il parametro che pesa di più è la movimentazione** (H01, H04, H06). Va chiarito con i mentor come si conta.
5. **Hub urbano meglio del bordo città.** L'affitto più caro (+0,8 CHF per EUP) è più che compensato da un ultimo miglio più corto. (Valori con L02b = 4 km, calibrata sui giri reali in fase 4; con i giri OR-Tools: −0,6 solo Posta, +3,7 con 4 corrieri.)
6. **Tempi:** la catena hub è **circa 1–1,2 ore più lenta**, perché la funicolare impiega 108 minuti per 65 km a 36 km/h.
   I pacchi viaggiano di notte, quindi conta l'arrivo prima delle 7, non la velocità.

## Domande per Stefan Burlet (in ordine di impatto)
1. Il costo pieno del foglio 4A vale per movimento o per passaggio completo? Il "+1 handling" al consolidamento si aggiunge al carico del camion?
2. Quanto costa e quanto dura lo scarico di un container CST?
3. Quanti pacchi per roll container, quale peso medio e quali misure dei roll (per la capacità del semirimorchio)?
4. Quale quota dei pacchi può andare ai micro-hub o ai punti di ritiro invece che ai depositi dei corrieri?

## Limiti
- **Il bundling è un limite superiore.** Per i corrieri piccoli il benchmark usa un camion 18 t anche per fermate minuscole.
  Nella realtà userebbero furgoni o unirebbero i giri con la propria rete, quindi il loro costo diretto, e il vantaggio di CST, sono sovrastimati.
- L'ultimo miglio è ancora **analitico** (distanze medie L01–L03, L08). La fase 4 lo sostituisce con i giri reali di OR-Tools.
- Le tariffe orarie dei veicoli presuppongono 2.000 ore all'anno. Se la flotta lavora solo dalle 4 alle 8 il margine scende di circa 3 CHF.

## Come usarlo
```bash
.venv/bin/python -m pytest -q tests
```

```bash
streamlit run archive/v1_streamlit/app/streamlit_app.py
```
La pagina **Modello dei costi** è nel menu a sinistra. Se l'app era già aperta, va riavviata per vedere la nuova pagina.
In demo: la giuria può muovere i pallet per fermata ("Imposta EUP per fermata") e l'indice salariale.
