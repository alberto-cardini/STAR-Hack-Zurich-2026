# Dati e assunzioni dei modelli CST Zurigo

**Riservato:** contiene valori del Data Pack CST. Non pubblicare.
Stato: branch `merge-modelli`, 5 dicembre 2026.

## 0. Come leggere

Ogni valore ha un'etichetta che dice da dove viene:

| Etichetta | Significato |
|---|---|
| **[CST n]** | Data Pack del caso, foglio n (1 strada, 2 veicoli, 3 spazio, 4 handling, 5 sistema, 8 personale ed emissioni) |
| **[EXT]** | Fonte pubblica (legge, PostCom, letteratura) |
| **[ASS]** | Assunzione di modello1 (Gabriele), da validare |
| **[OURS]** | Assunzione della rete città (nostra), da validare |
| **[CALC]** | Valore calcolato da altri valori |

Le regole di calcolo sono le stesse nei tre modelli.

- **Base COSTI**: tariffe con autista, salari, affitti. I PREZZI di mercato (Citytrans, Swiss Post Cargo, 94 CHF/h) non si sommano mai ai costi (regola 6 dell'handbook).
- **Unità**: CHF per EUP (pallet europeo), IVA esclusa. Un roll container (RC) vale 0,5 EUP.
- **Risultato**: è il tetto di prezzo della funicolare, non un ricavo:
  `margine = costo strada − costo catena CST senza la funicolare = main haul massimo`.

---

## 1. Dati comuni: il Data Pack CST, usato da entrambi i modelli

Tutti i valori sono in `model/params.py`. Nessuno è scritto a mano altrove.

### 1.1 Veicoli [CST 2], tariffa oraria con autista incluso

| Veicolo | CHF/km | CHF/h | Portata | Posti EUP | Note |
|---|---|---|---|---|---|
| Furgone diesel 3,5 t | 0,49 | 67,51 | 0,85 t | 4 [ASS] | strada |
| E-van 3,5 t | 0,48 | 69,02 | 0,85 t | 4 [ASS] | hub |
| Camion diesel 18 t | 1,36 | 90,92 | 8,0 t | 15 [ASS] | strada; soggetto al divieto notturno |
| E-truck 18 t | 1,23 | 97,68 | 6,8 t | 15 [ASS] | hub; soggetto al divieto notturno |
| Semirimorchio diesel 40 t | 1,80 | 93,01 | 26 t | 33 [ASS] | solo in sensibilità (modello1) o per la tratta fino alla piattaforma (rete città) |
| E-cargo bike | 0,05 | 40,00 | 0,25 t | 0,5 | tutto [ASS]: rider 28 CHF/h × 1,19 + bici + rimorchio |

- **Capacità di un veicolo**: il minimo tra i posti a pavimento e il peso, arrotondato all'unità di carico.
- **CO₂ dei camion 18 e 40 t**: preso dal proxy 3,5–7,5 t [CST 8]. È sottostimato, quindi prudente per CST.

### 1.2 Supplementi sulla strada [CST 1]

| Voce | Valore |
|---|---|
| Congestione | +7,28% del nolo |
| Carburante | +8%, solo diesel |
| Veicolo a temperatura controllata | +20% della tariffa (nel Data Pack è un prezzo, qui usato come costo [ASS]) |
| Fuori orario | +50%: è un **prezzo**, quindi non entra nella base COSTI |
| Altri prezzi Post Cargo (finestra 2 h 50 CHF, entro le 08:00 80 CHF, …) | solo nella base PREZZI e come proxy del ricavo dei restock (modello1) |

### 1.3 Spazio [CST 3]

- **Affitto in CHF/m²/anno**: centro 150–260, bordo città 110–150, periferia 70–110. Il livello usato è 0,5, cioè il punto medio: per il bordo città fa 130.
- **Cella fredda**: almeno 200 CHF/m².
- **Costruzione nuova**: annualità al 4% su 40 anni, terreno escluso. Fa circa 149 CHF/m² in zona rurale e 156 in città.
- **Zone** [ASS], secondo la distanza da Zurigo HB: centro sotto 2,5 km, bordo città sotto 10 km, periferia oltre.
- **Superficie** [ASS]: 5 m² per EUP al giorno, più 40 m² per veicolo (parcheggio e ricarica).

### 1.4 Handling [CST 4] e personale [CST 8]

- **Forchetta A**, in CHF/EUP:
  - personale 1,5–2,5;
  - attrezzature 0,3–0,8;
  - energia 0,1–0,3;
  - consumabili 0,05–0,2;
  - edificio 0,8–2,0;
  - IT 0,5–1,5;
  - amministrazione 0,4–1,0;
  - sicurezza 0,2–0,5;
  - riserva 0,2–0,5.
  
  Entrambi i modelli usano il punto medio e **tolgono** due voci: il personale, perché è calcolato a minuti o a ore, e l'edificio, perché è già nell'affitto.
- **Forchetta B**, che sono prezzi: movimento 7, cross-dock 14 CHF. Solo nella base PREZZI.
- **Personale**: 58.300 CHF/anno × 1,19 di oneri / 1.900 h = **36,52 CHF/h**. Il prezzo di mercato, 94 CHF/h, vale solo per i PREZZI.

### 1.5 Sistema CST [CST 5]

- 1 container = 1 EUP = 2 roll container.
- 1.800 container l'ora per direzione, 60.000 al giorno.
- Velocità 10 m/s: a 50 km sono **83 minuti** di funicolare.
- Due passi di handling separati: scarico del container e movimento in hub (regola 5).

### 1.6 Norme

- **Divieto di circolazione 22–05** per i veicoli sopra 3,5 t [CST 1]. Ne sono **esenti gli alimenti freschi**: data di consumo entro 30 giorni, con al massimo il 25% di altra merce [EXT VRV art. 91a lett. g].
- **Lavoro notturno**: +25% di salario per il lavoro notturno temporaneo [EXT LL art. 17b]. In modello1 si applica al 60% della tariffa oraria (la quota dell'autista) [ASS], sulle ore prima delle 06:00.
- **Guida**: massimo 9 h al giorno [ASS, OLR 1].

### 1.7 Rete e tempi [ASS], uguali nei due modelli

- **Distanze**: linea d'aria × 1,3 [EXT Ballou 2002: 1,2–1,4]. Nessuna rete stradale reale.
- **Velocità**: 20 km/h in città per tutti i veicoli; 70 km/h in autostrada. Nella rete città la bici va a 15 km/h [OURS].
- **Preparazione**: 0,75 h pagate per veicolo, per carico, controlli e ricarica.
- **Consolidation hub a 50 km** [CST handbook]. Ingresso in città: uscita A1 Zurigo-Altstetten.
- **Sosta in hub**: 30 minuti dopo la funicolare.

---

## 2. modello1 (Gabriele): `model/`

**Domanda a cui risponde:** quanto vale CST per **un prodotto alla volta**, servito da **un hub**, con giri ottimizzati.

### 2.1 Punti di consegna [OSM]

Le cache sono su un riquadro più largo della città, che include Zumikon, Dübendorf e Küsnacht:

| Categoria | Punti |
|---|---|
| Farmacie | 101 |
| Supermercati e mercati | 174 |
| Uffici postali | 36 |
| Cantieri | 337 |
| Officine | 117 |
| Locali gastro | 2.580 |
| Istituzioni | 82 |
| Aree industriali candidate per l'hub | 100 |

### 2.2 Hub (`hub.py`)

- **Superficie richiesta** = EUP al giorno × 5 m² + veicoli × 40 m².
- **Tre criteri, in ordine:**
  1. equità: la distanza dal punto più lontano non supera di oltre il 25% quella del sito più equo [ASS];
  2. il lotto OSM deve contenere la superficie richiesta;
  3. costo minimo, cioè affitto di zona più tragitti hub ↔ consegna, approssimati alla Daganzo.
- **Risultato:** un hub, lo **Schlachthofareal** (bordo città, lotto di 55.125 m²). Con solo farmacie e alimenti vinceva il Busgarage Hardau.

### 2.3 Giri (`vrp.py`, `chain.py`)

- **VRPTW con OR-Tools**: flotta mista, capacità in EUP, finestre orarie, turno di 9 h, divieto per i veicoli sopra 3,5 t prima delle 05.
- **Due problemi per prodotto**: la catena CST dall'hub e il camion diretto dal consolidation hub a 50 km.
- **Un giro per veicolo al mattino**: un veicolo non fa un secondo giro.
- **Quota attiva casuale**: ogni giorno si estrae quali punti ricevono merce, con seed fisso.

### 2.4 Costi per EUP (`compare`)

- **Nolo di un giro** = (CHF/km × km + CHF/h × (durata + 0,75 h) + notte) × refrigerato × (1 + congestione + carburante).
  - **Notte**: +25% × 60% della tariffa oraria, sulle ore prima delle 06:00.
  - **Refrigerato**: +20% su tutto il veicolo se la merce lo impone (farmaci GDP, alimenti, gastro), altrimenti solo sulla quota fredda.
- **Handling**: scarico 2 min + movimento 3 min, a 36,52 CHF/h (+25% sulla quota notturna), più le voci A non di personale. La merce fredda costa ×(1 + 0,20 × quota fredda).
- **Spazio**: superficie del prodotto = min(EUP del mattino, 1.800) × 5 m² + veicoli × 40 m², a tariffa di zona più l'extra della cella fredda. Si aggiungono 2.500 CHF/anno di colonnina per ogni veicolo elettrico [ASS]. Lo spazio libero non è valorizzato.
- **Box isotermici**, solo sulla catena CST [ASS]: farmaci 8, alimenti 3, gastro e istituzioni 5 CHF per EUP refrigerato.
- **Personale minimo**: 1 persona in hub dalle 03 alle 08 [ASS]. Si paga solo la parte non già coperta dall'handling.

### 2.5 Prodotti: tutto [ASS] salvo dove indicato

| Prodotto | EUP per fermata | Quota attiva | kg/EUP | Finestra | Fermata (fissa + per EUP) | Flotta hub | Flotta strada | Freddo | Esente dal divieto | Giorni/anno |
|---|---|---|---|---|---|---|---|---|---|---|
| Farmacie | 0,5 (1 RC) | 100% | 300 | 06–08 | 5 + 4 min | bici, van, e-truck | van, 18 t | 10% a 2–8 °C, veicolo GDP +20% | no | 300 |
| Alimenti freschi (supermercati) | 2,0 | 100% | 400 | 05–07:30 | 10 + 4 | e-truck | 18 t | 100% | **sì** | 300 |
| Posta | 20,5 per ufficio | 100% | 400 | 05–07 | 5 + 2 | van, e-truck | 18 t | – | no | 300 |
| Edilizia (componenti minori) | 1,0 | 30% | 500 | 06:30–10 | 10 + 4 | van, e-truck | van, 18 t | – | no | 250 |
| Ricambi auto | 0,5 | 80% | 500 | 06–07:30 | 5 + 4 | van, e-truck | van, 18 t | – | no | 250 |
| Gastro (HoReCa) | 0,5 | 15% | 400 | 06–10 | 8 + 4 | van, e-truck | van, 18 t | 60% | no (carico misto) | 300 |
| Istituzioni (ospedali, case di cura, mense) | 1,0 | 100% | 400 | 05:30–08 | 10 + 4 | van, e-truck | van, 18 t | 60% | no | 300 |

Come sono stimati i volumi:
- **Posta**: 1 miliardo di invii non lettere [EXT PostCom 2024], diviso in 300 milioni di pacchi e 700 milioni di giornali. Zurigo ne riceve il 5%, su 300 giorni. Per roll container: 40 pacchi, 8.000 lettere o 600 giornali. Totale circa 739 EUP al giorno su 36 uffici [ASS].
- **Gastro**: circa il 40% dei locali riceve un grossista ogni giorno, × circa il 40% dei volumi che aderisce a CST, cioè circa il 15%. Bevande escluse.
- **Edilizia**: niente cemento, inerti né acciaio; solo ferramenta, elettrico, sanitari e vernici. Il 10% della merce è pericolosa.
- **Alimenti sulla flotta delle farmacie**: un VRPTW unico; i freschi salgono sui veicoli delle farmacie se c'è posto, altrimenti su e-truck refrigerati dedicati.

### 2.6 Restock extra: consegne in giornata che oggi non si fanno

- Le richieste arrivano tra le 9 e le 18 per le farmacie, tra le 7:30 e le 17 per le officine.
- Fino a 5 ondate al giorno; ogni punto chiede 1 RC con probabilità del 30%; consegna entro 3 h.
- **Ricavo** per consegna: 50 CHF per le farmacie (proxy: il prezzo Post "finestra di 2 ore" [CST 1]), 60 CHF per le officine [ASS].
- **Hub aperto** dall'inizio delle richieste fino a 2 h dopo l'ultima. Se ci sono entrambi i prodotti, una sola persona copre le due fasce.

### 2.7 Demo

- Griglia di 768 scenari: distanza 30 o 50 km × restock da 0 a 5 × 32 combinazioni dei prodotti opzionali.
- Le farmacie sono sempre attive.
- Tutto precalcolato: la demo funziona offline.

---

## 3. Rete città (nostra): `work/06_network/citymodel.py`

**Domanda a cui risponde:** quanto margine c'è su **tutta Zurigo**, segmento per segmento, con più hub, e quanto si riempie la funicolare.

### 3.1 Punti

- **Fonte**: `data/zh_pois.json`, con 6.739 oggetti OSM nel confine del Comune di Zurigo [OSM via overpass.osm.ch, 5 dicembre]. I cantieri vengono da `osm_construction.json` di modello1.
- **Classificazione dei negozi** [OURS], per tag OSM:
  - panetterie: bakery, pastry;
  - freschi: macelleria, gastronomia, frutta e verdura, formaggi, pesce;
  - alimentari indipendenti: convenience, supermarket, grocery non di catena;
  - catene: Migros, Coop, Denner, Lidl, Aldi, Spar, Volg, migrolino, avec, voi, Coop Pronto;
  - non-food: 10 sottotipi;
  - i servizi (parrucchieri, lavanderie, officine…) sono esclusi.
- **Totale**: 5.721 punti, **3.480,9 EUP al giorno**, più 1.261 EUP di resi.

### 3.2 Segmenti [OURS]

| Segmento | EUP al giorno per punto | kg/EUP | Resi | Freddo | GDP | Fermata (min) | Veicoli hub | Origine strada |
|---|---|---|---|---|---|---|---|---|
| Farmacie | 0,5 | 300 | **80%** (vaschette, box, resi) [mentor brief] | 10% | sì | 4 + 4 | bici, van, truck | 50 km, piattaforma |
| Posta | **4,0** per ufficio (~8 RC) | 400 | 30% | – | – | 4 + 3 | van, truck | 50 km, piattaforma |
| Gastro | ristorante 0,6 · fast food 0,4 · caffè, bar, pub 0,25 | 350 | 30% | 40% | – | 4 + 4 | bici, van, truck | 50 km |
| Panetterie | 1,0 | 200 | 50% | 30% | – | 4 + 4 | bici, van, truck | 50 km |
| Freschi | 0,5 | 350 | 30% | 60% | – | 4 + 4 | bici, van, truck | 50 km |
| Alimentari indipendenti | 0,6 | 350 | 30% | 30% | – | 5 + 4 | van, truck | 50 km |
| Catene di supermercati | supermercato **4** · minimarket di catena 1 | 350 | 50% | 30% | – | 8 + 3 | van, truck | **30 km** (centro di distribuzione della catena) |
| Non-food | da 0,1 a 0,4 secondo il tipo; grande magazzino 2,0 | 200 | 20% | – | – | 4 + 4 | bici, van, truck | 50 km, piattaforma |
| Cantieri | **0,9** | **800** | 40% | – | – | 10 + 6 | solo e-truck | 50 km |

I volumi di supermercati, panetterie e gastro sono stati confrontati con lo studio città del team: 4.178 negozi e 1.727 ristoranti.

### 3.3 Ondate e finestre [OURS]

| Segmento | Partenze CST | Consegne al giorno | Finestra della strada |
|---|---|---|---|
| Farmacie | 2 passaggi (base), 4 come opzione: 07:00 + ogni 12/n ore | 2 | 07–09 |
| Posta | 08:00 (60%), 15:00 (40%) | 2 | 08–10 |
| Gastro | 06:00, 08:00 | 1 | 06–10 |
| Panetterie | 04:45, 05:30 | 1 | 05–07 |
| Freschi | 05:30, 07:00 | 1 | 05–08 |
| Alimentari indipendenti | 06:00, 07:30 | 1 | 06–09 |
| Catene | 05:15, 06:30 (70%), 14:00 (30%) | 2 | 05–08 |
| Non-food | 07:00, 08:30 | 1 | 07–10 |
| Cantieri | 07:00, 08:00, 09:00 | 1 | 07–11 |

Ogni giro CST dura al massimo 2 h. La finestra di consegna dura 2–4 h a seconda del segmento.

### 3.4 Catena CST

- **3 hub** scelti come p-mediana tra i siti candidati: **Binz/Giesshübel, Schlachthofareal, Oerlikon**.
- **Tempi**: la merce arriva 83 minuti di funicolare + 0,5 h prima della partenza del giro; il ritorno dura 1,5 h.
- **Giri**: settori di sweep intorno all'hub + 2-opt (euristica, non OR-Tools).
- **Flotta in pool**: più giri per veicolo nella giornata. Si pagano le ore occupate + 0,75 h di preparazione, con un **minimo di 4 h al giorno** [OURS]. Il mix di veicoli per hub è cercato con una ricerca locale, con tolleranza di +1 CHF/EUP per segmento.
- **Handling**: 2 movimenti per EUP, cioè le voci A non di personale + personale a 36,52 CHF/h diviso per un **utilizzo del 70%** [ASS del filone hub S0/S1].
- **Costi fissi per hub**: dispatcher 8 h + **presenza minima 16 h** (almeno una persona dalle 04 alle 20) [OURS]. Stazione, ramo della funicolare e IT **non** sono nel modello.
- **Spazio**: affitto di bordo città a 130 CHF/m², 5 m² per EUP al giorno + 40 m² per veicolo [CST 3 via params].
- **Box isotermici**: 8 CHF per EUP freddo, per tutti i segmenti (preso dalla farmacia di modello1).
- **Opzione e-van 4,25 t** [OURS, FINDINGS W02]: 8 posti, 1,35 t, 0,54 CHF/km e 70,24 CHF/h. È esente dal divieto notturno.

### 3.5 Strada (variante a/b/c/d) [OURS]

- **Veicolo**: il più economico fattibile tra furgone diesel 3,5 t e camion 18 t.
- **Partenza**: dall'origine, all'ora che serve perché il tratto in città stia nella finestra.
- **Divieto notturno**: i camion sopra 3,5 t non possono essere in città prima delle 05. Ne sono esenti **solo panetterie e freschi**, perché il carico è fresco per almeno il 75% [OURS, VRV 91a]. Gastro, catene e alimentari indipendenti hanno carichi misti e non sono esenti.
- **Varianti**:
  - (a) un mittente, da 50 km;
  - (b) 2, 3 o 5 mittenti che si dividono gli stessi indirizzi;
  - (c) **piattaforma a circa 12 km**, per farmacie, Posta e non-food [OURS, mentor brief: Regensdorf]: semirimorchio 40 t (33 EUP) fino alla piattaforma, 1 h di sosta in banchina, 2 movimenti di handling, poi furgoni o 18 t;
  - (d) giri condivisi dei corrieri: non-food, Posta e alimentari indipendenti negli stessi giri, finestra 07–10, costo diviso a metà tra fermate ed EUP.
- **Caso base**: variante (c) dove c'è una piattaforma, altrimenti (a).

### 3.6 Funicolare, giornata e beneficio pubblico

- **Occupazione**: 1.800 container l'ora per direzione. Al picco di oggi passano 834 container l'ora, cioè la capacità è 2,16 volte il picco. Con il piano della giornata il picco scende a 309 l'ora e la capacità diventa 5,82 volte il picco.
- **CO₂**: strada 10,19 kg/EUP contro CST 0,42 [CST 8]. Costi esterni 13,4 CHF/EUP.
- **Frequenza e nuovi mercati** (`freqmarkets.py`): si aumentano i passaggi e si guarda il ricavo aggiuntivo per segmento.

### 3.7 Sensibilità già calcolate (A2, A3)

- Pallet per fermata, volume, salario, distanza dell'hub (30 o 70 km), e-van 4,25 t.
- Numero e posizione degli hub, supplemento notturno 23–06, affitto della piattaforma (90 CHF/m² ±50%, stima nostra), affitto degli hub in città ×1,5 e ×2, combinazioni.

---

## 4. Modello unito: `python citymodel.py --merged`

Prende tutto il motore della rete città e aggiunge 4 interruttori. Con tutti spenti si torna alla vecchia base, 18,62 CHF/EUP.

| Interruttore | Cosa cambia | Da dove viene |
|---|---|---|
| `night` | +25% × 60% della tariffa oraria del veicolo per le ore dell'autista prima delle 06 (fascia 00–06); +25% su 36,52 CHF/h per il personale di hub e piattaforma; su entrambe le catene | modello1 + LL art. 17b |
| `cool` | box per prodotto al posto di 8 CHF per tutti. Abbinamento [OURS]: farmacie 8; panetterie, freschi, alimentari e catene 3; gastro e istituzioni 5; Posta, non-food, cantieri e officine 0 | modello1 |
| `newsegs` | due segmenti nuovi con i parametri di modello1: **officine** (0,5 × 80% = 0,4 EUP, 500 kg, 06–07:30) e **istituzioni** (1 EUP, 400 kg, 60% freddo, GDP, 05:30–08) | modello1 + OSM |
| `one_tour` | un giro per veicolo, solo come sensibilità | modello1 |

Scelte nostre dentro il merge [OURS]:
- **Resi** al 30% per officine e istituzioni.
- **Ondate**: officine alle 05:45; istituzioni alle 05:15 e alle 06:00.
- **Volume atteso** su ogni punto, invece della quota attiva estratta a caso.
- **Doppioni**: tolto un punto con lo stesso id OSM, oppure a meno di 30 m con una parola del nome in comune.
- **Confine della città**: tolti 40 punti fuori Comune. Restano 94 officine e 63 istituzioni.

**Non uniti:**
- il ricavo dei restock: è un prezzo e si sovrappone alle frequenze;
- il suo hub unico: `hub.py` serve solo per verificare lo spazio;
- un giro per veicolo: resta solo come sensibilità.

---

## 5. Dove i due modelli divergono: da allineare o da spiegare

| Tema | modello1 | Rete città | Effetto |
|---|---|---|---|
| Hub | 1 (Schlachthof) | 3 | Con 1 hub la rete città scende da 18,62 a 2–6 CHF/EUP (A3) |
| Flotta | 1 giro per veicolo | pool, minimo 4 h | Con 1 giro per veicolo: −23,46 CHF/EUP |
| Giri | VRPTW OR-Tools | sweep + 2-opt | Euristica il 2,2% (farmacie) e il 3,9% (Posta) più cara del VRPTW |
| Notte | nella base (60% autista, prima delle 06) | base 0%; A3 sul salario pieno, 23–06 | Merge: −0,36 CHF/EUP |
| Box isotermici | per prodotto, 8/3/5 | 8 per tutti | Merge: +0,94 CHF/EUP |
| Resi | nessuno | 20–80% per segmento | Più carico e tempo per CST e per la strada |
| Posta | 20,5 EUP per ufficio, 05–07 | 4 EUP per ufficio, 2 passaggi, 08–10 | Volumi Posta molto diversi: **da validare** |
| Cantieri | 1,0 EUP × 30% attivi = 0,3, 500 kg | 0,9 EUP, 800 kg (commento "da modello1", ma i parametri attuali di modello1 sono diversi) | **Incoerenza da sistemare** |
| Alimenti | 2 EUP per supermercato, tutto freddo, esenti | catene 4 EUP, 30% freddo, non esenti, da 30 km; freschi e panetterie esenti | Il divieto notturno pesa diversamente |
| Gastro | 0,5 EUP × 15%, 60% freddo | 0,25–0,6 EUP per tipo di locale, 40% freddo | Volumi gastro molto più alti nella rete città |
| Finestra farmacie | 06–08 | 07–09 | Diverso per l'esenzione e i turni |
| Strada | camion diretto da 50 km, 40 t solo in sensibilità | piattaforma a 12 km con 40 t (variante c) | Con i 40 t diretti, modello1 trova margine negativo per Posta ed edilizia |
| Restock | ricavo 50/60 CHF per consegna | frequenza → nuovi mercati | Da non sommare |

## 6. Da validare con i mentor, in ordine di peso sui numeri

1. **Numero e costo fisso degli hub**: stazione, ramo della funicolare e IT mancano. Con questi costi i 3 hub potrebbero non convenire.
2. **Finestra delle officine 06–07:30**: vale circa 10.600 CHF/giorno nel merge.
3. **Volumi**: Posta (4 contro 20,5 EUP per ufficio), cantieri (0,3 contro 0,9 EUP), gastro (15% attivi).
4. **Quota autista del 60%** e fascia notturna (00–06 contro 23–06).
5. **Supplemento refrigerato del 20%**: nel Data Pack è un prezzo, qui è usato come costo.
6. **Distanze**: linea d'aria × 1,3 e 20 km/h, invece della rete reale (OSRM).
7. **Affitto della piattaforma**: manca una fonte pubblica per Zurigo; usiamo la tariffa CST ±50%.
8. **Turno minimo di 4 h e utilizzo del personale al 70%**: valgono −23 CHF/EUP se si passa a un giro per veicolo.
