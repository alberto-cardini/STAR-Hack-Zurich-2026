# Fase 2: volumi, destinazioni e ipotesi

Parte da `docs/02_scenario.md`. Tutti i numeri sono nel registro `data/ipotesi.csv`;
le destinazioni sono in `data/destinazioni.csv`, generato da `scripts/costruisci_destinazioni.py`.

## Destinazioni dell'ultimo miglio (D13)
**16 micro-hub neutrali + 4 depositi di corrieri.**

- **Micro-hub:** uno per Stadtkreis, in un **ufficio postale esistente** (coordinate da OpenStreetMap).
  I Kreis sopra 50.000 abitanti ne hanno di più: Kreis 3 e 9 due, Kreis 11 tre.
  Ogni micro-hub serve una quota della popolazione del suo Kreis (Open Data Zürich, 2025: 452.421 abitanti).
  Perché gli uffici postali: hanno già spazio, orari e flussi di pacchi, quindi il pilota parte senza costruire nulla.
- **Depositi:** Planzer Paket a Zürich-Altstetten (Hermetschloostrasse 12, coordinate verificate).
  **Posta, DPD e DHL sono "da individuare"**: OpenStreetMap non li riporta, vanno chiesti ai mentor.

## Volumi al giorno (caso base)
| Passo | Valore | Registro |
|---|---|---|
| Pacchi Posta verso la città | 31.000 | D11 |
| Altri corrieri | +25% (0–50%) | D11c |
| Pacchi per roll container | 50 (30–80) | D08b, **aperta** |
| Quota verso i micro-hub | 25% (10–40%) | D11b |
| **Roll container ai micro-hub (solo Posta)** | **~155 al giorno**, da 2 a 14 per micro-hub | calcolo |
| **Roll container ai depositi (solo Posta)** | **~465 al giorno** | calcolo |

Fermate piccole verso i micro-hub (2–14 roll, cioè 1–7 EUP) e fermate grandi verso i depositi:
è la stessa divisione dei due benchmark D6.

I volumi **non** sono scritti in `destinazioni.csv`: il modello li calcola dai parametri, così la giuria può cambiarli live.

## Ipotesi aggiunte in questa fase
| Area | Ipotesi | Valore (range) |
|---|---|---|
| Veicoli | camion 18 t elettrico | 30 roll container (= 15 EUP; 6 t su 6,8 t di portata) |
| | furgone elettrico | 4 roll container (0,8 t su 0,85 t) |
| | bici cargo | 1 roll container; 40 CHF/h rider incluso (35–50) + 0,10 CHF/km |
| Carico | peso medio di un roll container | 200 kg (150–300) |
| Hub | movimento interno di un roll container | 2 min (1–3) |
| | carico sul veicolo | 1,5 min per roll (1–2) |
| | personale (derivato dai dati CST) | 36,5 CHF/h |
| | superficie | 2,5 m² per EUP al giorno (1,5–4) |
| Orari | arrivi dalla funicolare | 22:00–05:00 |
| | consegne ai depositi, mezzi > 3,5 t | 05:00–07:00 |
| | consegne ai micro-hub, furgoni e bici | 04:00–08:00 |

## Limiti da dichiarare
- **La popolazione è un proxy.** Il Kreis 1 ha pochi abitanti (5.700) ma molti uffici e negozi: i pacchi B2B lì sono
  sottostimati. Una correzione possibile è usare gli addetti per Kreis (Open Data Zürich).
- **La quota di mercato della Posta non è verificata.** D11c (+25% di altri corrieri) va controllato sul rapporto annuale di PostCom.
- OpenStreetMap a Zurigo riporta pochi armadietti (17): non bastano per modellare la rete dei punti di ritiro.

## Ancora aperto
1. **D08b, pacchi per roll container:** è il parametro che pesa di più sui volumi. Va chiesto ai mentor.
2. **Coordinate dei depositi** di Posta, DPD e DHL.

## Fonti
- [Open Data Zürich: popolazione per Stadtkreis (BEV324OD3242)](https://data.stadt-zuerich.ch/dataset/bev_bestand_jahr_kreis_od3242)
- OpenStreetMap (ODbL): uffici postali e armadietti di Zurigo, estratto del 2026-12-04 in `data/raw/osm_zurigo_posta.json`
- Nominatim (OSM): geocodifica dell'indirizzo Planzer
