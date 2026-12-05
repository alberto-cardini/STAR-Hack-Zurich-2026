"""Business: beneficio pubblico, disponibilità a pagare, ricavi aggiuntivi e pilota."""
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from cst import business as bz  # noqa: E402
from cst.params import intervalli, parametri  # noqa: E402

# palette validata (chiaro): camion diretti = arancio, catena hub = blu; grigio neutro per i totali
STRADA, HUB, NEUTRO = "#f47230", "#257de0", "#9c9c9c"

st.set_page_config(page_title="Business", layout="wide")
st.title("Business: chi paga, quanto vale e come lo proviamo")
st.caption("Beneficio pubblico in numeri per la città, matrice della disponibilità a pagare, ricavi aggiuntivi in CHF per EUP "
           "e Minimum Viable Pilot. Stessi parametri del modello dei costi (data/ipotesi.csv).")

P0, IV = parametri(), intervalli()
s = st.sidebar
s.header("Scenario")
p = dict(P0)
p["L04"] = s.radio("Posizione hub (D3)", ["bordo città", "urbano"], horizontal=True)
p["D11e"] = s.slider("Corrieri aderenti (D11e)", 1, 4, int(P0["D11e"]))
p["D11b"] = s.slider("Quota volume verso micro-hub (D11b)", 0.10, 0.40, float(P0["D11b"]), 0.05)
s.header("Ricavi e premi")
p["B01"] = s.slider("Quota di resi (B01)", 0.0, 0.20, float(P0["B01"]), 0.01)
p["B04"] = s.slider("Quota incassata per i roll container vuoti (B04)", 0.0, 1.0, float(P0["B04"]), 0.05)
p["B07"] = s.slider("Fermate che pagano la finestra garantita (B07)", 0.0, 0.5, float(P0["B07"]), 0.05)
p["B08"] = s.slider("Premio emissioni zero, CHF per pacco (B08)", 0.0, 0.40, float(P0["B08"]), 0.05)
p["B09"] = s.slider("Pacchi con premio emissioni zero (B09)", 0.0, 0.5, float(P0["B09"]), 0.05)
p["B10"] = s.slider("Contratto con la città, CHF all'anno (B10)", 0, 300_000, int(P0["B10"]), 25_000)

tab1, tab2, tab3, tab4 = st.tabs(["Beneficio pubblico", "Disponibilità a pagare", "Ricavi aggiuntivi", "Pilota"])

# ---------------------------------------------------------------- beneficio pubblico
with tab1:
    b = bz.beneficio_pubblico(p, IV)
    g, c = b["giorno"], b["co2_t_anno"]
    m = st.columns(4)
    m[0].metric("CO₂ evitata, t all'anno", f"{c['medio']:,.0f}".replace(",", "'"),
                help=f"Intervallo {c['min']:,.0f}–{c['max']:,.0f} t con i fattori E01–E05. Funicolare esclusa (nessun dato di energia).")
    m[1].metric("Km di camion diesel evitati al giorno", f"{g['km_diesel_evitati']:,.0f}".replace(",", "'"))
    m[2].metric("Semirimorchi 40 t fuori dalla città", f"{g['semirimorchi_in_citta_evitati']:.0f} al giorno")
    m[3].metric("Km in città al giorno", f"{g['km_citta_hub']:.0f}", f"{g['km_citta_hub'] - g['km_citta_strada']:+.0f} vs camion diretti",
                delta_color="inverse")
    st.caption(f"Di cui **in città {b['co2_citta_t_anno']:,.0f} t** e sulla tratta principale {b['co2_tratta_principale_t_anno']:,.0f} t "
               f"(lorde: la funicolare conta zero). Il risparmio della tratta principale resta finché la funicolare consuma meno di "
               f"{b['funicolare_kwh_pareggio']:.1f} kWh per container-km (un camion 18 t elettrico ne usa circa 0,1 per EUP-km); "
               "la costruzione del tunnel è esclusa. I fattori di emissione sono nostre stime da confermare con mobitool v3.1."
               .replace(",", "'"))

    # tre misure diverse: tre piccoli grafici, ognuno col proprio asse
    misure = [
        ("Viaggi pesanti al giorno", lambda rr: sum(x["viaggi"] for x in rr if "camion" in x["veicolo"] or "semirimorchio" in x["veicolo"]), "{:.0f}"),
        ("Km in città al giorno", lambda rr: sum(x["km_citta"] for x in rr), "{:.0f}"),
        ("Km su strada al giorno", lambda rr: sum(x["km"] for x in rr), "{:,.0f}"),
        ("CO₂ su strada, t all'anno", None, "{:,.0f}"),
    ]
    cols = st.columns(len(misure))
    for col, (titolo, fn, fmt) in zip(cols, misure):
        if fn is None:
            y = [b["co2_strada_t_anno"], b["co2_hub_t_anno"]]
        else:
            y = [fn(b["strada"]), fn(b["hub"])]
        fig = go.Figure(go.Bar(x=["Camion diretti", "Catena hub"], y=y, marker_color=[STRADA, HUB],
                               marker_line_color="white", marker_line_width=2,
                               text=[fmt.format(v).replace(",", "'") for v in y], textposition="outside"))
        fig.update_layout(title=dict(text=titolo, font=dict(size=13)), height=260, margin=dict(t=40, b=10, l=10, r=10),
                          yaxis=dict(visible=False, range=[0, max(y) * 1.25]), showlegend=False)
        col.plotly_chart(fig, width="stretch")

    if g["viaggi_pesanti_hub"] > g["viaggi_pesanti_strada"]:
        st.warning(f"Onestà sui numeri: la catena hub fa **più viaggi pesanti** in città ({g['viaggi_pesanti_hub']:.0f} contro "
                   f"{g['viaggi_pesanti_strada']:.0f} al giorno), perché un camion 18 t elettrico porta meno di un semirimorchio 40 t. "
                   "Sono però elettrici, silenziosi e senza i 65 km di autostrada. Il messaggio giusto è *meno diesel e meno km*, "
                   "non *meno camion*.")
    tab = pd.DataFrame([dict(Catena=cat, Tratto=r["tratto"], Mezzo=r["veicolo"], **{"Viaggi al giorno": round(r["viaggi"], 1),
                        "Km al giorno": round(r["km"]), "Di cui in città": round(r["km_citta"])})
                        for cat, righe in [("Camion diretti", b["strada"]), ("Catena hub", b["hub"])] for r in righe])
    st.dataframe(tab, hide_index=True, width="stretch")

# ---------------------------------------------------------------- disponibilità a pagare
with tab2:
    st.markdown("Chi **paga** (i mittenti del trasporto: corrieri e, attraverso loro, l'e-commerce) e chi **beneficia** "
                "(riceventi e città). Livelli: alta, media, bassa, nessuna.")
    matrice = pd.DataFrame([{"Segmento": r["segmento"], "Ruolo": r["ruolo"], **dict(zip(bz.FATTORI, r["livelli"])),
                             "Perché": r["nota"]} for r in bz.MATRICE_WTP])
    colori = {"alta": "background-color: rgba(37,125,224,.35)", "media": "background-color: rgba(37,125,224,.18)",
              "bassa": "background-color: rgba(156,156,156,.15)", "nessuna": ""}
    st.dataframe(matrice.style.map(lambda v: colori.get(v, ""), subset=bz.FATTORI), hide_index=True, width="stretch",
                 height=260)
    r = bz.ricavi_aggiuntivi(p)
    st.markdown("**Premi quantificati** (solo dove la catena hub fa meglio del camion diretto):")
    st.dataframe(pd.DataFrame([{"Premio": v["voce"], "Chi paga": v["chi"], "CHF per EUP": round(v["chf_eup"], 2),
                                "Calcolo": v["come"]} for v in r["premi"]]), hide_index=True, width="stretch")
    st.caption("Il prezzo di listino della finestra di 2 ore (50 CHF per spedizione, Data Pack) vale per una fermata dell'hub "
               "a un micro-hub. Il camion diretto può consegnare entro le 08:00 anche lui: il valore dell'hub è **una consegna "
               "unica per tutti i corrieri** nella stessa finestra.")

# ---------------------------------------------------------------- ricavi aggiuntivi
with tab3:
    r = bz.ricavi_aggiuntivi(p)
    m = st.columns(4)
    m[0].metric("Costo massimo funicolare, costo pieno", f"{r['margine_pesato']:.1f}")
    m[1].metric("Con i ricavi aggiuntivi", f"{r['margine_con_ricavi']:.1f}", f"{r['ricavi_eup']:+.1f}")
    m[2].metric("Con ricavi e premi", f"{r['margine_con_premi']:.1f}", f"{r['premi_eup']:+.1f}")
    m[3].metric("Ricavi e premi all'anno", f"{r['ricavi_anno'] / 1000:,.0f}k CHF".replace(",", "'"))
    st.caption("CHF per EUP spedito in andata, margine pesato su depositi e micro-hub. Il titolo resta il costo pieno (D5); "
               "ricavi e premi sono una riga separata.")
    voci = [v for v in r["voci"] if v["sommata"] and v["chf_eup"]] + r["premi"]
    fig = go.Figure(go.Waterfall(
        x=["Costo pieno"] + [v["voce"] for v in voci] + ["Con ricavi e premi"],
        y=[r["margine_pesato"]] + [v["chf_eup"] for v in voci] + [0],
        measure=["absolute"] + ["relative"] * len(voci) + ["total"],
        increasing=dict(marker=dict(color=HUB)), decreasing=dict(marker=dict(color=STRADA)),
        totals=dict(marker=dict(color=NEUTRO)), connector=dict(line=dict(color=NEUTRO, width=1)),
        text=[f"{r['margine_pesato']:.1f}"] + [f"{v['chf_eup']:+.2f}" for v in voci] + [f"{r['margine_con_premi']:.1f}"],
        textposition="outside"))
    fig.add_hline(y=0, line_color=NEUTRO, line_width=1)
    fig.update_layout(height=420, margin=dict(t=20, b=10), yaxis=dict(title="CHF per EUP"), showlegend=False)
    st.plotly_chart(fig, width="stretch")
    st.dataframe(pd.DataFrame([{"Voce": v["voce"], "Chi paga": v["chi"], "CHF per EUP": round(v["chf_eup"], 2),
                                "Nel totale": "sì" if v.get("sommata", True) else "no", "Calcolo": v["come"]}
                               for v in r["voci"] + r["premi"]]), hide_index=True, width="stretch")
    st.info(f"**Non sommato:** il modello assume che la flotta lavori anche di giorno (L06 = 2.000 h). Se i camion lavorassero "
            f"solo di notte il margine scenderebbe di {-r['rischio_flotta_notturna']:.1f} CHF per EUP. I contratti diurni "
            "(ricambi, fiori, servizi comunali con la flotta ferma dalle 9) servono a coprire questo rischio, non a creare margine nuovo.")

# ---------------------------------------------------------------- pilota
with tab4:
    pl = bz.pilota(p)
    st.markdown(f"**Dove:** hub urbano a Zürich-West, micro-hub dei Kreis {P0['P03'].replace(';', ', ')}: "
                f"{', '.join(pl['nomi'])} ({pl['quota_popolazione']:.0%} della popolazione). "
                f"**Quanto:** {P0['P01']:.0f} mesi. 1 di avvio, 2 con la sola Posta, 3 con un secondo corriere. "
                "**Senza funicolare:** il primo tratto CST è sospeso, quindi un semirimorchio porta la merce all'hub "
                "e il pilota misura ultimo miglio e bundling.")
    m = st.columns(4)
    m[0].metric("Costo netto del pilota", f"{pl['costo_netto'] / 1000:,.0f}k CHF", help="Catena hub + navetta + costi fissi − camion diretti sostituiti")
    m[1].metric("Costo lordo", f"{pl['costo_lordo'] / 1000:,.0f}k CHF")
    m[2].metric("EUP nel pilota", f"{pl['eup_totali']:,.0f}".replace(",", "'"))
    m[3].metric("Costo variabile hub", f"{pl['fasi'][-1]['variabile_hub']:.1f} CHF/EUP",
                f"{pl['fasi'][-1]['variabile_hub'] - pl['fasi'][0]['variabile_hub']:+.1f} col 2° corriere", delta_color="inverse",
                help="Movimentazione + ultimo miglio, senza tratta principale né costi fissi del pilota")
    fasi = pd.DataFrame([{"Fase": f["fase"], "Giorni": int(f["giorni"]), "EUP al giorno": round(f["eup_giorno"], 1),
                          "EUP per fermata": round(f["eup_fermata"], 1), "Navetta": round(f["navetta"], 1),
                          "Movimentazione": round(f["movimentazione"], 1), "Ultimo miglio": round(f["ultimo_miglio"], 1),
                          "Variabile hub": round(f["variabile_hub"], 1), "Catena hub": round(f["catena_eup"], 1),
                          "Camion diretto": round(f["strada_eup"], 1)}
                         for f in pl["fasi"]])
    st.markdown("**Costi per EUP** (CHF)")
    st.dataframe(fasi, hide_index=True, width="stretch")
    st.markdown("**Costi fissi** (CHF): " + ", ".join(f"{k} {v:,.0f}".replace(",", "'") for k, v in pl["fissi"].items())
                + f", cioè {pl['fisso_eup']:.0f} CHF per EUP del pilota.")
    st.caption("La navetta è un semirimorchio al giorno da Härkingen, non pieno: è il prezzo del pilota senza funicolare. "
               "Il pilota non deve essere competitivo, deve misurare i parametri che decidono la scala.")
    c1, c2 = st.columns([3, 2])
    c1.markdown("**KPI e criteri di successo**")
    c1.dataframe(pd.DataFrame(bz.KPI_PILOTA, columns=["KPI", "Unità", "Obiettivo", "Perché"]), hide_index=True, width="stretch")
    c2.markdown("**Partner**")
    c2.dataframe(pd.DataFrame(bz.PARTNER_PILOTA, columns=["Partner", "Ruolo", "Stato"]), hide_index=True, width="stretch")
    st.success("**Go per la scala** se, con 2 corrieri: costo variabile della catena hub ≤ 35 CHF per EUP, costo attuale del "
               "secondo corriere ≥ 45, consegne puntuali ≥ 98%, ≤ 1 min per roll container e lettera d'intenti di un terzo corriere.")
