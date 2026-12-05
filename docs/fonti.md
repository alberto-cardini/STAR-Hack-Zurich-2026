# Fonti del modello

Tre categorie:
- **[CST]**: Data Pack del caso. È riservato: non pubblicarlo e non condividerlo fuori dal team.
- **[EXT]**: fonte esterna pubblica, verificata.
- **[ASS]**: assunzione del team. Il valore e il ragionamento sono in `model/params.py`, alla riga marcata `[ASS]`.

Ultimo aggiornamento: 2026-12-05.

## 1. Data Pack CST

File: `CST_Data_Pack/2_Data_Pack/CST_Case_Data_Pack_START_Hack_2026_EN.xlsx`

| Foglio | Cosa usa il modello |
|---|---|
| 1_Road_Baseline | Calcolatore del giro su strada, supplementi della Posta (fascia oraria, consegna entro le 08), congestione +7.28%, carburante +8%, supplemento refrigerato +20% (listino Citytrans, è un PREZZO) |
| 2_Vehicle_Costs | Tariffe ASTAG per km e per ora dei veicoli: furgoni, camion 18 t, semirimorchio 40 t, diesel ed elettrici |
| 3_Hub_Space | Affitti per zona (centro, city edge, periferia), deposito freddo da 200 CHF/m² in su, costo di nuova costruzione |
| 4_Handling | Handling A (costo, senza personale e senza edificio) e B (prezzo Citytrans, 7 CHF a movimento), supplemento notturno del 50% sul prezzo |
| 5_System | Funicolare: 1'800 EUP/h per direzione, 60'000 EUP/giorno, 10 m/s |
| 6_Hub_and_Area | Tabella confrontata con l'output del modello (`out/data_pack_6_7.csv`) |
| 7_Volumes | Tabella confrontata con l'output del modello (`out/data_pack_6_7.csv`) |
| 8_Staff_Emissions | Salario del personale (lohncheck, 36.52 CHF/h con gli oneri sociali), tariffa di mercato 94 CHF/h, fattori di emissione, corrente ewz |

Altri documenti CST:
- Handbuch (regole del caso, in particolare la regola 6: costo e prezzo non si sommano mai): `CST_Data_Pack/1_Read_me_first/CST_Case_Handbuch_START_Hack_2026_EN.pdf`
- Emission factors – mobitool (docx): rimanda soltanto a mobitool v3.1 per tutti i veicoli che non sono nel foglio 8

## 2. Dati geografici

| Dato | Fonte |
|---|---|
| Farmacie (101), supermercati e mercati (174), uffici postali (36), cantieri (337, `landuse`/`building=construction`), officine (117, `shop=car_repair`), locali (2'580, `amenity=restaurant/cafe/bar/pub/fast_food/biergarten`), ospedali, case di cura e mense (82), aree industriali candidate per l'hub (100) | [EXT] OpenStreetMap via Overpass API, © OpenStreetMap contributors (ODbL). Cache in `data/osm_*.json`. Query in `model/osm.py` |
| Centri di distribuzione della Posta | Non presenti in OSM: ho cercato `amenity=post_depot` e i nomi Zustellbasis, Briefzentrum e Paketzentrum. Per questo il modello usa gli uffici postali |

## 3. Norme

| Regola | Fonte |
|---|---|
| Divieto di circolazione notturna (22–05) per i veicoli oltre 3.5 t | [CST 1] e VRV art. 91 |
| Esenzione per gli alimenti con data di consumo entro 30 giorni (VRV art. 91a cpv. 1 lett. g) | [EXT] [ASTRA – Erläuterungen zur Änderung der VRV (6.5.2026)](https://www.astra.admin.ch/dam/de/sd-web/E2Mwsu4LdwT5/Erl%C3%A4uterungen%20zur%20%C3%84nderung%20der%20Verkehrsregelnverordnung.pdf) |
| Esenzione per i beni deperibili da consumare, lavorare o immagazzinare entro 24 ore (VRV art. 91a cpv. 1 lett. i), dal 1.7.2026 | [EXT] [Testo della modifica VRV](https://www.astra.admin.ch/dam/de/sd-web/tlOEx07kMlHw/Verkehrsregelnverordnung%20VRV.pdf), [comunicato ASTRA del 6.5.2026](https://www.astra.admin.ch/de/newnsb/rEO-ipY0tkkG), [pagina dei documenti ASTRA](https://www.astra.admin.ch/de/anpassungen-zu-fahrverboten-und-rundstreckenrennen) |
| Contesto della consultazione sulla modifica VRV | [EXT] [law.ch LawNews 05/2026](https://law.ch/lawnews/2026/05/vereinfachung-der-ausnahmetransport-bewilligungen-fahrverbot-anpassungen/), [presa di posizione sgv-usam](https://www.sgv-usam.ch/media/24403/20250911_vnla_sgv_vrv_de.pdf) |
| Supplemento salariale del 25% per il lavoro notturno temporaneo | [EXT] Legge sul lavoro (LL) art. 17b. Il modello lo applica solo alla quota autista della tariffa (60%, [ASS]) |
| Guida giornaliera massima di 9 ore | [EXT] Ordinanza sulla durata del lavoro e del riposo dei conducenti professionali (OLR 1) |
| Farmaci: veicoli a temperatura controllata, catena del freddo 2–8 °C | [EXT] Good Distribution Practice (GDP), linee guida UE 2013/C 343/01 recepite da Swissmedic. Il costo segue [CST 1] (supplemento refrigerato del 20%) |

## 4. Volumi

| Prodotto | Valore | Fonte |
|---|---|---|
| Posta: mercato postale svizzero 2024, 2.6 miliardi di invii, di cui 1.6 miliardi di lettere | dato | [EXT] [PostCom – Rapporto annuale 2024](https://www.postcom.admin.ch/dam/en/sd-web/Gy4M0dbUPiSH/PostCom%20annual%20report%202024.pdf), cifre chiave e capitolo sul mercato delle lettere |
| Posta: quota di Zurigo 5% (popolazione), 300 giorni, 300 milioni di pacchi e 700 milioni di giornali, pezzi per roll container (40 pacchi, 8'000 lettere, 600 giornali) | circa 739 pallet al giorno | [ASS] |
| Farmacie: 0.5 pallet per farmacia al giorno, 10% a temperatura controllata | | [ASS] |
| Alimenti: 2 pallet per punto vendita al giorno, 100% a temperatura controllata | | [ASS] |
| Edilizia, solo componenti minori (niente cemento, inerti, laterizi, acciaio): 50% dei 337 cantieri OSM servito al giorno, 1 pallet per cantiere (2 roll container), 0.5 t/pallet, consegna 06:30–10:00, 250 giorni, 10% merce pericolosa, oggi con furgoni e camion leggeri | circa 169 pallet al giorno | [ASS] |
| Ricambi auto (pneumatici esclusi): 80% delle 117 officine OSM ordina ogni giorno, 1 roll container (0.5 pallet), 0.5 t/pallet, consegna 06:00–07:30, 250 giorni, 15% merce pericolosa, oggi con furgoni dei grossisti; solo la consegna del mattino | circa 47 pallet al giorno | [ASS] |
| Gastronomia (ristoranti, caffè, bar, pub, fast food; 2'580 locali OSM nella bbox di Zurigo): fresco + surgelato + secco dai grossisti food-service, bevande escluse; 15% dei locali servito al giorno via CST (~40% riceve un grossista al giorno × ~40% dei volumi che aderisce a CST), 1 roll container (0.5 pallet), 0.4 t/pallet, consegna 06:00–10:00, 60% a temperatura controllata, box isotermici 5 CHF/pallet, 300 giorni, non esente dal divieto notturno (carico misto) | circa 194 pallet al giorno | [ASS] |
| Ospedali, case di cura e mense (82 strutture OSM, le mense aziendali e scolastiche in OSM mancano quasi tutte): 1 pallet per struttura al giorno (ospedale ~4, casa di cura ~0.5), consegna 05:30–08:00, 60% a temperatura controllata, 300 giorni, non esente | circa 82 pallet al giorno | [ASS] |
| Restock ricambi auto: stesso meccanismo delle farmacie, ricavo 60 CHF a consegna (urgenza officina) | | [ASS] |
| Restock: 30% di probabilità per farmacia, fascia 9–18, consegna entro 3 ore, ricavo 50 CHF | | [ASS]. Il ricavo usa come proxy la tariffa Post per la finestra di 2 ore [CST 1] |

## 5. Emissioni

| Dato | Fonte |
|---|---|
| Furgone diesel 0.38 kg CO₂-eq/km, camion 3.5–7.5 t 1.191, elettricità ewz 0.017 kg/kWh | [CST 8] (mobitool v3.0, ewz 2022) |
| Fattori per camion 18 t e 40 t diesel ed elettrici, e-van, e-cargo bike: ciclo di vita in g/tkm × carico di riferimento; per gli elettrici la catena energetica è sostituita dal mix ewz × il consumo mobitool | [EXT] [mobitool v3.1, 2025-04-08](https://assets.ctfassets.net/4y40wxcxzkmz/oVkB45ifGfz5X44f5Omb1/9d3ef33605fb6154d61d7630536c3a92/mobitool-Faktoren-v3.1-20250408.xlsx), dalla [pagina Umweltrechner Verkehr di EnergieSchweiz](https://www.energieschweiz.ch/umweltrechner-verkehr/) |

## 6. Metodo

| Elemento | Fonte |
|---|---|
| Tortuosità stradale 1.3 (km su strada / linea d'aria) | [EXT] Ballou, Rahardja, Sakai (2002), "Selected country circuity factors for road travel distance estimation", *Transportation Research Part A* 36(9) |
| Routing VRPTW con flotta eterogenea | [EXT] Google OR-Tools 9.15 (`model/vrp.py`) |
| Posizione dell'hub: centro più equo (1-center) con tolleranza del 25% e costo minimo fra affitto e tragitti di linea (Daganzo) | [EXT] metodo di Daganzo, *Logistics Systems Analysis*; tolleranza [ASS] |

## 7. Assunzioni da validare con i mentor (impatto alto)

1. Volumi per punto vendita: farmacie, alimenti, Posta.
2. Ripartizione fra pacchi e giornali, e pezzi per roll container.
3. Velocità urbana di 20 km/h.
4. Ricavo (50 CHF) e probabilità (30%) dei restock.
5. Supplemento refrigerato del 20% usato anche nella base a costi pieni: nel Data Pack è un prezzo (Citytrans), non un costo.
6. CO₂: funicolare ed edificio dell'hub esclusi (nessun dato sul consumo di energia).
7. E-cargo bike: tutti i parametri.
