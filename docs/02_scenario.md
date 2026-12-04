# Fase 1: scenario

Parte dallo scenario scelto dal team in `docs/01 §4` (pacchi multi-corriere in roll container) e lo rende concreto:
dove, per chi, da dove a dove. Ogni voce è **proposta**: va confermata dal team e, dove indicato, dai mentor CST.

## In una frase
Un **hub di distribuzione CST neutro a Zürich-West** riceve dalla funicolare i roll container dei pacchi
in arrivo dal centro pacchi di **Härkingen**, e li porta **interi** ai depositi urbani dei corrieri e a una rete di
micro-hub e punti di ritiro in città. La consegna pacco per pacco resta ai corrieri.

## Decisioni proposte
| # | Decisione | Proposta | Motivazione | Stato |
|---|---|---|---|---|
| D1 | Città e area | **Città di Zurigo** (~450k abitanti); pilota su Kreis 4, 5 e 9 | traffico denso, open data, lungo il tracciato CST verso Zurigo | proposta |
| D2 | Prodotto | **pacchi multi-corriere** in roll container (da `docs/01`) | criteri di `docs/01 §4` | deciso dal team |
| — | Hub di consolidamento | **Härkingen (SO)** | ci sono il centro pacchi nazionale della Posta e l'estremo ovest del primo tratto CST | proposta, da confermare con i mentor |
| D3 | Hub di distribuzione | **due varianti**: (a) bordo città, Altstetten/Schlieren vicino all'A1; (b) urbano, Zürich-West (Kreis 5) | il case chiede di confrontarle; caso base = bordo città | proposta |
| D4 | Distanza consolidamento → città | **65 km** nel caso base, la distanza stradale reale Härkingen–Zurigo; sensibilità su **50 km**, il riferimento CST | onesto sulla geografia; il valore a 50 km resta confrontabile con gli altri team | deciso dal team |
| D8 | Unità di carico | roll container, 2 per container CST | è già lo standard dei pacchi | proposta |
| D13 | Destinazioni dell'ultimo miglio | depositi urbani dei corrieri + micro-hub e punti di ritiro | definiscono i giri del VRPTW | elenco e coordinate in fase 2 |

## Perché questa geografia regge
- **Härkingen è il punto naturale di partenza.** È uno dei tre centri pacchi nazionali della Posta, insieme a
  Frauenfeld e Daillens; ciascuno smista fino a 25.000 pacchi all'ora. Il primo tratto CST pianificato va da
  Härkingen a Zurigo, passando per Suhr, Spreitenbach e Urdorf.
- **L'hub al bordo città sta sul tracciato.** Altstetten e Schlieren si trovano dove il tracciato CST entra in città
  da Urdorf, e vicino all'A1. Planzer Paket ha già il suo centro di smistamento a Zürich-Altstetten, servito dalla ferrovia.
- **I corrieri sono quelli giusti per il bundling.** La Posta domina il mercato; i concorrenti principali
  sono Planzer, DPD e DHL. Ognuno gira con i propri camion sulla stessa A1 e con i propri furgoni nelle stesse vie.

## Ordine di grandezza dei volumi (stima per la fase 2)
| Passo | Valore | Fonte o ipotesi |
|---|---|---|
| Pacchi Posta 2025 | 186,6 milioni | Posta, risultati annuali 2025 |
| Quota della città di Zurigo | ~5% (popolazione 0,45 su 9,0 milioni) | **ipotesi**: pacchi proporzionali agli abitanti |
| Giorni di consegna | ~300 all'anno (lunedì–sabato) | **ipotesi** |
| Pacchi Posta al giorno verso la città | **~31.000** | calcolo |
| Pacchi per roll container | 30–80 (centrale 50) | **ipotesi aperta (D8b)**, da chiedere ai mentor |
| Roll container al giorno | ~400–1.000 (centrale ~620) | calcolo |
| Container CST al giorno (2 roll ciascuno) | **~200–500 (centrale ~310)** | calcolo |

Per confronto: la funicolare porta 1.800 container all'ora per direzione. **Il solo flusso della Posta verso la città
usa meno di 20 minuti di capacità al giorno**: c'è tutto lo spazio per aggiungere altri corrieri.

## Cosa cambia per il modello
- **Fermate grandi.** Ogni deposito riceve decine di roll container, quindi il costo per pallet dell'ultimo miglio è basso.
  È il caso favorevole: il camion elettrico da 18 t con roll container è il mezzo base, e i furgoni servono i micro-hub.
- **Orari notturni.** I pacchi si smistano di notte e si consegnano dal mattino. Il camion da 18 t non può circolare
  tra le 22 e le 5, quindi l'hub deve consegnare ai depositi tra le **5 e le 7**: è un vincolo forte del VRPTW.
- **Il confronto col camion diretto cambia.** Oggi il camion va da Härkingen al deposito urbano già pieno di roll container.
  Il benchmark (D6) è quindi un **camion pieno su una tratta lunga con 1–2 fermate**, non un giro con tante fermate.
  Questo rende la competizione più difficile: va messo in chiaro nel modello e nel pitch.

## Benchmark del camion diretto (D6, proposta)
Due benchmark, uno per tipo di destinazione, perché un solo camion "medio" sarebbe contestabile in giuria.

| | A: depositi dei corrieri | B: micro-hub e punti di ritiro |
|---|---|---|
| Veicolo | semirimorchio 40 t diesel | camion 18 t diesel |
| Capacità | 33 EUP (66 roll container) | 15 EUP (30 roll container) |
| Riempimento medio | 85% (sensibilità 70–100%) | 85% (sensibilità 70–100%) |
| Fermate | 1 | 3, con 15 km di giro in città |
| Tratta | Härkingen → Zurigo, 65 km; ritorno con vuoti e resi | uguale |
| Tempi | 30 min di carico; 20 min di accosto + 30 min di scarico | 20 min di carico; 20 + 10 min per fermata |
| **Costo per EUP** | **≈ 21 CHF** senza supplementi, **≈ 24** con traffico e carburante | **≈ 51 CHF** senza supplementi, **≈ 59** con supplementi |

Ipotesi nostre: 33 EUP è la capacità standard di un semirimorchio da 13,6 m; 15 EUP per il 18 t viene da D7a;
velocità di 55 km/h fuori città e 20 km/h in città. Le tariffe sono quelle CST (foglio 1).
I supplementi del 15,3% sono prezzi, non costi (D5): nel caso base li mostriamo a parte, come effetto della congestione futura.

**Prima lettura** (solo a spanne, da rifare nel modello):
- **A, depositi:** la catena hub costa circa 22–32 CHF per EUP (2 movimenti extra a costo pieno, un camion elettrico
  da 18 t dall'hub al deposito, lo spazio dell'hub). **Contro i 21–24 del camion pieno il margine per la funicolare è
  nullo o negativo.**
- **B, micro-hub:** la catena hub costa circa 38–46 CHF per EUP contro 51–59. **Il margine per la funicolare è di circa 5–21 CHF per EUP.**
- **Messaggio per il pitch:** CST non batte il camion pieno verso un grande deposito. Vince quando unisce i flussi
  verso tante destinazioni piccole, cioè il bundling tra corrieri.

Da chiedere ai mentor: i corrieri hanno deroghe al divieto notturno per i mezzi oltre 3,5 t? Se sì, il benchmark A diventa più flessibile negli orari.

## Rischi da dichiarare
- **Stato di CST:** a settembre 2025 l'Ufficio federale dei trasporti ha sospeso la pianificazione del primo tratto,
  perché alcune condizioni non erano soddisfatte. Il pilota quindi **non può usare la funicolare**: deve simulare
  la catena hub con un camion navetta o la ferrovia fino all'hub urbano, e misurare solo ultimo miglio e bundling.
- I corrieri non amano condividere dati e infrastruttura (già in `docs/01`).
- La conversione pacchi → roll container → EUP è un'ipotesi da etichettare.

## Domande per i mentor (fase 1)
1. Il primo tratto parte davvero da Härkingen? Quale distanza vi aspettate che usiamo, 50 km o quella reale?
2. Dove immaginate gli hub di distribuzione a Zurigo, al bordo città o in centro?
3. Quanti pacchi per roll container usate come riferimento?
4. La Posta è ancora azionista e partner di CST?
5. Nel benchmark, il camion diretto va al deposito del corriere o al cliente finale?

## Fonti
- [Posta: risultati 2025, 186,6 milioni di pacchi](https://www.post.ch/en/about-us/news/2026/solid-result-and-growing-pressure-to-take-action)
- [Posta: capacità dei centri pacchi di Härkingen, Frauenfeld e Daillens](https://www.swisspost.ch/en/about-us/media/press-releases/2014/swiss-post-upgrading-parcel-centres)
- [Cargo Sous Terrain, tracciato e stato del progetto](https://en.wikipedia.org/wiki/Cargo_Sous_Terrain)
- [swissinfo: critiche agli hub di Zurigo e Spreitenbach](https://www.swissinfo.ch/eng/swiss-perspectives/concerns-raised-over-swiss-underground-freight-plans/77791905)
- [Avenir Suisse 2025: la Posta domina, concorrenti Planzer, DPD e DHL](https://cdn.avenir-suisse.ch/production/uploads/2025/09/2025-09_essentials_28_post_de-1.pdf)
- [Planzer Paket: centro di smistamento a Zürich-Altstetten](https://www.ordertracker.com/de/versanddiensten/planzer-paket)
