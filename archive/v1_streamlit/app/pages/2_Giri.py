"""Giri reali dell'ultimo miglio (segmento B): VRPTW con OR-Tools su distanze stradali OSRM."""
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import pydeck as pdk
import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from cst import cost_model as cm  # noqa: E402
from cst import routing as rt  # noqa: E402
from cst.params import parametri  # noqa: E402

# palette validata (tema scuro della mappa): un colore per mezzo, in ordine fisso
COLORI = ["#338ced", "#e76624", "#00a888", "#d28e05", "#9887ef", "#e24d8b", "#0aac23", "#eb6263"]
rgb = lambda h: [int(h[i:i + 2], 16) for i in (1, 3, 5)]  # noqa: E731

st.set_page_config(page_title="Giri", layout="wide")
st.title("Giri dell'ultimo miglio verso i micro-hub")
st.caption("VRPTW eterogeneo con OR-Tools: camion 18 t elettrico, furgone elettrico, bici cargo; finestra di consegna "
           "04:00–08:00; distanze stradali reali (OSRM). Il segmento A (depositi) sono navette piene a 1 fermata.")

P0 = parametri()
s = st.sidebar
s.header("Scenario")
p = dict(P0)
p["L04"] = s.radio("Posizione hub (D3)", ["bordo città", "urbano"], horizontal=True)
p["D11e"] = s.slider("Corrieri aderenti (D11e)", 1, 4, int(P0["D11e"]))
p["D11b"] = s.slider("Quota volume verso micro-hub (D11b)", 0.10, 0.40, float(P0["D11b"]), 0.05)
p["D08b"] = s.slider("Pacchi per roll container (D08b)", 30, 80, int(P0["D08b"]))
p["R05"] = s.slider("Camion elettrici disponibili (R05)", 1, 8, int(P0["R05"]))
p["R06"] = s.slider("Furgoni elettrici disponibili (R06)", 0, 16, int(P0["R06"]))
supp = s.toggle("Con supplementi", value=False)
secondi = s.slider("Tempo di calcolo, s", 1, 15, int(P0["R04"]))


@st.cache_data(show_spinner="Calcolo dei giri…")
def giri(chiave: tuple, supp: bool, secondi: int):
    return rt.risolvi(dict(chiave), supplementi=supp, secondi=secondi)


sol = giri(tuple(sorted((k, v) for k, v in p.items() if isinstance(v, (int, float, str)))), supp, secondi)
an = cm.ultimo_miglio_B(p, supp)
r_vrp, r_an = cm.calcola(p, supp, costo_lm_B=sol["costo_eup"]), cm.calcola(p, supp)

c = st.columns(5)
c[0].metric("Ultimo miglio", f"{sol['costo_eup']:.1f}", f"{sol['costo_eup'] - an['costo_eup']:+.1f} vs stima",
            delta_color="inverse")
c[1].metric("Margine B", f"{r_vrp['B']['margine']:.1f}")
c[2].metric("Margine pesato", f"{r_vrp['margine_pesato']:.1f}")
c[3].metric("Giri / km", f"{len(sol['giri'])} / {sol['km']:.0f}")
c[4].metric("Mezzi usati", sum(sol["mezzi_usati"].values()),
            help=", ".join(f"{n} {t}" for t, n in sol["mezzi_usati"].items()))
st.caption(f"Valori in CHF per EUP. Distanze: {sol['rete']['fonte_distanze']}. "
           f"Stima analitica dell'ultimo miglio: {an['costo_eup']:.1f} ({an['veicolo']}). "
           f"Margine pesato con la stima analitica: {r_an['margine_pesato']:.1f}.")
if sol["non_servite"]:
    st.error(f"Consegne non servite nella finestra: {', '.join(sol['non_servite'])}. Aggiungere mezzi.")

# ---------------------------------------------------------------- mappa
rete = sol["rete"]
mezzi = sorted({(g["tipo"], g["mezzo"]) for g in sol["giri"]})
colore_mezzo = {m: COLORI[i % len(COLORI)] for i, m in enumerate(mezzi)}
percorsi = []
for g in sol["giri"]:
    path = [[rete["xy"][k][1], rete["xy"][k][0]] for k in g["sequenza"]]
    percorsi.append(dict(path=path, colore=rgb(colore_mezzo[(g["tipo"], g["mezzo"])]),
                         etichetta=f"{g['tipo']} {g['mezzo']}, viaggio {g['viaggio']}: {', '.join(g['fermate'])}"))
punti = pd.DataFrame(dict(lon=[xy[1] for xy in rete["xy"]], lat=[xy[0] for xy in rete["xy"]], id=rete["ids"],
                          nome=rete["nomi"], rc=rete["domanda_rc"]))
punti["raggio"] = 60 + punti.rc * 25
punti["etichetta"] = punti.apply(lambda x: f"{x.id}: {x.nome}, {x.rc:.1f} roll container al giorno", axis=1)
punti.loc[0, ["raggio", "etichetta"]] = [220, f"{rete['ids'][0]}: hub di distribuzione"]
punti["colore"] = [[255, 255, 255]] + [[200, 200, 200]] * (len(punti) - 1)

st.pydeck_chart(pdk.Deck(
    map_style=None,
    initial_view_state=pdk.ViewState(latitude=47.385, longitude=8.53, zoom=11.3),
    layers=[
        pdk.Layer("PathLayer", percorsi, get_path="path", get_color="colore", width_min_pixels=3, pickable=True),
        pdk.Layer("ScatterplotLayer", punti, get_position=["lon", "lat"], get_radius="raggio", get_fill_color="colore",
                  stroked=True, get_line_color=[25, 25, 25], line_width_min_pixels=2, pickable=True),
    ],
    tooltip={"text": "{etichetta}"},
), height=520)
st.caption("Linee: un colore per mezzo (i viaggi successivi dello stesso mezzo hanno lo stesso colore); tratti dritti tra "
           "le fermate, le distanze di costo sono quelle stradali. Cerchi: micro-hub, grandezza = roll container al giorno.")

# ---------------------------------------------------------------- orari
fig = go.Figure()
hhmm = lambda m: f"{int(m) // 60:02d}:{int(m) % 60:02d}"  # noqa: E731
for g in sol["giri"]:
    m = (g["tipo"], g["mezzo"])
    fig.add_bar(y=[f"{g['tipo']} {g['mezzo']}"], x=[g["ritorno"] - g["partenza"]], base=[g["partenza"]], orientation="h",
                marker_color=colore_mezzo[m], marker_line_color="#191919", marker_line_width=2, showlegend=False,
                text=f"viaggio {g['viaggio']}", textposition="inside",
                hovertemplate=f"{g['tipo']} {g['mezzo']}, viaggio {g['viaggio']}<br>{hhmm(g['partenza'])}–{hhmm(g['ritorno'])}"
                              f"<br>{', '.join(g['fermate'])}<br>{g['rc']:.1f} roll container, {g['km']:.1f} km<extra></extra>")
t0, t1 = rt._finestra_min(p["D10c"])
fig.add_vrect(x0=t0, x1=t1, fillcolor="#9c9c9c", opacity=0.12, line_width=0)
ticks = list(range(t0 - 60, t1 + 121, 60))
fig.update_layout(barmode="overlay", height=90 + 40 * len(mezzi), margin=dict(t=10, b=10),
                  xaxis=dict(tickvals=ticks, ticktext=[hhmm(t) for t in ticks], title="ora"))
st.subheader("Orari dei viaggi")
st.plotly_chart(fig, width="stretch")
st.caption("Fascia grigia: finestra di consegna ai micro-hub. Un viaggio può rientrare all'hub dopo le 08:00, "
           "ma tutte le consegne avvengono dentro la finestra.")

st.subheader("Dettaglio dei giri")
tab = pd.DataFrame([{"Mezzo": f"{g['tipo']} {g['mezzo']}", "Viaggio": g["viaggio"], "Partenza": hhmm(g["partenza"]),
                     "Rientro": hhmm(g["ritorno"]), "Fermate": " → ".join(g["fermate"]), "Roll container": round(g["rc"], 1),
                     "EUP": round(g["eup"], 1), "km": round(g["km"], 1), "Costo CHF": round(g["costo"], 0),
                     "CHF per EUP": round(g["costo"] / g["eup"], 1)} for g in sol["giri"]])
st.dataframe(tab, hide_index=True, width="stretch")
