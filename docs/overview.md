# Overview del modello CST Zurigo

Questo documento spiega cosa calcola il modello, come funziona ogni stage, ogni scelta e ogni assunzione. Le fonti
con i link sono in `docs/fonti.md`.

Ogni valore porta un'etichetta di fonte:
- **[CST]**: Data Pack del caso. È riservato: non pubblicarlo.
- **[EXT]**: fonte esterna pubblica.
- **[ASS]**: assunzione del team, da validare con i mentor.

Il codice è in `model/`. Tutti i parametri sono in `model/params.py`, ciascuno con la sua etichetta.

---

## 1. La domanda e la risposta del modello

**Domanda.** La funicolare CST porta la merce dal consolidation hub fuori città (a 30 o 50 km) a un hub
in città. Da lì i veicoli elettrici fanno l'ultimo miglio. Questa infrastruttura conviene ai trasportatori?

**Risposta del modello.** Per ogni prodotto calcola il **margine massimo**, cioè quanto il trasportatore risparmia
passando da CST invece di mandare il camion diretto in città. Su questo budget CST fissa il prezzo della funicolare.

```
max main haul per pallet (EUP) = costo camion diretto per EUP
                                 − (ultimo miglio dall'hub + handling in hub + spazio in hub
                                    + box isotermici + personale minimo in hub)
margine al giorno = max main haul × EUP al giorno  (+ guadagno netto dei restock extra)
```

- Il margine è il **tetto** di quello che CST può farsi pagare per la tratta in funicolare, non un ricavo.
  La demo non chiede il prezzo della funicolare: lo decide CST stando sotto questo tetto.
- Se il margine è **positivo**, la catena CST costa meno del camion diretto anche prima di pagare la funicolare.
  Se è **negativo**, il prodotto conviene solo per altri motivi: volume, CO₂, accesso notturno.
- **Base di calcolo: COSTI PIENI** (regola 6 dell'handbook: costo e prezzo non si sommano mai). Tariffe ASTAG,
  salari lohncheck, affitti. Esiste anche una base PREZZI, con le tariffe Citytrans e Swiss Post Cargo e 94 CHF/h
  di personale. È in `run.py` per la matrice della disponibilità a pagare, ma non nella demo.

---

## 2. Pipeline

| Stage | File | Cosa fa |
|---|---|---|
| 1. Punti di consegna | `osm.py` | Scarica da OpenStreetMap i POI di Zurigo per prodotto e le aree industriali candidate per l'hub |
| 2. Hub | `hub.py` | Sceglie il sito dell'hub secondo tre criteri: equità, grandezza, costo |
| 3. Giri | `vrp.py`, `chain.py` | VRPTW con OR-Tools per la catena CST (dall'hub) e per il camion diretto (dal consolidation hub) |
| 4. Costi e margine | `chain.py` | Costo per EUP delle due catene e max main haul. Restock extra. Alimenti sulla flotta delle farmacie |
| 5. Scenari e demo | `demo_data.py`, `demo_template.html` | Griglia di scenari precalcolati, poi `out/demo.html` offline con slider |
| Report | `run.py` | Mappa (`out/map.html`), candidati hub, scenari di sensitività, base PREZZI, matrice WTP |
| Check | `test_model.py` | Self-check con assert (capacità, costi, coerenza) |

**Comandi:**
- `python model/demo_data.py`: griglia completa. Ci vuole qualche decina di minuti.
- `python model/demo_data.py --quick`: solo 0 e 2 restock.
- `python model/run.py --products pharmacy,food`: report.
- `python model/test_model.py`: self-check.

---

## 3. Stage 1: i punti di consegna (OpenStreetMap)

I dati vengono da Overpass API. La cache è in `data/osm_*.json`; la query si rifà solo se il file non esiste.

| Prodotto | POI | Query OSM | N. |
|---|---|---|---|
| Farmacie | farmacie | `amenity=pharmacy`, comune di Zurigo | 101 |
| Alimenti freschi | supermercati e mercati | `shop=supermarket`, `amenity=marketplace` | 174 |
| Posta | uffici postali e agenzie | `amenity=post_office` | 36 |
| Edilizia | cantieri | `landuse=construction`, `building=construction` | 337 |
| Ricambi auto | officine | `shop=car_repair`, nel rettangolo della città | 117 |
| Gastronomia | ristoranti, caffè, bar, pub, fast food, birrerie all'aperto | `amenity=restaurant\|cafe\|bar\|pub\|fast_food\|biergarten`, nel rettangolo della città | 2'580 |
| Ospedali e mense | ospedali, case di cura, mense | `amenity=hospital\|nursing_home\|canteen`, `social_facility=nursing_home`, nel rettangolo della città | 82 |
| Candidati hub | aree industriali con geometria | `landuse=industrial` su Zurigo e prima cintura | 100 |

**Scelte e limiti:**
- **Posta.** I centri di distribuzione (Zustellbasis, Briefzentrum, Paketzentrum) non sono in OSM, quindi il modello
  consegna agli uffici postali.
- **Rettangolo invece del confine comunale.** Per officine, gastronomia e ospedali la query sul confine comunale
  andava in timeout (errore 504). Il rettangolo 47.32–47.44 N, 8.44–8.63 E include anche qualche punto appena
  fuori città.
- **Mense.** In OSM mancano quasi tutte le mense aziendali e scolastiche: il volume delle strutture è sottostimato.
- **Superficie dei lotti candidati.** Viene dal poligono OSM (formula di Gauss su proiezione locale).

---

## 4. Stage 2: dove mettere l'hub (`hub.py`)

### Domanda di partenza

Per ogni prodotto si calcolano due cose:
- **EUP attesi per POI** = pallet per fermata × quota di POI attivi al giorno;
- **giri necessari** = EUP totali / capacità del veicolo più grande della flotta hub.

La superficie richiesta è:

```
area = EUP/giorno × 5 m²/EUP + veicoli × 40 m²
```

Con tutti i 7 prodotti il risultato è circa 12'160 m² (stima alta: assume tutta la domanda al picco; il magazzino della demo, dimensionato sull'occupazione reale, è più piccolo).

| Parametro | Valore | Fonte |
|---|---|---|
| m² per EUP al giorno | 5 m² (pallet di 0.96 m² più corsie, buffer e baie) | [ASS] |
| m² per veicolo | 40 m² (parcheggio più ricarica) | [ASS] |

### I tre criteri, in ordine

1. **Equità (1-center).** Per ogni sito si calcola `d_max`, la distanza stradale dal POI più lontano. Restano
   ammessi solo i siti con `d_max` al massimo del 25% sopra il sito più equo. La tolleranza del 25% è [ASS].
2. **Grandezza.** Il lotto OSM deve contenere la superficie richiesta.
3. **Costo minimo.** Fra i siti ammessi vince quello con il costo annuo più basso:
   - **affitto**: affitto di zona × superficie;
   - **tragitti**: costo dei tragitti hub ↔ consegna, con l'approssimazione continua di Daganzo. Ogni EUP paga la
     sua quota di andata e ritorno di un veicolo pieno: `q/cap × 2 × (c_km + c_h/20 km/h) × giorni × km`.
     Il resto del giro non dipende dall'hub.

| Parametro | Valore | Fonte |
|---|---|---|
| Zone d'affitto in base alla distanza da Zurigo HB | centro < 2.5 km, city edge < 10 km, periferia oltre | [ASS] |
| Affitto in CHF/m²/anno | centro 150–260, city edge 110–150, periferia 70–110; il modello usa il punto medio | [CST 3] |
| Cella fredda | almeno 200 CHF/m², pagati sulla quota di merce refrigerata | [CST 3] |
| Costruzione nuova (alternativa) | annualità al 4% su 40 anni, terreno escluso: circa 149 CHF/m² (rurale) e 156 (città) | [CST 3] |
| Distanza stradale | linea d'aria × 1.3 | [EXT] Ballou et al. 2002 |

**Risultato: Schlachthofareal, city edge, lotto di 55'125 m².** Il sito resta lo stesso dopo l'aggiunta di Posta,
edilizia, ricambi e gastronomia.

Da verificare: disponibilità reale del sito, uso attuale, accesso per la funicolare.

---

## 5. Stage 3: i giri (VRPTW, `vrp.py` e `run_chain` in `chain.py`)

Per ogni prodotto si risolvono **due** problemi di routing con finestre temporali e flotta eterogenea
(Google OR-Tools):

| | Catena CST | Camion diretto (riferimento) |
|---|---|---|
| Deposito | hub in città | consolidation hub a 30 o 50 km |
| Accesso | percorso urbano dall'hub | autostrada fino all'uscita A1 Zurigo-Altstetten a 70 km/h, poi città a 20 km/h |
| Flotta | `hub_fleet`: elettrici (e-cargo bike, e-van, e-truck) | `road_fleet`: diesel (furgone 3.5 t, camion 18 t) |

### Come è costruito il problema

- **Fermate.** Le fermate attive di oggi sono un campione fisso dei POI (`active_share`, seed 42), così gli scenari
  restano confrontabili.
- **Domanda.** È in mezzi EUP, cioè in roll container. Una consegna più grande del veicolo viene divisa.
- **Capacità.** È il minimo fra:
  - **superficie**: posti EUP del veicolo;
  - **peso**: portata / (t per EUP × unità), arrotondato all'unità.

  Esempio: un e-van con merce da 0.5 t/EUP porta solo 3 roll container, per peso.
- **Tempi.** Velocità urbana media 20 km/h, traffico incluso [ASS]. I 36 km/h dell'handbook sono la velocità della funicolare. Tempo di servizio = fisso + minuti per EUP, diverso
  per ogni prodotto.
- **Finestre.** Ogni prodotto ha la sua finestra di consegna (tabella prodotti, sezione 8).
- **Turno massimo.** 9 ore di guida [EXT OLR 1].
- **Preparazione.** 0.75 h pagate per ogni veicolo usato (carico, controlli, ricarica) [ASS]. Nel solver è un
  costo fisso, che spinge a usare meno veicoli.
- **Divieto notturno.** I veicoli oltre 3.5 t non partono prima delle 05:00 [CST 1, VRV art. 91]. Sono esenti
  solo gli alimenti freschi (sezione 7).
- **Obiettivo del solver.** `c_km` × km + `c_h` × durata del giro, attese comprese, più il costo fisso per veicolo.
  Strategia iniziale: arco più economico. Poi guided local search per 4 secondi nella demo, 10 in `run.py`.
- **Fermate impossibili.** Non bloccano il modello: hanno una penalità altissima e vengono contate come non servite.
- **Semplificazioni** (shortcut):
  - un solo giro per veicolo al mattino;
  - distanze stradali = linea d'aria × 1.3, non OSRM;
  - domanda uguale per ogni fermata dello stesso prodotto.

### Veicoli [CST 2, salvo dove indicato]

| Veicolo | CHF/km | CHF/h (autista incluso) | Portata | Posti EUP |
|---|---|---|---|---|
| Furgone diesel 3.5 t | 0.49 | 67.51 | 0.85 t | 4 |
| E-van 3.5 t | 0.48 | 69.02 | 0.85 t | 4 |
| Camion diesel 18 t | 1.36 | 90.92 | 8.0 t | 15 |
| E-truck 18 t | 1.23 | 97.68 | 6.8 t | 15 |
| E-cargo bike [ASS] | 0.05 | 40.00 | 0.25 t | 0.5 |

- **Posti EUP ed e-cargo bike** sono [ASS].
- **Tariffa oraria della bici.** Rider a 28 CHF/h × 1.19 di oneri sociali, più bici e rimorchio.
- **Semirimorchi da 40 t.** Esistono nel modello solo come sensitività in `run.py`.

---

## 6. Stage 4: costi per EUP e margine (`compare` in `chain.py`)

Tutte le voci sono in base COSTI e divise per gli EUP consegnati.

### 6.1 Nolo dei veicoli, sia CST sia camion diretto

```
giro = (c_km × km + c_h × (durata + 0.75 h prep) + notte) × refrigerato × (1 + congestione + carburante)
```

| Voce | Valore | Fonte |
|---|---|---|
| Notte | +25% di salario sulle ore prima delle 06:00, applicato solo alla quota autista della tariffa oraria (60%) | [EXT LL art. 17b], quota [ASS] |
| Refrigerato | +20% della tariffa veicolo. Su tutto il veicolo se la merce lo impone (farmaci GDP, alimenti, gastronomia), altrimenti solo sulla quota refrigerata | [CST 1]; nel Data Pack è un *prezzo* Citytrans, qui usato come costo [ASS] |
| Congestione | +7.28% del nolo | [CST 1] |
| Carburante | +8%, solo diesel | [CST 1] |

### 6.2 Handling in hub

Ogni EUP richiede due operazioni:
- scarico del container della funicolare: 2 minuti [ASS], passo separato (regola 5 dell'handbook);
- un movimento in hub: 3 minuti con transpallet elettrico [ASS].

**Costo per operazione:**
- **personale**: salario lohncheck 58'300 CHF/anno × 1.19 / 1'900 h = **36.52 CHF/h** [CST 8], +25% per la quota
  di lavoro notturno;
- **voci non di personale** della forchetta A [CST 4], al punto medio: attrezzature, energia, consumabili, IT,
  amministrazione, sicurezza, riserva.

**Esclusi** il personale A, che è già calcolato a minuti, e l'edificio, che è già nello spazio.

**Merce refrigerata:** ×(1 + 0.20 × quota refrigerata).

### 6.3 Spazio in hub

```
superficie del prodotto = min(EUP del mattino, 1'800) × 5 m² + veicoli × 40 m²
costo per EUP = (superficie × (affitto + extra cella fredda × quota refrigerata) + colonnine) / (EUP × giorni)
```

- **Tetto di 1'800 EUP.** È la capacità oraria della funicolare per direzione [CST 5]: l'hub non deve contenere
  più di un'ora di arrivi.
- **Colonnine di ricarica:** 2'500 CHF/anno per veicolo elettrico (25'000 CHF su 10 anni) [ASS].
- **Spazio libero.** Non viene valorizzato, per decisione del team.

### 6.4 Box isotermici in funicolare

Il container della funicolare non è refrigerato, quindi la merce fredda viaggia in box con piastre eutettiche.
Il costo vale solo per la catena CST.

| Merce | Costo per EUP refrigerato |
|---|---|
| Farmaci | 8 CHF |
| Alimenti freschi | 3 CHF |
| Gastronomia e ospedali (c'è anche il surgelato a −18 °C) | 5 CHF |

Tutti [ASS].

### 6.5 Personale minimo in hub

- **Mattino.** In hub c'è sempre almeno 1 persona quando è aperto, dalle 03 alle 08 [ASS]. Le ore fino alle 06
  pagano il supplemento notturno. Il modello aggiunge solo la differenza fra queste ore e il lavoro già pagato a
  minuti nell'handling.
- **Restock.** L'hub resta aperto dall'inizio delle richieste fino alla fine + 2 h [ASS].

### 6.6 Restock extra (farmacie e officine)

Sono consegne in giornata che **oggi non si fanno**: le rende possibili la funicolare, che porta merce in città in
meno di 1.5 ore. Non hanno un equivalente su strada, quindi il guadagno è un ricavo netto, non un risparmio.

**Come si generano le onde di richieste:**
1. La fascia delle richieste si divide in *n* parti uguali, con *n* = restock al giorno, da 0 a 8 (slider).
   Da 4 restock in su le finestre di 3 ore si sovrappongono. Il nolo è pagato a ore di giro, quindi resta corretto;
   la flotta e i parcheggi, contati come massimo per onda, possono essere sottostimati (shortcut).
2. In ogni parte la richiesta arriva a un'ora casuale, con seed fisso.
3. Ogni POI chiede 1 roll container con probabilità del 30%.

**Come si consegnano:**
- **Partenza.** La merce parte alla richiesta, fa la funicolare (distanza / 10 m/s: 50 min a 30 km, 83 min a 50 km)
  e sosta 30 minuti in hub. Poi parte un VRP con i veicoli dell'hub.
- **Scadenza.** Consegna entro 3 ore dalla richiesta.
- **Flotta.** I veicoli del mattino si riusano: la flotta è il massimo per tipo fra mattino e onde.

**Guadagno:**

```
guadagno = consegne × ricavo − (nolo + handling diurno + box isotermici + personale non coperto)
```

| | Farmacie | Officine |
|---|---|---|
| Fascia delle richieste | 9:00–18:00 | **7:30–17:00**: l'officina apre presto e chiede i pezzi dopo aver smontato l'auto |
| Probabilità per POI | 30% | 30% |
| Consegna entro | 3 h | 3 h. Con 2 h, come promettono i grossisti, a 50 km la catena CST non ci sta |
| Ricavo per consegna | 50 CHF (proxy: tariffa Post "finestra di 2 ore" [CST 1]) | **60 CHF**: un'auto ferma in officina vale di più |

Tutti i valori sono [ASS], salvo dove indicato.

**Personale condiviso.** Se sono attivi entrambi, una sola persona in hub copre l'unione delle due fasce
(7:30–20:00). Il lavoro di farmacie e officine la occupa; si paga solo il tempo vuoto che resta.

### 6.7 Alimenti sulla flotta delle farmacie (`food_on_shared_fleet`)

Gli alimenti freschi riempiono la funicolare e riusano i veicoli delle farmacie, che hanno già un vano
multi-temperatura. Il modello risolve **un unico VRPTW del mattino**:
- **le farmacie** le serve solo la flotta A, cioè i veicoli del giro farmacie, già pagati;
- **gli alimenti** salgono sulla flotta A se c'è posto, altrimenti sulla flotta B: e-truck refrigerati dedicati.

**Costo degli alimenti:** costo del giro congiunto − costo del giro delle sole farmacie. Si aggiungono:
- handling con supplemento freddo;
- tutto lo spazio a tariffa di cella fredda, almeno 200 CHF/m²;
- coperture isotermiche.

**Carico misto.** Sui veicoli della flotta A vale il divieto notturno, perché il farmaco non è esente. È la scelta
prudente.

### 6.8 Emissioni (calcolate, non ottimizzate)

Le emissioni **non entrano nell'obiettivo del solver**: i giri si ottimizzano solo sul costo. Per ogni giro il
modello calcola:

```
CO₂ = km del giro × fattore del veicolo
```

Il fattore è in kg CO₂-eq per km, sull'intero ciclo di vita: diretto, catena energetica, manutenzione, costruzione
del veicolo, fine vita, strada.

| Veicolo | kg CO₂-eq/km | Fonte |
|---|---|---|
| Furgone diesel 3.5 t | 0.380 | [CST 8] (mobitool v3.0) |
| Camion diesel 18 t | 0.990 | mobitool v3.1: 324.4 g/tkm × 3.05 t |
| Semirimorchio diesel 40 t | 1.685 | mobitool v3.1: 190.8 g/tkm × 8.83 t |
| E-van 3.5 t | 0.142 | mobitool v3.1, BEV 3.5 t, con elettricità ewz |
| E-truck 18 t | 0.218 | mobitool v3.1, BEV 18 t, con elettricità ewz |
| E-semi 40 t | 0.568 | mobitool v3.1, BEV 40 t, con elettricità ewz |
| E-cargo bike | 0.012 | mobitool v3.1, cargo bike, con elettricità ewz |

**Come sono ricavati i fattori:**
- **Da dove vengono.** Il Data Pack [CST 8] dà solo furgone diesel, camion 3.5–7.5 t ed elettricità ewz. Per tutti
  gli altri veicoli rimanda a mobitool v3.1 [EXT], file `mobitool-Faktoren-v3.1-20250408.xlsx`.
- **Categoria usata:** trasporto merci su strada sotto i 150 km, EURO-6 o elettrico, anno 2020.
- **Conversione a km.** I valori sono in g/tkm. Il modello li porta a kg per km moltiplicando per il carico di
  riferimento di mobitool.
- **Elettrici.** La catena energetica del mix svizzero di consumo è sostituita dal mix ewz di Zurigo,
  0.017 kg/kWh [CST 8], moltiplicato per il consumo mobitool in kWh/km.

**Cosa conta:**
- **Strada:** il giro diretto completo, autostrada più città.
- **CST:** i giri dall'hub, cioè giro del mattino e restock.
- **Restock.** Contano solo lato CST, perché oggi non esistono: aggiungono emissioni senza sostituirne.

**Cosa è escluso:**
- la funicolare: il Data Pack non dà il consumo di energia;
- l'energia dell'edificio dell'hub.

Il confronto è quindi favorevole a CST per quanto vale l'energia della funicolare, che con il mix ewz è piccola.

**Nella demo:** CO₂ al giorno strada → CST, riduzione percentuale e tonnellate risparmiate all'anno.

---

## 7. Norme applicate

| Regola | Come entra nel modello | Fonte |
|---|---|---|
| Divieto di circolazione notturna 22–05 per i veicoli oltre 3.5 t | I camion e gli e-truck partono dalle 05:00; furgoni e bici possono partire prima | [CST 1], VRV art. 91 |
| Esenzione per gli alimenti con data di consumo entro 30 giorni (VRV 91a cpv. 1 lett. g), e per i beni deperibili entro 24 h (lett. i, dal 1.7.2026) | Esenti solo gli **alimenti freschi**. Non esenti: farmaci, Posta, edilizia, ricambi, gastronomia e ospedali (carico misto con surgelato e secco), carichi misti con farmaci | [EXT] ASTRA |
| Supplemento notturno 25% (LL art. 17b) | Sulle ore prima delle 06:00 di autista e personale hub | [EXT] |
| Guida massima 9 h (OLR 1) | Durata massima del giro | [EXT] |
| GDP farmaci (2013/C 343/01) | Veicolo a temperatura controllata su tutto il carico; 10% a 2–8 °C in box isotermici | [EXT] |

---

## 8. I prodotti: tutte le assunzioni

| | Farmacie | Alimenti freschi | Posta | Edilizia | Ricambi auto | Gastronomia | Ospedali e mense |
|---|---|---|---|---|---|---|---|
| POI | 101 farmacie | 174 supermercati e mercati | 36 uffici postali | 337 cantieri | 117 officine | 2'580 locali | 82 strutture |
| Attivi al giorno | 100% | 100% | 100% | 50% | 80% | 15% | 100% |
| EUP per fermata | 0.5 | 2.0 | 20.5 | 1.0 | 0.5 | 0.5 | 1.0 |
| t per EUP | 0.30 | 0.40 | 0.40 | 0.50 | 0.50 | 0.40 | 0.40 |
| Finestra | 06:00–08:00 | 05:00–07:30 | 05:00–07:00 | 06:30–10:00 | 06:00–07:30 | 06:00–10:00 | 05:30–08:00 |
| Servizio (fisso + per EUP) | 5 + 4 min | 10 + 4 | 5 + 2 | 10 + 4 | 5 + 4 | 8 + 4 | 10 + 4 |
| Giorni all'anno | 300 | 300 | 300 | 250 | 250 | 300 | 300 |
| Refrigerato | 10% a 2–8 °C, veicolo GDP | 100% | 0 | 0 | 0 | 60% fresco e surgelato | 60% |
| Merce pericolosa | 2% | 0 | 0 | 10% | 15% | 0 | 0 |
| Flotta hub | bici, e-van, e-truck | e-truck (flotta B) o flotta farmacie | e-van, e-truck | e-van, e-truck | e-van, e-truck | e-van, e-truck | e-van, e-truck |
| Flotta su strada | furgone, camion 18 t | camion 18 t | camion 18 t | furgone, camion 18 t | furgone, camion 18 t | furgone, camion 18 t | furgone, camion 18 t |
| Esente dal divieto notturno | no | **sì** | no | no | no | no | no |
| Restock extra | sì | – | – | – | sì | – | – |

Tutti i valori sono [ASS], salvo i conteggi OSM [EXT].

### Da dove vengono i volumi

- **Farmacie.** Un roll container (12–15 vaschette) per farmacia al mattino. Oggi le servono i grossisti
  (Galexis, Amedis, Voigt) lungo l'A1. Il secondo giro della giornata è fuori dal modello.
- **Alimenti.** La quota di freschi regionali (latticini, carne, verdura) che passa da CST: 4 roll container per
  punto vendita.
- **Posta** (circa 739 EUP al giorno), calcolata in quattro passi:
  1. mercato svizzero 2024: 2.6 miliardi di invii, di cui 1.6 miliardi di lettere [EXT PostCom];
  2. quota di Zurigo 5% (popolazione), su 300 giorni;
  3. il miliardo che non sono lettere va diviso in 300 milioni di pacchi e 700 milioni di giornali e riviste [ASS];
  4. per roll container: 40 pacchi, 8'000 lettere, 600 giornali [ASS].
- **Edilizia: solo componenti minori.** Niente cemento, inerti, laterizi o acciaio, che sono sfusi o troppo pesanti
  per i container. Entrano ferramenta, materiale elettrico, idraulica, isolanti in rotoli, vernici, attrezzi e DPI,
  oggi consegnati da Würth, Debrunner, Sanitas Troesch con furgoni e camion leggeri. Il 50% dei 337 cantieri
  riceve merce in un dato giorno: circa 169 EUP al giorno.
- **Ricambi auto.** Filtri, freni, batterie e olio; pneumatici esclusi. Oggi i grossisti ESA, Technomag e
  Derendinger consegnano più volte al giorno: il mattino lo modella il giro base, il resto i restock. Circa 47 EUP
  al giorno al mattino.
- **Gastronomia.** Fresco, surgelato e secco dai grossisti food-service (Transgourmet/Prodega, Saviva, Pistor).
  **Bevande escluse**: hanno distributori propri e casse pesanti.
  - Il 15% dei locali al giorno = il 40% riceve un grossista in un dato giorno (2–3 volte a settimana) × il 40% dei
    volumi dei grossisti che aderisce a CST.
  - Circa 194 EUP al giorno.
- **Ospedali, case di cura e mense.** Consegna quotidiana, prima della colazione.
  - Media 1 EUP per struttura: un ospedale circa 4, una casa di cura circa 0.5.
  - Circa 82 EUP al giorno, sottostimati perché in OSM mancano le mense.

---

## 9. Stage 5: scenari e demo (`demo_data.py`, `out/demo.html`)

### La griglia

288 scenari (1 distanza × 9 livelli di restock × 32 combinazioni di prodotti), calcolati in Python e incorporati nell'HTML: la demo funziona offline e non ricalcola nulla.

**Dimensioni:**
- **distanza** fra consolidation hub e città: solo 50 km. Il caso a 30 km è tolto dalla demo, ma resta nel modello
  (`KMS` in `demo_data.py`) e nella sezione 10;
- **restock extra** al giorno: 0–8;
- **prodotti opzionali**, ognuno acceso o spento (2⁵ = 32 combinazioni): alimenti, Posta, edilizia, ricambi e
  gastronomia.

Le **farmacie** sono sempre attive. La **gastronomia** nella demo è una voce unica: la somma di locali e strutture,
con i costi per pallet pesati sugli EUP.

**Per ogni distanza il modello calcola:**
- farmacie, con *n* restock;
- alimenti sulla flotta condivisa;
- ricambi, con *n* restock;
- Posta, edilizia, gastronomia e ospedali, con la loro flotta.

Ogni combinazione di prodotti somma i risultati.

### I KPI della demo

| KPI | Come si calcola |
|---|---|
| Margine massimo al giorno e all'anno | Somma dei margini per prodotto. All'anno: ogni prodotto × i suoi giorni; i restock seguono i 300 giorni delle farmacie |
| Grafico margine per restock | Una linea per prodotto e il totale in grigio scuro, da 0 a 8 restock al giorno |
| Costo per pallet: strada contro CST | Per ogni prodotto: costo del camion diretto contro costo della catena CST senza funicolare. La differenza è il max main haul |
| Pallet al giorno in funicolare | EUP del mattino più quelli dei restock |
| Arrivi in hub ora per ora | Il carico di ogni giro arriva distribuito fra l'apertura dell'hub (03:00) e la partenza del giro. I restock arrivano all'ora di richiesta + funicolare |
| Magazzino usato o libero | Occupazione per quarto d'ora = arrivi − partenze. Magazzino = picco (al massimo 1'800 EUP) × 5 m², più i parcheggi |
| Camion evitati | Veicoli del giro diretto su strada che la catena CST sostituisce |

**Colori:** una tinta fissa per prodotto, palette validata per il daltonismo in modalità chiara e scura. Il totale
usa l'inchiostro neutro.

---

## 10. Risultati (demo attuale: 50 km, 20 km/h, cantieri 50%, restock 0–8)

Tutti i prodotti attivi, base COSTI, CHF al giorno. Hub Schlachthofareal. Dati completi in `out/demo_data.json` e
`out/demo_scenarios.csv`.

| Voce | 0 restock | 3 restock | 5 restock | 8 restock |
|---|---|---|---|---|
| Farmacie | +2'341 | +2'341 | +2'341 | +2'341 |
| Restock (farmacie + officine) | 0 | +1'226 | +2'883 | +4'161 |
| Alimenti freschi | +3'156 | +3'156 | +3'156 | +3'156 |
| Posta | +7'023 | +7'023 | +7'023 | +7'023 |
| Edilizia (componenti) | +1'818 | +1'818 | +1'818 | +1'818 |
| Ricambi auto | +2'741 | +2'741 | +2'741 | +2'741 |
| Gastronomia (locali + ospedali e mense) | +7'093 | +7'093 | +7'093 | +7'093 |
| **Totale al giorno** | **24'172** | **25'398** | **27'055** | **28'333** |
| Totale all'anno | 7.02 M | 7.39 M | 7.89 M | 8.27 M |
| Pallet al giorno in funicolare | 1'627 | 1'728 | 1'797 | 1'898 |
| Consegne di restock al giorno | 0 | 203 | 340 | 541 |
| Magazzino + parcheggi | 11'167 m² | 11'647 m² | 11'607 m² | 11'607 m² |
| Veicoli diesel evitati | 142 | 142 | 142 | 142 |
| CO₂ al giorno, strada → CST | 16.1 → 0.38 t | 16.1 → 0.50 t | 16.1 → 0.56 t | 16.1 → 0.67 t |
| CO₂ risparmiata all'anno | 4'578 t | 4'545 t | 4'527 t | 4'493 t |

**Guadagno netto dei restock** in CHF al giorno, da 0 a 8 restock:

| | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|---|
| Solo farmacie | 0 | −182 | +53 | +329 | +826 | +1'037 | +1'035 | +1'391 | +1'618 |
| Farmacie + officine | 0 | +84 | +835 | +1'226 | +2'243 | +2'883 | +3'179 | +3'565 | +4'161 |

**Costo per pallet e CO₂ per prodotto**, camion diretto contro catena CST senza funicolare:

| Prodotto | Strada CHF/pallet | CST CHF/pallet | Max main haul CHF/pallet | CO₂ kg/giorno, strada → CST |
|---|---|---|---|---|
| Farmacie | 130.4 | 84.1 | 46.3 | 932 → 27 |
| Alimenti | 63.4 | 54.3 | 9.1 | 2'797 → 56 |
| Posta | 40.0 | 30.5 | 9.5 | 5'931 → 100 |
| Edilizia | 64.0 | 53.2 | 10.8 | 1'493 → 40 |
| Ricambi | 154.6 | 96.2 | 58.4 | 1'320 → 45 |
| Gastronomia | 111.5 | 85.8 | 25.7 | 3'623 → 114 |

**Lettura:**
- **Tutti i prodotti sono positivi a 50 km.** Gastronomia e Posta portano il margine più alto in totale. Ricambi e
  farmacie hanno il margine per pallet più alto.
- **I restock crescono quasi linearmente fino a 8 al giorno**, ma ogni restock in più rende un po' meno: le
  finestre si sovrappongono e ogni giro trova meno richieste vicine.
- **Rumore del solver.** Il VRP ha un limite di tempo di 4 secondi, quindi run diverse danno numeri leggermente
  diversi: per esempio il restock delle sole farmacie è +1'037 con 5 restock e +1'035 con 6.
- **Il caso a 30 km** non è più nella demo: l'ultima run a 30 km usava 36 km/h ed è superata.

## 10b. Sensitività, una assunzione alla volta (`model/sensitivity.py`, `out/sensitivity.csv`)

**Base:** 50 km, 20 km/h, tutti i prodotti attivi, 3 restock al giorno, hub fisso.
- **Margine base:** 25'070 CHF al giorno, in media 14.5 CHF a pallet.
- **Rumore del solver:** la demo dà 25'398 con le stesse assunzioni. La differenza dell'1% è il rumore del limite di 4
  secondi.

### Impatto sul margine al giorno

Prove ordinate per ampiezza, cioè la distanza fra il valore basso e quello alto:

| # | Assunzione | Basso | Alto | Margine con valore basso | Margine con valore alto |
|---|---|---|---|---|---|
| 4 | Costo reale del camion diretto | −20% | +20% | 3'823 (−85%) | 46'616 (+86%) |
| 5 | Distanza dalla stazione di partenza | 30 km | 70 km | 5'411 (−78%) | 43'721 (+74%) |
| 10 | Mittenti negli stessi giri | – | 2 / 3 | – | 37'492 (+50%) / 46'579 (+86%) |
| 2 | Volume giornaliero | ×0.5 | ×1.5 | 14'011 (−44%) | 30'379 (+21%) |
| 11 | Restock: probabilità e ricavo | 15%, 30/40 CHF | 45%, 70/80 CHF | 22'117 (−12%) | 32'814 (+31%) |
| 7 | Manipolazione alla partenza | – | +1 movimento | – | 15'122 (**−40%**) |
| 8 | Minuti per movimento | 2 | 6 | 26'454 (+6%) | 21'318 (−15%) |
| 9 | Affitto e spazio dell'hub | 110 CHF/m², 4 m² | 150 CHF/m², 8 m² | 26'642 (+6%) | 21'647 (−14%) |
| 3 | Salario orario dell'hub | 25.56 CHF/h | 47.48 CHF/h | 27'175 (+8%) | 23'115 (−8%) |
| 6 | Velocità in città | 15 km/h | 25 km/h | 26'152 (+4%) | 23'847 (−5%) |
| 1 | Pallet per fermata | ×0.5 | ×1.5 | 25'391 (+1%) | 27'466 (+10%) |

Margini in CHF al giorno, scostamento dalla base fra parentesi.

### Margine massimo per pallet

| Caso | Farmacie | Alimenti | Posta | Edilizia | Ricambi | Gastronomia |
|---|---|---|---|---|---|---|
| Base | 45.2 | 8.6 | 9.5 | 10.8 | 56.0 | 25.7 |
| Camion diretto −20% | 19.1 | **−3.6** | 1.5 | **−2.1** | 25.3 | 3.4 |
| 30 km | 21.5 | **−2.3** | 0.5 | 0.9 | 26.9 | 5.7 |
| 70 km | 74.4 | 19.6 | 18.5 | 20.6 | 96.5 | 49.2 |
| +1 manipolazione alla partenza | 39.5 | 2.4 | 4.0 | 5.5 | 50.4 | 19.5 |
| Pallet per fermata ×0.5 | 45.2 | 20.4 | 17.8 | 27.5 | 56.0 | 29.9 |
| Pallet per fermata ×1.5 | 24.4 | 6.3 | 8.9 | 6.4 | 27.9 | 12.4 |
| 3 mittenti | 14.1 | 11.9 | 8.6 | 4.9 | 19.9 | 7.7 |

Valori in CHF a pallet. Farmacie, ricambi e locali hanno già 1 roll container per fermata: con ×0.5 restano a 0.5
pallet.

### Lettura

- **Le due assunzioni che decidono tutto** sono il costo reale del camion diretto e la distanza.
  - **Camion.** Se i trasportatori costano il 20% meno delle tariffe ASTAG, perché caricano merce al ritorno e
    riempiono meglio i camion, il margine crolla dell'85%. Alimenti ed edilizia vanno in perdita.
  - **Distanza.** Il margine è quasi tutto l'autostrada risparmiata: a 30 km resta un quinto.
- **La manipolazione alla stazione di partenza** che il modello base non conta toglie il 40% del margine. È una
  correzione dovuta per la regola 5, non una sensitività.
- **CST vince con consegne piccole, non grandi.**
  - Pallet per fermata ×1.5: il totale sale, perché c'è più volume, ma il margine per pallet scende per quasi
    tutti i prodotti; la Posta resta stabile.
  - Con consegne grandi il camion diretto diventa efficiente e il vantaggio della catena CST si riduce.
  - **Risposta alla domanda sul pareggio:** il trasbordo si ripaga con molte fermate piccole e una stazione di
    partenza lontana.
- **Mittenti negli stessi giri.** Il totale sale con il volume, ma il margine per pallet scende.
  - Il motivo è un limite del modello: nel modello raggruppa anche il camion diretto. Nella realtà ogni mittente ha
    il suo camion, e il raggruppamento lo fa solo l'hub.
  - L'effetto per CST è quindi **sottostimato**. Per misurarlo bene serve un caso in cui la strada resta divisa per
    mittente.
- **I restock sono fragili.**
  - Con 15% di domanda e 30/40 CHF di ricavo perdono −1'799 CHF al giorno.
  - A 70 km perdono −2'045, perché la funicolare (117 minuti) più la sosta in hub lasciano poco tempo nella finestra
    di 3 ore.
  - A 15 km/h perdono −290.
  - Con 45% di domanda e 70/80 CHF di ricavo arrivano a +8'829.
- **Peso medio-basso:** salario, minuti di manipolazione, affitto e velocità spostano il margine del 5–15%.

### Sensitività aggiunte (seconda run, 47 casi in parallelo, con CO₂)

**Base:** 24'969 CHF al giorno, CO₂ 16.1 → 0.50 t al giorno. I valori delle prove 1–11 nel CSV sono rifatti in
questa run e differiscono dalla tabella sopra di circa l'1%, per il rumore del solver.

| # | Assunzione | Basso → margine | Alto → margine |
|---|---|---|---|
| 17 | Costo della flotta elettrica dell'hub ±20% | 37'709 (+51%) | 12'235 (**−51%**) |
| 16 | Costi di manipolazione non di personale (forchetta CST, min / max) | 30'541 (+22%) | 19'357 (−22%) |
| 13 | Velocità del camion in autostrada, 60 / 80 km/h | 29'331 (+17%) | 21'289 (−15%) |
| 15 | Minuti per scaricare un container, 1 / 4 | 26'177 (+5%) | 22'371 (−10%) |
| 23 | Tempo massimo di consegna dei restock, 2 / 4 h | 22'699 (−9%) | 26'209 (+5%) |
| 22 | Sosta in hub prima del giro, 15 / 60 min | 25'257 (+1%) | 22'327 (−11%) |
| 20 | Parcheggi e ricarica, 30 m² e 1'500 CHF / 60 m² e 5'000 CHF | 26'175 (+5%) | 22'180 (−11%) |
| 18 | Supplemento per il veicolo refrigerato, 10% / 30% | 23'614 (−5%) | 26'289 (+5%) |
| 19 | Costo dei box isotermici ×0.5 / ×2 | 25'931 (+4%) | 23'003 (−8%) |
| 14 | Preparazione del veicolo, 0.5 / 1 h | 25'893 (+4%) | 24'038 (−4%) |
| 21 | Personale minimo in hub, 2 persone | – | 23'970 (−4%) |
| 12 | Tortuosità delle strade, 1.2 / 1.4 | 24'556 | 25'020 (nel rumore) |
| 24 | Apertura dell'hub dopo l'ultima richiesta, 1 / 3 h | 24'959 | 24'879 (nel rumore) |

Margini in CHF al giorno.

**Lettura:**
- **Costo della flotta elettrica dell'hub.** Pesa quanto il costo del camion diretto, ma in senso opposto. Le tariffe
  degli e-van e degli e-truck sono stime CST e vanno verificate.
- **Supplemento refrigerato.** Più è alto, più il margine sale, perché pesa di più sul camion diretto.

### Demo what-if (`out/whatif.html`)

Ha uno slider per ognuna delle 24 assunzioni, più i restock al giorno e i prodotti da accendere e spegnere. Gli
slider sono divisi in 5 gruppi. Le caselle in alto mostrano il margine al giorno e all'anno, la CO₂ al giorno e la
CO₂ evitata all'anno, poi le barre di margine, pallet e CO₂ per prodotto.

**Sito dell'hub.** Tre pulsanti confrontano il caso base (50 km, 3 restock, tutti i prodotti) su tre siti, calcolati
da `model/hubs.py` (`out/hubs.json`): Schlachthofareal (city edge, scelto) 24'968, Swissmill (centro) 23'982,
periferia ovest a Dietikon 4'146 CHF al giorno. Per Swissmill e Dietikon gli slider applicano le variazioni
calcolate sullo Schlachthofareal (approssimazione).

**Come stima il margine:**
- **Un'assunzione alla volta.** Margine, pallet e CO₂ di ogni prodotto si interpolano in linea retta fra i 2–3 punti
  calcolati nelle sensitività.
- **Più assunzioni insieme.** Gli effetti si sommano.
- **Restock al giorno.** Vengono dalla griglia esatta della demo. Gli effetti delle altre assunzioni sui restock
  sono riscalati sul numero di restock.

È una **stima al primo ordine, senza interazioni.** Mostra bene la direzione e l'ordine di grandezza. Spostando
insieme due assunzioni forti la somma esagera: per esempio camion −20% e 30 km insieme danno −15'836 CHF al giorno,
mentre il modello completo non scenderebbe così. La pagina lo dichiara con un'etichetta "STIMA".

### Pagina-racconto (`out/story.html`)

Spiega il modello in 7 sezioni: mappa (segnaposto), margine (la pagina what-if incorporata), costi di handling,
tempi di trasporto, norme ed emissioni, veicoli e turni, partner e tecnologie. I dati vengono da
`model/story_data.py`: caso base a 50 km con i giri, gli orari e i restock, più le distanze 20–70 km per i tempi.
Il calcolatore dell'handling usa la stessa formula di `chain.compare`, verificata con un assert.

### Digital twin (`out/twin.html`)

Anima i giri CST del mattino dall'hub del caso base: un orologio (03:00 → rientro dell'ultimo mezzo) muove i mezzi
sulle strade (geometria OSRM) e colora le fermate consegnate, in ritardo (arrivo oltre la finestra del prodotto).
Quattro scenari:
- **Normale**: i giri del caso base.
- **Picco di domanda +50%**: volume × 1.5 (`sensitivity.scale_volume`, il massimo della sensitività), giri risolti
  di nuovo dal VRP con gli stessi vincoli (`story_data.run_twin`).
- **Guasto di un mezzo**: stima, non un nuovo VRP. Il giro con più fermate si ferma a metà; un mezzo di riserva parte
  dall'hub dopo la preparazione (45 min), raggiunge il guasto (linea d'aria × 1.3 a 20 km/h), trasborda in 15 min
  [ASS] e finisce il giro in ritardo.
- **Blocco CST**: la funicolare è ferma, la merce arriva sui camion diesel del giro diretto (dall'ingresso A1).
Il mezzo viaggia a 20 km/h sulla geometria della strada e arriva in orario alla fermata; il modello dà arrivi e
ripartenze (arrivo + tempo di servizio). `?s=peak&t=6.5` apre uno scenario a un'ora precisa.

---

## 11. Limiti noti e cosa validare con i mentor

1. **Volumi per fermata e quote attive** di tutti i prodotti, in particolare Posta (ripartizione e pezzi per roll
   container) e gastronomia (15%).
2. **Velocità urbana di 20 km/h** uguale per tutti i veicoli. Le e-cargo bike in centro andrebbero più veloci.
3. **Restock:** ricavi (50 e 60 CHF), probabilità del 30%, fasce orarie.
4. **Supplemento refrigerato del 20%:** nel Data Pack è un prezzo, qui è usato come costo.
5. **CO₂:** la funicolare e l'edificio dell'hub sono esclusi, perché manca il consumo di energia. I fattori mobitool
   valgono al carico di riferimento, non al carico reale dei giri.
6. **Distanze:** linea d'aria × 1.3, non la rete stradale reale.
7. **Un solo giro per veicolo** al mattino; la domanda è uguale per ogni fermata dello stesso prodotto.
8. **Posta** consegnata agli uffici postali invece che ai centri di distribuzione.
9. **Il costo della funicolare non è nel modello:** è l'output, il margine massimo che CST può chiedere.
10. **Hub:** verificare che lo Schlachthofareal sia disponibile e raggiungibile dalla funicolare.
11. **Spazio libero** in hub non valorizzato. Potrebbe essere affittato.
