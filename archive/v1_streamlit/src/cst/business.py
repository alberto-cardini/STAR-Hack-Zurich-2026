"""Fase 6: beneficio pubblico, disponibilità a pagare, ricavi aggiuntivi e pilota.

Tutto parte dagli stessi parametri (data/ipotesi.csv) e dalle stesse funzioni del modello dei costi.
- Beneficio pubblico: viaggi e km dei camion, CO2 in un intervallo (fattori E01–E05 ancora da confermare con mobitool v3.1).
  La funicolare è esclusa: il Data Pack non dà il suo consumo di energia.
- Ricavi aggiuntivi: ognuno in CHF per EUP spedito in andata, così si somma al costo massimo della funicolare.
  Il caso base (costo pieno, D5) resta il titolo; premi e ricavi sono una riga separata.
- Pilota: costo netto in più rispetto a oggi, perché senza funicolare la merce arriva all'hub con una navetta su strada.
"""
from __future__ import annotations

import math
from pathlib import Path

import pandas as pd

from cst import cost_model as cm

ROOT = Path(__file__).resolve().parents[4]   # repo root (archive/v1_streamlit/src/cst)


# ---------------------------------------------------------------- beneficio pubblico
def _viaggi_B_strada(p: dict) -> list[dict]:
    """Camion diretti 18 t diesel verso i micro-hub, uno per corriere aderente (stessa logica di camion_diretto_B)."""
    out = []
    for v in cm.volumi_corrieri(p):
        rc_c = v / p["D08b"] * p["D11b"]
        drop = rc_c / cm.N_MICROHUB / cm.RC_PER_EUP
        r = cm.camion_diretto_B(p, False, drop)
        rc_giro = min(p["D07a"] * cm.RC_PER_EUP * p["D06c"], r["fermate"] * max(0.02, drop * cm.RC_PER_EUP))
        viaggi = rc_c / rc_giro
        km_citta = 2 * p["L08"] + (r["fermate"] - 1) * p["L03"]
        out.append(dict(viaggi=viaggi, km=viaggi * r["km"], km_citta=viaggi * km_citta))
    return out


def beneficio_pubblico(p: dict, intervalli: dict | None = None, km_B_hub: float | None = None,
                       viaggi_B_hub: float | None = None, veicolo_B_hub: str | None = None) -> dict:
    """Confronto giornaliero e annuo tra camion diretti e catena hub (solo tratti su strada).

    `intervalli` = params.intervalli() per l'intervallo di CO2. Con `km_B_hub` e `viaggi_B_hub` il segmento B
    usa i giri reali di OR-Tools invece della stima analitica.
    """
    b = cm._base(p)
    giorni = p["V03"]
    rc_A = b["rc_giorno"] * (1 - p["D11b"])
    rc_B = b["rc_giorno"] * p["D11b"]

    # strada: semirimorchi pieni ai depositi, camion 18 t per corriere ai micro-hub
    viaggi_A = rc_A / (p["D07d"] * p["D06c"])
    strada_B = _viaggi_B_strada(p)
    strada = [
        dict(tratto="Depositi (A)", veicolo="semirimorchio 40 t diesel", viaggi=viaggi_A, km=viaggi_A * 2 * p["D04"],
             km_citta=viaggi_A * 2 * p["L01a"]),
        dict(tratto="Micro-hub (B)", veicolo="camion 18 t diesel", viaggi=sum(x["viaggi"] for x in strada_B),
             km=sum(x["km"] for x in strada_B), km_citta=sum(x["km_citta"] for x in strada_B)),
    ]

    # catena hub: tratta principale sulla funicolare (sotto terra), poi mezzi elettrici in città
    dist_A = p["L01b"] if b["urbano"] else p["L01a"]
    viaggi_hA = rc_A / (p["D07e"] * p["D06c"])
    lm = cm.ultimo_miglio_B(p, False)
    if km_B_hub is None:
        o = lm["opzioni"][lm["veicolo"]]
        cap = {"camion 18 t elettrico": p["D07e"], "furgone elettrico": p["D07f"], "bici cargo": p["D07c"]}[lm["veicolo"]]
        drop = lm["eup_fermata"] * cm.RC_PER_EUP
        rc_giro = cap * p["D06c"] if drop >= cap * p["D06c"] else o["fermate"] * drop
        viaggi_B_hub = rc_B / rc_giro
        dist_B = p["L02b"] if b["urbano"] else p["L02a"]
        km_B_hub = viaggi_B_hub * (2 * dist_B + (o["fermate"] - 1) * p["L03"])
    veicolo_B_hub = veicolo_B_hub or lm["veicolo"]
    hub = [
        dict(tratto="Depositi (A)", veicolo="camion 18 t elettrico", viaggi=viaggi_hA, km=viaggi_hA * 2 * dist_A,
             km_citta=viaggi_hA * 2 * dist_A),
        dict(tratto="Micro-hub (B)", veicolo=veicolo_B_hub, viaggi=viaggi_B_hub, km=km_B_hub, km_citta=km_B_hub),
    ]

    def co2(righe, quale):
        fatt = {}
        for r in righe:
            k = {"camion 18 t elettrico": "E03", "furgone elettrico": "E04", "bici cargo": "E05",
                 "camion 18 t diesel": "E01", "semirimorchio 40 t diesel": "E02"}[r["veicolo"]]
            if quale == "medio" or not intervalli or k not in intervalli:
                fatt[r["tratto"]] = p[k]
            else:  # minimo del beneficio: diesel basso, elettrico alto; massimo: il contrario
                lo, hi = intervalli[k]
                diesel = "diesel" in r["veicolo"]
                fatt[r["tratto"]] = (lo if diesel else hi) if quale == "min" else (hi if diesel else lo)
        return sum(r["km"] * fatt[r["tratto"]] for r in righe)

    tot = lambda righe, k: sum(r[k] for r in righe)  # noqa: E731
    pesanti = lambda righe: sum(r["viaggi"] for r in righe if "camion" in r["veicolo"] or "semirimorchio" in r["veicolo"])  # noqa: E731
    diesel = lambda righe: sum(r["km"] for r in righe if "diesel" in r["veicolo"])  # noqa: E731
    out = dict(strada=strada, hub=hub)
    out["giorno"] = dict(
        viaggi_pesanti_strada=pesanti(strada), viaggi_pesanti_hub=pesanti(hub),
        km_strada=tot(strada, "km"), km_hub=tot(hub, "km"),
        km_citta_strada=tot(strada, "km_citta"), km_citta_hub=tot(hub, "km_citta"),
        km_diesel_evitati=diesel(strada) - diesel(hub),
        semirimorchi_in_citta_evitati=viaggi_A,
    )
    out["co2_t_anno"] = {q: (co2(strada, q) - co2(hub, q)) * giorni / 1000 for q in ("min", "medio", "max")}
    # in città contro tratta principale: la funicolare conta zero, quindi la parte "tratta principale" è lorda
    citta = lambda righe: [{**r, "km": r["km_citta"]} for r in righe]  # noqa: E731
    out["co2_citta_t_anno"] = (co2(citta(strada), "medio") - co2(citta(hub), "medio")) * giorni / 1000
    out["co2_tratta_principale_t_anno"] = out["co2_t_anno"]["medio"] - out["co2_citta_t_anno"]
    # pareggio: kWh per container-km che la funicolare può consumare prima di annullare il risparmio della tratta principale
    container_km = b["eup_giorno"] * p["D04"] * giorni
    out["funicolare_kwh_pareggio"] = out["co2_tratta_principale_t_anno"] * 1000 / (container_km * p.get("E06", 0.017))
    out["co2_strada_t_anno"] = co2(strada, "medio") * giorni / 1000
    out["co2_hub_t_anno"] = co2(hub, "medio") * giorni / 1000
    out["co2_kg_eup"] = (co2(strada, "medio") - co2(hub, "medio")) / b["eup_giorno"]
    out["km_diesel_evitati_anno"] = out["giorno"]["km_diesel_evitati"] * giorni
    return out


# ---------------------------------------------------------------- disponibilità a pagare
FATTORI = ["Finestra garantita", "Emissioni zero", "Merce pronta prima delle 7", "Niente magazzino in città"]

MATRICE_WTP = [
    dict(segmento="Corrieri (Posta, Planzer, DPD, DHL)", ruolo="paga: tariffa dell'hub per EUP",
         livelli=["media", "media", "alta", "alta"],
         nota="Pagano finché la tariffa dell'hub resta sotto il loro costo diretto (il margine B). "
              "Evitano camion propri in città e piccoli depositi urbani; il divieto notturno 22–05 vale anche per loro."),
    dict(segmento="Mittenti e-commerce", ruolo="paga, attraverso il corriere",
         livelli=["bassa", "media", "media", "nessuna"],
         nota="Pagano un piccolo premio per pacco per la consegna a emissioni zero (B08, B09), da ribaltare sul corriere."),
    dict(segmento="Gestori di micro-hub e punti di ritiro", ruolo="beneficia",
         livelli=["alta", "bassa", "alta", "media"],
         nota="Una consegna unica per tutti i corrieri in una finestra fissa, invece di 4 camion a orari diversi. "
              "Non paga: al massimo accetta una commissione più bassa per pacco."),
    dict(segmento="Destinatari finali (residenti, negozi)", ruolo="beneficia",
         livelli=["bassa", "media", "bassa", "nessuna"],
         nota="Meno camion diesel nelle vie e pacchi pronti al mattino. Non paga direttamente."),
    dict(segmento="Città di Zurigo", ruolo="beneficia; paga con spazio, permessi o un contratto (B10)",
         livelli=["nessuna", "alta", "media", "alta"],
         nota="Obiettivo netto zero 2040 della città. Contributo in natura: superfici per i micro-hub, permessi, finestre notturne."),
]


def ricavi_aggiuntivi(p: dict, supplementi: bool = False) -> dict:
    """Ricavi aggiuntivi in CHF per EUP spedito in andata, sommabili al costo massimo della funicolare.

    Non si sommano: la flotta usata di giorno (il modello assume già L06 = 2000 h: è il rischio coperto, non un ricavo)
    e il fatto che i resi diluiscono il costo fisso dell'hub.
    """
    b = cm._base(p)
    eup = b["eup_giorno"]
    r = cm.calcola(p, supplementi)
    nolo = (1 - p["D11b"]) * r["A"]["camion"]["costo_eup"] + p["D11b"] * r["B"]["camion"]["costo_eup"]
    affitto = p["C17"] if b["urbano"] else p["C16"]
    libero = max(0.0, p["H02"] - p["D12a"] * eup)
    pacchi_B = b["rc_giorno"] * p["D11b"] * p["D08b"]  # pacchi verso i micro-hub, tutti i corrieri aderenti
    voci = [
        dict(voce="Resi sulla funicolare (direzione vuota)", chi="corrieri", sommata=True,
             chf_eup=p["B01"] * (p["B02"] - 2 * p["H01"]),
             come="quota resi × (prezzo di mercato di 2 movimenti − costo pieno di 2 movimenti)"),
        dict(voce="Gestione dei roll container vuoti", chi="corrieri", sommata=False,
             chf_eup=p["B03"] * p["B04"] * nolo,
             come="non sommata: lo scambio pallet (4% del nolo) lo fattura anche il camion diretto, e manca il costo del servizio"),
        dict(voce="Affitto dello spazio libero dell'hub", chi="corrieri, armadietti, terzi", sommata=False,
             chf_eup=libero * affitto * (1 + p["B05"]) / (eup * p["V03"]),
             come=f"non sommata: i {libero:.0f} m² fanno parte della superficie minima H02. Con un hub costruito, "
                  "il Data Pack prevede superfici complementari da affittare (10.300 m² nell'hub di città)"),
        dict(voce="Servizi per la città", chi="città di Zurigo", sommata=True,
             chf_eup=p["B10"] / (eup * p["V03"]), come="contratto annuo (0 nel caso base)"),
    ]
    premi = [
        dict(voce="Premio finestra garantita ai micro-hub", chi="corrieri (per i loro clienti)",
             chf_eup=cm.N_MICROHUB * p["B07"] * p["B06"] / eup,
             come="16 fermate al giorno × quota che paga × listino finestra di 2 ore (Data Pack)"),
        dict(voce="Premio emissioni zero (pacchi dei micro-hub)", chi="mittenti e-commerce",
             chf_eup=pacchi_B * p["B09"] * p["B08"] / eup,
             come="pacchi verso i micro-hub × quota con premio × premio per pacco"),
    ]
    extra = sum(v["chf_eup"] for v in voci if v["sommata"])
    premio = sum(v["chf_eup"] for v in premi)
    flotta = cm.calcola({**p, "L06": 1200}, supplementi)["margine_pesato"] - r["margine_pesato"]
    return dict(voci=voci, premi=premi, ricavi_eup=extra, premi_eup=premio,
                margine_pesato=r["margine_pesato"],
                margine_con_ricavi=r["margine_pesato"] + extra,
                margine_con_premi=r["margine_pesato"] + extra + premio,
                ricavi_anno=(extra + premio) * eup * p["V03"],
                rischio_flotta_notturna=flotta)


# ---------------------------------------------------------------- pilota
KPI_PILOTA = [
    ("Costo variabile della catena hub (movimentazione + ultimo miglio)", "CHF per EUP", "≤ 35",
     "modello: 32,8 con la Posta, 32,0 con due corrieri; i costi fissi del pilota (circa 100 CHF per EUP) non dicono nulla sulla scala"),
    ("Costo attuale del secondo corriere verso gli stessi micro-hub", "CHF per EUP", "≥ 45, dai suoi dati",
     "il bundling vale soprattutto perché i corrieri piccoli oggi pagano fermate piccole (modello: 52)"),
    ("Tempo per roll container, scarico e carico", "min", "≤ 1 (D09e)", "decide gli addetti di notte (docs/06)"),
    ("Scarico di un container CST di prova", "min", "≤ 4 (D09a)", "solo se CST fornisce prototipi di container; altrimenti resta un'ipotesi"),
    ("Costo di movimentazione per movimento", "CHF", "≤ 5,28 (H01)", "il parametro che pesa di più (docs/04)"),
    ("EUP per fermata ai micro-hub", "EUP", "≥ 4", "modello: 4,6 con la Posta, 4,9 con due corrieri"),
    ("Consegne ai micro-hub tra le 04:00 e le 08:00", "%", "≥ 98", "finestra D10c"),
    ("Corrieri aderenti", "numero", "2 dal mese 4; lettera d'intenti del 3°", "break-even a circa 3 corrieri"),
    ("Km di camion diesel in città evitati", "km al giorno", "misurati contro la settimana prima", "beneficio pubblico"),
    ("Gestori dei micro-hub soddisfatti", "voto 1–5", "≥ 4", "disponibilità a pagare dei riceventi"),
]

PARTNER_PILOTA = [
    ("Posta (PostLogistics)", "corriere di base e filiali come micro-hub", "proposto"),
    ("Planzer", "secondo corriere dal mese 4; già orientato alla ferrovia", "proposto"),
    ("Città di Zurigo (Tiefbauamt, Stadtentwicklung)", "permessi, finestre di consegna, spazi", "proposto"),
    ("CST", "dati, concetto di esercizio, accompagnamento", "proposto"),
    ("ewz", "ricarica dei camion elettrici all'hub", "proposto"),
]


def microhub_pilota(p: dict) -> pd.DataFrame:
    kreis = {int(k) for k in str(p["P03"]).split(";")}
    dest = pd.read_csv(ROOT / "data" / "destinazioni.csv")
    mh = dest[dest.tipo == "micro-hub"]
    return mh[mh.kreis.astype(float).astype(int).isin(kreis)]


def pilota(p: dict) -> dict:
    """Costo del Minimum Viable Pilot: hub urbano, micro-hub dei Kreis P03, navetta su strada al posto della funicolare.

    Costo netto = catena hub + navetta + costi fissi − camion diretti che il pilota sostituisce.
    """
    mh = microhub_pilota(p)
    quota = float(mh.quota_popolazione.sum())
    fasi = []
    for nome, corrieri, giorni in [("Solo Posta", 1, p["P02a"]), ("Posta + secondo corriere", 2, p["P02b"])]:
        q = {**p, "L04": "urbano", "D11e": corrieri}
        b = cm._base(q)
        eup = b["rc_giorno"] * q["D11b"] * quota / cm.RC_PER_EUP
        drop = eup / len(mh)
        # navetta su strada al posto della funicolare: semirimorchi interi al giorno, anche se non pieni
        pieno = q["D07d"] * q["D06c"] / cm.RC_PER_EUP
        viaggi = math.ceil(eup / pieno - 1e-9)
        navetta = cm.camion_diretto_A(q, False)["costo_eup"] * pieno * viaggi / eup
        mov = cm.movimentazione_eup(q, False)
        lm = cm.ultimo_miglio_B(q, False, eup_fermata=drop)["costo_eup"]
        strada = cm.camion_diretto_B_corrieri(q, False)["costo_eup"]
        fasi.append(dict(fase=nome, corrieri=corrieri, giorni=giorni, eup_giorno=eup, eup_fermata=drop,
                         navetta=navetta, viaggi_navetta=viaggi, movimentazione=mov, ultimo_miglio=lm,
                         variabile_hub=mov + lm, catena_eup=navetta + mov + lm,
                         strada_eup=strada, margine_B=strada - mov - lm))
    mesi = p["P01"]
    fissi = dict(avvio=p["P04"], progetto=p["P05"], spazio=p["P06"] * p["C17"] * mesi / 12,
                 personale=p["P07"] * p["C20"] * p["H08"] * 1900 * mesi / 12)
    eup_tot = sum(f["eup_giorno"] * f["giorni"] for f in fasi)
    catena = sum(f["catena_eup"] * f["eup_giorno"] * f["giorni"] for f in fasi)
    evitato = sum(f["strada_eup"] * f["eup_giorno"] * f["giorni"] for f in fasi)
    totale_fissi = sum(fissi.values())
    return dict(microhub=list(mh.id), nomi=list(mh.nome), quota_popolazione=quota, fasi=fasi, fissi=fissi,
                fisso_eup=totale_fissi / eup_tot,
                eup_totali=eup_tot, costo_catena=catena, costo_evitato=evitato, costo_fisso=totale_fissi,
                costo_netto=catena + totale_fissi - evitato, costo_lordo=catena + totale_fissi)
