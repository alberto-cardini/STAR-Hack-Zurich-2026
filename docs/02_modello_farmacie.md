# Modello CST Zurigo – farmacie: come funziona e cosa non considera

Stato al 2026-12-05. Codice in `model/`, lancio con `python model/run.py` (`--quick` per la prova veloce,
`--products pharmacy,parcels,construction` per gli altri prodotti). Output in `out/`.

## 1. Come funziona

### 1.1 Dati di partenza (`osm.py`)
- Da OpenStreetMap (Overpass) si scaricano le **farmacie del comune di Zurigo**: sono i punti di consegna.
- Si scaricano anche le **aree industriali di Zurigo e della prima cintura**: sono i siti candidati per l'hub.
  Di ogni area si legge il poligono, quindi si conosce la superficie del lotto.
- Tutto viene salvato in cache in `data/`, così la demo non dipende dalla rete.

### 1.2 Posizione dell'hub (`hub.py`)
Il sito si sceglie con tre filtri in sequenza.
1. **Equità.** Per ogni sito si calcola la distanza stradale dalla farmacia più lontana. Restano solo i siti al
   massimo il 25% peggiori del sito più equo possibile (il "1-center").
2. **Grandezza** (si dimensiona sul picco, al massimo la capacità oraria della funicolare, 1'800 container). Il lotto deve contenere la superficie necessaria: pallet al giorno per m² per pallet, più posti
   e colonnine per i veicoli.
3. **Costo.** Tra i siti rimasti vince quello con il costo annuo più basso: affitto della sua zona (centro,
   city edge, periferia) per la superficie, più il costo dei tragitti hub → farmacie. I tragitti sono stimati
   senza calcolare i giri, con l'approssimazione continua di Daganzo: ogni pallet paga la sua quota di andata e
   ritorno di un veicolo pieno.

Il risultato si confronta sempre con il sito più equo e con quello che minimizza i soli tragitti, così la
scelta è giustificata davanti alla giuria.

### 1.3 Giri dei veicoli (`vrp.py`, Google OR-Tools)
Per ogni scenario si risolvono **due problemi di giri con finestre orarie (VRPTW)**:
- **catena CST:** i veicoli partono dall'hub in città (e-cargo bike, e-van, e-truck 18 t);
- **camion diretto:** i veicoli partono dal consolidation hub a 50 km (furgone diesel o camion 18 t diesel),
  in autostrada fino all'ingresso in città, poi nel traffico urbano.

Vincoli:
- capacità di ogni veicolo, presa come il minimo fra superficie e peso;
- finestra di consegna prima dell'apertura delle farmacie;
- divieto notturno per i veicoli oltre 3.5 t;
- durata massima del turno.

Il solver sceglie da solo quanti veicoli usare e di che tipo.

### 1.4 Costo per pallet (`chain.py`)
Ogni costo entra in **una sola di due basi**, mai sommate fra loro (regola 6 del handbook):
- **COST, costi pieni.** Tariffe ASTAG dei veicoli, supplemento notturno di legge sulla quota autista,
  supplementi di congestione e carburante, handling in hub (scarico del container CST più un movimento) con il
  personale calcolato dal salario mediano di Zurigo, affitto dell'hub, colonnine di ricarica.
- **PRICE, prezzi di mercato.** Le stesse ore veicolo con il supplemento fuori orario di mercato, handling a
  tariffa Citytrans, personale a tariffa di mercato, goods receipt, supplementi Swiss Post Cargo per spedizione.

In entrambe le basi il risultato centrale è:

> **max costo funicolare per pallet = costo camion diretto − (ultimo miglio + handling + spazio hub + box isotermici)**

Sotto quel valore la catena CST costa meno del camion diretto. La base COST dà il numero ufficiale. La base
PRICE dice quanto CST potrebbe farsi pagare a prezzi di mercato.

**Squadra minima in hub.** Il personale costa almeno una persona presente per tutte le ore di apertura: dalle 03
alle 08 per il giro del mattino (con il supplemento notturno fino alle 06) e, se ci sono restock, per tutta la
fascia dei restock più 2 ore. Il personale calcolato a minuti per pallet è già nello handling; il modello aggiunge
solo la differenza, sul giro del mattino e sui restock. Gli autisti dei restock sono invece on-call: si pagano
solo le ore di giro più la preparazione.

Il modello calcola anche:
- **lead time:** viaggio in funicolare, attesa per spedire il volume del giorno, sosta in hub, giro;
- **CO₂** per pallet, per le due catene;
- **personale dell'hub** in FTE;
- **investimento nella flotta** e utilizzo annuo dei veicoli;
- **pallet e container al giorno in funicolare** (mattino più restock) e quota della capacità usata.

### 1.5 Catena del freddo
- **Veicoli a temperatura controllata per tutti**, sia per il camion diretto sia per l'ultimo miglio: per le
  norme GDP anche i farmaci a 15–25 °C viaggiano controllati. Il supplemento si applica all'intera tariffa del
  veicolo.
- **Merce a 2–8 °C** (insuline, vaccini, biologici), che è una quota della merce:
  - in hub ha bisogno di una cella fredda, pagata al costo minimo del deposito freddo per quella quota di
    superficie;
  - lo handling costa di più.
- **Box isotermici solo per la catena CST**, perché il container della funicolare non è refrigerato. La merce
  2–8 °C fa quel tratto in box passivi con piastre eutettiche.

Ogni voce del freddo è stampata a parte, per mostrare quanto pesa.

### 1.6 Restock extra in giornata
I corrieri usano già oggi i loro hub, quindi un restock fatto da loro non rifarebbe i 100 km di autostrada: su
questo non c'è risparmio da contare. Il valore della funicolare è un altro: **permette consegne che oggi non si
fanno**. Le farmacie vorrebbero più rifornimenti in giornata, ma oggi non conviene a nessuno farli. La
funicolare porta merce all'hub in continuo, quindi la catena CST li può offrire.

Per questo i restock sono **consegne extra, solo della catena CST**, senza confronto con il camion diretto:
- da 1 a 5 restock al giorno; l'arco della giornata (9–18) è diviso in fasce uguali, e in ognuna la richiesta
  arriva a un'ora casuale (seed fisso, scenari riproducibili);
- ogni farmacia, indipendentemente dalle altre, chiede un roll container con una certa probabilità;
- la merce parte alla richiesta, fa la funicolare (83 min) e la sosta in hub, e va consegnata entro 3 ore
  dalla richiesta;
- ogni restock è un VRPTW a sé dall'hub. I veicoli del mattino si riusano, e la flotta è il massimo per tipo;
- **guadagno netto** di un restock = ricavo − (ultimo miglio + handling diurno + box isotermici). Lo spazio in
  hub non cresce, perché i restock passano senza sosta lunga;
- ricavo per consegna: come proxy si usa il prezzo Post per la consegna in una finestra di 2 ore. È un dato CST
  ed è prudente, perché è solo un supplemento e non un nolo intero.

Il margine giornaliero diventa:

> **margine giornaliero = risparmio sul giro del mattino + guadagno netto di tutti i restock extra**

È il budget massimo al giorno per pagare la funicolare. Diviso per tutti i pallet trasportati in giornata
(mattino più restock) dà il costo massimo di funicolare per pallet. Il modello riporta anche il costo di una
consegna extra: è il prezzo minimo che CST deve chiedere perché il restock non sia in perdita.

### 1.7 Alimenti freschi in parallelo (volume per la funicolare)
Gli alimenti non servono per il margine ma per **riempire la funicolare**, riusando la catena del freddo delle
farmacie.
- **Clienti:** supermercati (Coop, Migros, Denner, Aldi, Lidl…) e mercati del fresco di Zurigo, da OpenStreetMap.
- **Merce:** freschi a 2–8 °C su roll container, che arrivano in hub con la funicolare nella stessa notte delle
  farmacie. Sulla funicolare viaggiano con coperture isotermiche; in hub stanno in cella fredda.
- **Consegna:** prima dell'apertura dei negozi.
- **Flotta in due livelli, in un unico VRPTW del mattino:**
  - **flotta A** = i veicoli del giro farmacie, già pagati. Caricano alimenti dove resta spazio, con un vano
    multi-temperatura; le farmacie possono essere servite solo da questa flotta;
  - **flotta B** = e-truck refrigerati dedicati, per tutto quello che la flotta A non riesce a smaltire.
- **Costo degli alimenti, incrementale:** giro congiunto meno giro delle sole farmacie, più handling con
  supplemento freddo, cella fredda, coperture isotermiche e colonnine della flotta B.
- **Output:** pallet di alimenti al giorno, quanti viaggiano sulla flotta farmacie e quanti sulla flotta
  dedicata, pallet totali in funicolare; come informazione anche il confronto con il camion diretto refrigerato.

### 1.8 Scenari (`run.py`)
- **Base:** un grossista, un roll container per farmacia, un giro al mattino.
- **Restock extra:** il giro del mattino più da 1 a 5 restock in giornata.
- **Sensitività:**
  - 2 e 3 grossisti sugli stessi giri (effetto bundling);
  - quota di merce a 2–8 °C più bassa o più alta;
  - veicoli senza obbligo GDP;
  - consegne più grandi per farmacia.

Output:
- `scenarios.csv`: tutte le voci di ogni scenario;
- `hub_candidates.csv`: la classifica dei siti candidati con i motivi di esclusione;
- `wtp_matrix.csv`: quanto pagano oggi i mittenti per ogni servizio a orario;
- `data_pack_6_7.csv`: i fogli 6 e 7 del Data Pack compilati con le nostre scelte;
- `map.html`: mappa con farmacie, siti candidati, hub e giri.

## 2. Dati del Data Pack che non entrano nel costo

| Foglio | Dato | Come è trattato oggi |
|---|---|---|
| 1 Road Baseline | semirimorchio elettrico 40 t | definito, ma in nessuna flotta |
| 1 Road Baseline | semirimorchio diesel 40 t | solo nella sensitività di pacchi e cantieri, non delle farmacie |
| 1 Road Baseline | preavviso, appuntamento, slot booking, consegna entro le 10 / 12, orario fisso, finestra di 2 h | solo nella matrice WTP; nel costo entra solo "consegna entro le 08:00" |
| 1 Road Baseline | consegna al piano | formula presente, quota a zero: nessun effetto |
| 1 Road Baseline | cambio pallet | disattivato: le farmacie ricevono roll container, non pallet |
| 1 Road Baseline | nota sul consumo dei camion elettrici | non usata |
| 2 Vehicle Costs | colonne "totale per ora" e "totale per km" | non usate: si usano variabile e fisso separati |
| 2 Vehicle Costs | prezzo d'acquisto, vita utile, km all'anno | solo come output (investimento, utilizzo): sono già dentro la tariffa oraria |
| 2 Vehicle Costs | ore all'anno | non usate |
| 3 Hub Space | costo di un hub nuovo | calcolato, ma usato solo se si sceglie di costruire; di default l'hub si affitta |
| 3 Hub Space | **quota di uso complementare** (superficie affittabile a terzi) | **non usata**: sarebbe un ricavo aggiuntivo |
| 4 Handling | voce "personale" della stima a costo pieno | sostituita dal calcolo con il salario mediano; resta come controllo nei test |
| 4 Handling | voce "edificio" della stima a costo pieno | sostituita dall'affitto esplicito, per non contarla due volte |
| 4 Handling | tariffa di cross-docking | non usata direttamente: nella base PRICE si usano scarico più un movimento |
| 4 Handling | piece picking | formula presente, nessun prelievo: il picking lo fa il grossista |
| 5 System | tempo di ciclo | non usato direttamente: equivale alla capacità oraria, che è usata |
| 8 Staff & Emissions | rimando al calcolatore energieschweiz | non usato |
| Data Pack | **documento con i fattori di emissione mobitool per tutti i veicoli** | **non letto**: per camion 18 t, 40 t e furgoni elettrici si usano valori proxy o assunti |

Le due lacune che contano:
1. **Fattori di emissione mobitool.** Senza, la CO₂ del camion diretto è sottostimata: per l'18 t si usa il
   valore del camion 3.5–7.5 t.
2. **Uso complementare dell'hub.** È il ricavo da spazio affittato a terzi che il handbook chiede tra i ricavi
   aggiuntivi.

## 3. Cosa il modello non considera

**Rete e tempi**
- Le distanze sono in linea d'aria per un fattore di tortuosità, non sulla rete stradale reale.
- La velocità urbana è unica per tutti i veicoli e per tutte le ore.
- Dentro una singola onda (mattino o un restock) ogni veicolo fa un solo giro.
- Il turno massimo dell'autista è controllato per singolo giro, non sulla somma della giornata.
- I restock extra sono volume in più: non tolgono merce al giro del mattino. Il ricavo per consegna è un proxy
  (prezzo Post della finestra di 2 ore): il prezzo vero che le farmacie pagherebbero va verificato.
- L'hub non tiene scorte. Ogni restock aspetta la funicolare, quindi la catena CST non regge scadenze sotto le
  2 ore circa. Uno stock dei prodotti più richiesti in hub lo risolverebbe, ma non è modellato.

**Hub e funicolare**
- L'hub si dimensiona con un rapporto fisso di m² per pallet: niente layout, baie o code.
- La funicolare entra solo come tempo di viaggio e attesa media, non come simulazione (guasti, picchi).

**Volumi**
- Pallet per farmacia, quota di merce fredda e numero di grossisti sono assunzioni etichettate, da verificare
  con i mentor CST.
