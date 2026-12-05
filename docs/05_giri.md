# Fase 4: giri dell'ultimo miglio (VRPTW con OR-Tools)

Codice: `archive/v1_streamlit/src/cst/routing.py`. Test: `archive/v1_streamlit/tests/test_routing.py` (7 verifiche). Pagina live: `archive/v1_streamlit/app/pages/2_Giri.py`.
Distanze stradali reali: `data/raw/osrm_tabella.json` (OSRM su dati OpenStreetMap, 2026-12-05).

## Il problema
**VRPTW eterogeneo multi-viaggio** dall'hub di distribuzione ai 16 micro-hub (segmento B), per una giornata tipo.
- **Domanda:** roll container per micro-hub = quota di popolazione × volume verso i micro-hub (tutti i corrieri aderenti).
- **Mezzi:** camion 18 t elettrico (5 disponibili), furgone elettrico (8), bici cargo (6); capacità in roll container × riempimento 85%.
- **Divieto notturno:** i camion oltre 3,5 t partono non prima delle 05:00; furgoni e bici possono partire dalle 04:00.
- **Finestra:** consegne ai micro-hub tra le 04:00 e le 08:00 (D10c). Ogni mezzo può fare fino a 3 viaggi,
  e il viaggio successivo parte solo dopo il rientro del precedente.
- **Costo di ogni arco:** km × tariffa variabile + ore × tariffa fissa. È la stessa funzione del modello dei costi,
  con salario, utilizzo della flotta e supplementi.
- **Tempo a ogni fermata:** 10 min fissi + 1 min per roll container scaricato, più il carico all'hub degli stessi roll.
- **Solver:** OR-Tools Routing, prima soluzione con cheapest arc, poi guided local search per 5 secondi.

Il segmento A (depositi) non ha bisogno di un VRP: sono navette piene a 1 fermata, già nel modello dei costi.

## Hub (nostre scelte, R01 e R02)
- **Bordo città:** area industriale di Altstetten vicino all'uscita A1 (47,3915; 8,4790).
- **Urbano:** Zürich-West, Kreis 5 (47,3870; 8,5180).

## Risultati (costo pieno, CHF per EUP)
| Scenario | Ultimo miglio: giri reali | Stima analitica | Margine pesato con i giri reali |
|---|---|---|---|
| Bordo città, solo Posta | 18,8 (7 viaggi, 112 km, 4 camion) | 18,9 | −3,2 |
| Bordo città, 4 corrieri | 17,7 (5 camion) | 16,4 | +0,9 |
| Urbano, solo Posta | 16,4 (7 viaggi, 83 km) | 13,8 → **16,4 dopo la calibrazione** | −0,6 |
| **Urbano, 4 corrieri** | 15,3 (9 viaggi, 96 km) | 12,4 | **+3,7** (+4,4 con supplementi) |

## Cosa abbiamo imparato
1. **La stima analitica regge per l'hub al bordo città** (18,9 contro 18,7), ma era **troppo ottimista per l'hub urbano**:
   la distanza media dall'hub all'area dei micro-hub era 2 km, quella reale è circa 4. L'ho corretta nel registro (L02b = 4 km).
   Il vantaggio dell'hub urbano resta, ma è più piccolo: margine pesato −0,6 invece di +0,1 con la sola Posta.
2. **Bastano 4–5 camion elettrici** per servire tutti i 16 micro-hub tra le 05:00 (fine del divieto notturno) e le 08:00, con circa 2 viaggi a testa.
   Con l'hub al bordo città e 4 corrieri, 4 camion non bastano: un micro-hub resta senza consegna. Per questo il default è 5 (R05).
3. **Furgoni e bici non vengono mai scelti.** Ogni micro-hub riceve 2–14 roll container al giorno, più di quanti ne porti un furgone (3,4).
   Il loro posto è nella consegna finale dei corrieri a partire dai micro-hub, non nell'ultimo miglio di CST.
4. **Il risultato del modello dei costi non cambia nella sostanza:** il margine pesato diventa positivo con hub urbano e 3–4 corrieri.

## Limiti
- Le linee sulla mappa sono tratti dritti tra le fermate; i costi usano invece le distanze stradali OSRM.
- La velocità in città è una media fissa (20 km/h, X02) che include traffico e manovre; le durate OSRM sono a traffico libero e non le usiamo.
- Niente consegne divise: un micro-hub è servito da un solo viaggio, a meno che la sua domanda superi il mezzo più grande.
- Il numero di mezzi è un dato in ingresso (R05–R07): il VRP minimizza il costo, non la flotta.

## Come usarlo
```bash
.venv/bin/python -m pytest -q tests
```
Nell'app, pagina **Giri**: posizione dell'hub, corrieri, quota micro-hub, mezzi disponibili e supplementi.
Il calcolo dura circa 5 secondi e il risultato resta in cache per gli stessi parametri.
