"""Modello dei costi live: la giuria muove un cursore e vede il costo per EUP cambiare subito."""
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from cst import cost_model as cm  # noqa: E402
from cst.params import carica_registro, intervalli, parametri  # noqa: E402

CAMION, HUB = "#257de0", "#f47230"  # slot 1 e 2 della palette validata
st.set_page_config(page_title="Modello dei costi", layout="wide")
st.title("Modello dei costi per EUP")
st.caption("Valori in CHF per EUP. Margine funicolare = costo massimo per EUP che la funicolare può avere perché la catena hub "
           "resti competitiva con il camion diretto. Tutti i valori di partenza vengono da data/ipotesi.csv.")

P0, IV = parametri(), intervalli()
nomi = carica_registro().set_index("id")["parametro"].to_dict()

# ---------------------------------------------------------------- cursori
s = st.sidebar
s.header("Ipotesi")
p = dict(P0)
p["L04"] = s.radio("Posizione hub (D3)", ["bordo città", "urbano"], horizontal=True)
p["D11e"] = s.slider("Corrieri aderenti (D11e)", 1, 4, int(P0["D11e"]))
p["D11b"] = s.slider("Quota volume verso micro-hub (D11b)", 0.05, 0.95, float(P0["D11b"]), 0.05)
p["D11"] = s.slider("Pacchi Posta al giorno (D11)", 5000, 80000, int(P0["D11"]), 1000)
p["D08b"] = s.slider("Pacchi per roll container (D08b)", 30, 80, int(P0["D08b"]))
p["H01"] = s.slider("Movimentazione, CHF per EUP e movimento (H01)", 3.25, 7.30, float(P0["H01"]), 0.05)
p["H04"] = 1.0 if s.checkbox("Movimento extra al consolidamento (H04)", value=bool(P0["H04"])) else 0.0
p["H06"] = 1.0 if s.checkbox("Movimento di carico ultimo miglio (H06)", value=bool(P0["H06"])) else 0.0
p["D06c"] = s.slider("Riempimento dei mezzi (D06c)", 0.70, 1.00, float(P0["D06c"]), 0.05)
p["D04"] = s.slider("Distanza consolidamento → città, km (D4)", 50, 80, int(P0["D04"]))
p["D09e"] = s.slider("Carico o scarico per roll container, min (D09e)", 0.5, 2.0, float(P0["D09e"]), 0.05)
p["H08"] = s.slider("Indice salariale (H08)", 0.8, 1.2, float(P0["H08"]), 0.05)
p["L03"] = s.slider("Distanza tra micro-hub, km (L03)", 0.5, 5.0, float(P0["L03"]), 0.1)
fissa = s.checkbox("Imposta EUP per fermata nel segmento B")
eup_B = s.slider("EUP per fermata, B (camion e hub)", 0.5, 12.0, 4.0, 0.5, disabled=not fissa)
eup_B = eup_B if fissa else None
p["L06"] = s.slider("Ore annue flotta ultimo miglio (L06)", 1200, 2000, int(P0["L06"]), 100)
p["C08"] = s.slider("Supplemento traffico (C08)", 0.0, 0.25, float(P0["C08"]), 0.01)

viste = {"Costo pieno": cm.calcola(p, False, eup_B), "Con supplementi": cm.calcola(p, True, eup_B)}

# ---------------------------------------------------------------- risultato principale
cols = st.columns(2)
for col, (nome, r) in zip(cols, viste.items()):
    with col:
        st.subheader(nome)
        a, b, c = st.columns(3)
        a.metric("Pesato", f"{r['margine_pesato']:.1f}")
        b.metric("A, depositi", f"{r['A']['margine']:.1f}")
        c.metric("B, micro-hub", f"{r['B']['margine']:.1f}")
        fig = go.Figure()
        for serie, colore, chiave in [("Camion diretto", CAMION, "camion"), ("Catena hub (senza funicolare)", HUB, "hub")]:
            y = [r[seg][chiave]["costo_eup"] for seg in "AB"]
            fig.add_bar(name=serie, x=["A, depositi", "B, micro-hub"], y=y, marker_color=colore,
                        text=[f"{v:.1f}" for v in y], textposition="outside",
                        hovertemplate="%{x}<br>" + serie + ": %{y:.1f} CHF/EUP<extra></extra>")
        fig.update_layout(barmode="group", bargap=0.35, bargroupgap=0.08, height=320, margin=dict(t=10, b=10),
                          yaxis_title="CHF per EUP", legend=dict(orientation="h", y=-0.2))
        st.plotly_chart(fig, width="stretch")

r = viste["Costo pieno"]
righe = []
for seg, nome in [("A", "A, depositi"), ("B", "B, micro-hub")]:
    h, c = r[seg]["hub"], r[seg]["camion"]
    righe.append({"Segmento": nome, "Camion diretto": c["costo_eup"], "Movimentazione": h["movimentazione"],
                  "Spazio hub": h["spazio_hub"], "Ultimo miglio": h["ultimo_miglio"], "Mezzo ultimo miglio": h["veicolo"],
                  "Catena hub": h["costo_eup"], "Margine": r[seg]["margine"],
                  "Tempo camion (min)": c["lead_min"], "Tempo hub (min)": h["lead_min"]})
st.markdown("**Dettaglio, costo pieno (CHF per EUP)**")
st.dataframe(pd.DataFrame(righe).round(1), hide_index=True, width="stretch")
v = r["volumi"]
st.caption(f"Volume all'hub: {v['pacchi_giorno']:,.0f} pacchi = {v['rc_giorno']:,.0f} roll container = "
           f"{v['eup_giorno']:,.0f} EUP al giorno. Fermata dell'hub ai micro-hub: {r['B']['eup_fermata_hub']:.1f} EUP "
           f"(il camion diretto porta solo i pacchi del proprio corriere). Funicolare: {v['funicolare_min']:.0f} min.")

# ---------------------------------------------------------------- break-even e bundling
def linea(x, y, titolo, xlab, nome):
    fig = go.Figure(go.Scatter(x=x, y=y, mode="lines+markers", name=nome, line=dict(color=CAMION, width=2),
                               marker=dict(size=8), hovertemplate=xlab + ": %{x}<br>Margine: %{y:.1f} CHF/EUP<extra></extra>"))
    fig.add_hline(y=0, line_color="#666666", line_width=1)
    fig.update_layout(title=titolo, height=300, margin=dict(t=40, b=10), xaxis_title=xlab, yaxis_title="CHF per EUP")
    return fig


st.header("Break-even e bundling (costo pieno)")


def con_break_even(col, x, y, titolo, xlab, chiave_be=None, fmt="{:.1f}"):
    with col:
        st.plotly_chart(linea(x, y, titolo, xlab, titolo), width="stretch")
        cambi = [i for i in range(1, len(y)) if (y[i - 1] < 0) != (y[i] < 0)]
        if cambi:
            i = cambi[0]
            x0 = x[i - 1] + (x[i] - x[i - 1]) * (0 - y[i - 1]) / (y[i] - y[i - 1])
            st.caption("Break-even a " + fmt.format(x0) + ".")
        else:
            st.caption("Nessun break-even nell'intervallo: il margine resta " + ("positivo." if y[0] > 0 else "negativo."))


r1 = st.columns(3)
xs = [i / 2 for i in range(1, 25)]
con_break_even(r1[0], xs, cm.curva_eup_fermata(p, xs), "B: pallet per fermata", "EUP per fermata")
ls = [i / 2 for i in range(1, 13)]
con_break_even(r1[1], ls, cm.curva(p, "L03", ls), "Pesato: distanza tra fermate", "km tra micro-hub", fmt="{:.1f} km")
vs = [2000, 5000, 10000, 20000, 31000, 50000, 80000, 120000]
con_break_even(r1[2], vs, cm.curva(p, "D11", vs), "Pesato: volume giornaliero", "pacchi Posta al giorno", fmt="{:,.0f} pacchi")
r2 = st.columns(2)
qs = [i / 20 for i in range(1, 20)]
con_break_even(r2[0], qs, cm.curva(p, "D11b", qs), "Pesato: quota verso micro-hub", "quota verso micro-hub", fmt="{:.0%}")
ns = [1, 2, 3, 4]
con_break_even(r2[1], ns, cm.curva(p, "D11e", ns), "Bundling: pesato per corrieri aderenti", "corrieri", fmt="{:.1f} corrieri")
st.caption("Oltre il 40% di quota micro-hub ogni micro-hub riceve circa 8 EUP al giorno o più: non è più una fermata piccola. "
           "Leggere quel tratto della curva con cautela.")

# ---------------------------------------------------------------- sensibilità
st.header("Sensibilità del margine pesato (costo pieno)")
base, tor = cm.sensibilita(p, IV)
tor = tor[:12][::-1]
fig = go.Figure()
etichette = [f"{nomi.get(k, k)} ({k})" for k, *_ in tor]
fig.add_bar(y=etichette, x=[a - base for _, _, _, a, _ in tor], base=base, orientation="h", name="parametro al minimo",
            marker_color=CAMION, customdata=[[lo, a] for _, lo, _, a, _ in tor],
            hovertemplate="%{y}<br>al minimo (%{customdata[0]}): %{customdata[1]:.1f}<extra></extra>")
fig.add_bar(y=etichette, x=[b - base for *_, b in tor], base=base, orientation="h", name="parametro al massimo",
            marker_color=HUB, customdata=[[hi, b] for _, _, hi, _, b in tor],
            hovertemplate="%{y}<br>al massimo (%{customdata[0]}): %{customdata[1]:.1f}<extra></extra>")
fig.add_vline(x=base, line_color="#666666", line_width=1)
fig.update_layout(barmode="overlay", height=480, margin=dict(t=10, b=10), xaxis_title="Margine pesato, CHF per EUP",
                  legend=dict(orientation="h", y=-0.15))
st.plotly_chart(fig, width="stretch")
st.caption(f"Linea grigia: caso attuale ({base:.1f} CHF/EUP). Ogni barra mostra il margine con il parametro "
           "al minimo e al massimo del suo intervallo nel registro.")
