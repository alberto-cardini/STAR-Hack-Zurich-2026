# Fase 5: simulazione della notte e digital twin

Codice: `archive/v1_streamlit/src/cst/simulation.py` (SimPy). Test: `archive/v1_streamlit/tests/test_simulation.py` (11 verifiche). Pagina live: `archive/v1_streamlit/app/pages/3_Digital_twin.py`.

## Cosa simula
Una notte all'hub di distribuzione, dalle 22:00 alle 10:00, a eventi discreti. È deterministica: la stessa notte dà sempre lo stesso risultato.
1. **Funicolare:** 319 container (caso base) arrivano tra le 22:00 e le 05:00 (D10a), al massimo 1 ogni 2 s (C14).
   **Arrivano nell'ordine in cui servono** (prima scadenza prima): prima i container dei primi viaggi dei camion,
   poi quelli dei depositi e dei secondi viaggi. La sequenza si decide all'hub di consolidamento: è parte del concetto operativo.
2. **Scarico:** gli addetti del turno di notte (H09 = 4) scaricano un container in 4 min (D09a); ogni container dà 2 roll container.
3. **Micro-hub (segmento B):** i camion seguono il piano OR-Tools della fase 4. Un camion si carica fino a 30 min prima della partenza
   prevista, se la merce è pronta; parte non prima delle 05:00 (divieto notturno). Caricare i mezzi ha la precedenza sullo scarico.
4. **Depositi (segmento A):** navette elettriche 18 t (R09 = 20 disponibili) partono piene dalle 05:00; finestra fino alle 07:00 (D10b).

**Il piano dei giri è fatto la sera prima.** Conosce il picco di domanda (previsto), non guasti, assenze e traffico.
Il twin mostra quindi piano contro realtà: chi parte in ritardo e quali consegne escono dalla finestra.

## Risultati (hub al bordo città, solo Posta)
| Scenario | Micro-hub puntuali | Ultima consegna B | Depositi entro le 07:00 | Coda massima | Ultimo miglio B, CHF/EUP |
|---|---|---|---|---|---|
| **Giornata normale** | **16/16** | 07:49 | **100%** (ultima 06:33) | 50 | 18,7 |
| Guasto funicolare 60 min alle 02:00 | 15/16 | 08:11 | 93% | 74 | 18,7 |
| Guasto funicolare 120 min alle 03:30 | 15/16 | 08:34 | 88% | 64 | 18,7 |
| Picco di domanda +40% | 9/16 | 09:51 | 78% | 160 | 17,7 |
| Un addetto assente (3 invece di 4) | 13/16 | 09:50 | 77% | 105 | 18,5 |
| Traffico −30% velocità | 15/16 | 08:23 | 100% | 50 | 21,7 |
| Picco +40% con 5 addetti, 25 navette | 16/16 | 07:54 | 98% | 97 | 18,0 |
| Guasto 60 min alle 02:00 con 5 addetti | 16/16 | 07:49 | 100% | – | 18,7 |
| 4 corrieri aderenti (4 addetti) | 13/16 | 08:44 | 88% | 114 | – |
| 4 corrieri aderenti con 5 addetti | 16/16 | 07:36 | 88% | 54 | – |

## Cosa abbiamo imparato
1. **Una notte normale funziona** con 4 addetti, 5 camion e 19 navette: tutti i micro-hub entro le 08:00 e tutti i depositi entro le 07:00.
   Il costo simulato dell'ultimo miglio coincide con quello del piano (18,7 CHF per EUP).
2. **La risorsa critica sono gli addetti, non i mezzi.** Con 3 addetti la coda allo scarico arriva a 105 container e 3 micro-hub
   restano fuori finestra; con 2 il sistema non regge. Scaricare 319 container a 4 minuti l'uno, più caricare i mezzi,
   occupa 4 persone quasi per tutta la notte. **Domanda per i mentor:** quanto dura davvero lo scarico di un container CST (D09a)?
3. **La sequenza della funicolare conta.** Con i container in ordine casuale (o mescolati in modo uniforme) i camion aspettano
   la merce fino alle 05:30 e 1 micro-hub è in ritardo anche in una notte normale. In ordine di scadenza, 16/16.
4. **I depositi chiedono molte navette per poche ore:** 19 navette tra le 05:00 e le 07:00 (con 15 la quota puntuale scende all'84%). È il motivo per cui la flotta
   lavora poco (vedi la leva "flotta usata solo dalle 4 alle 8" in docs/04) e un altro argomento contro il segmento A.
5. **Un guasto di 1 ora nella notte si assorbe con un addetto in più** (16/16 con 5 addetti): dopo la ripresa la funicolare recupera
   alla capacità massima e il collo di bottiglia torna lo scarico. **Un guasto di 2 ore alle 03:30 no:** anche con 6 addetti un
   micro-hub arriva alle 08:00, perché la merce è scaricata dopo le 05:30. Lì serve ripianificare i giri, che il twin non fa.
   Il **picco del 40%** si assorbe con 5 addetti e 25 navette, senza camion in più.
6. **Il traffico costa più del guasto:** +3 CHF per EUP sull'ultimo miglio, perché i camion girano più a lungo.
7. **Il bundling costa personale:** con 4 corrieri aderenti il volume cresce e 4 addetti non bastano (13/16); con 5 i micro-hub
   tornano in orario (i depositi restano all'88%: servono anche più navette).

## Il digital twin (pagina "Digital twin")
- **Scenari pronti:** giornata normale, guasto della funicolare (1 h e 2 h), picco di domanda (Black Friday), addetto assente, traffico.
  Ognuno si può modificare (ora e durata del guasto, picco, assenti, traffico).
- **Risorse:** addetti, navette, camion, posizione dell'hub, corrieri aderenti.
- **Indicatori** confrontati con la giornata normale e un messaggio con le leve quando qualcosa esce dalla finestra.
- **Mappa animata** (deck.gl TripsLayer): orologio, Play/Pausa, cursore del tempo. I micro-hub diventano blu quando sono serviti in orario
  e arancio se in ritardo, l'hub si allarga con la coda, il pannello mostra i container arrivati e lo stato della funicolare.
- **Grafici:** coda allo scarico e consegne cumulate, giornata normale contro scenario; viaggi previsti contro simulati; registro eventi.

Per la demo (verificata): scenario "Guasto della funicolare (1 h dalle 02:00)", Play dalle 04:40: un micro-hub diventa arancio alle 08:11.
Poi addetti da 4 a 5: tutto blu, ultima consegna 07:49. Secondo atto: "Picco di domanda", 9/16; addetti 5 e navette 25: 16/16.

## Limiti
- Il piano dei giri non si ripianifica durante la notte: dopo un guasto i camion aspettano la loro merce invece di scambiarsi le fermate.
- Tempi fissi (nessuna variabilità casuale): è un twin dei valori medi. Un'estensione è ripetere la notte con tempi casuali e dare
  la probabilità di puntualità.
- Il segmento A usa un deposito rappresentativo (Planzer) per tutti i corrieri.
- Mappa di base OpenStreetMap e deck.gl caricati da internet: in demo serve la connessione.
- La pagina non è collegata a dati reali in tempo reale: "digital twin" nel senso di modello eseguibile del sistema, alimentato dal registro.

## Come usarlo
```bash
.venv/bin/python -m pytest -q tests
```

```bash
streamlit run archive/v1_streamlit/app/streamlit_app.py
```
Pagina **Digital twin** nel menu a sinistra (se l'app era già aperta, va riavviata). La prima simulazione dura circa 5 secondi
(calcolo dei giri), le altre meno di un secondo.
