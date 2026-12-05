"""Digital twin della notte all'hub: simulazione SimPy degli scenari e riproduzione animata su mappa."""
import json
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from cst import routing as rt  # noqa: E402
from cst import simulation as sm  # noqa: E402
from cst.params import parametri  # noqa: E402

# palette validata: giornata normale = blu, scenario = arancio (grafici chiari); mappa scura con gli step scuri
NORMALE, SCENARIO = "#257de0", "#f47230"
# blu e arancio della mappa sono riservati allo stato dei micro-hub (in orario / in ritardo); i camion usano gli altri step
MAPPA = ["#9887ef", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#eb6263"]
rgb = lambda h: [int(h[i:i + 2], 16) for i in (1, 3, 5)]  # noqa: E731

st.set_page_config(page_title="Digital twin", layout="wide")
st.title("Digital twin: una notte all'hub di distribuzione")
st.caption("Simulazione a eventi (SimPy) dalle 22:00 alle 10:00: arrivi della funicolare, scarico, carico dei mezzi, "
           "giri di OR-Tools verso i micro-hub e navette verso i depositi. Il piano dei giri è fatto la sera prima: "
           "guasti e traffico non li conosce, il picco di domanda sì.")

P0 = parametri()
s = st.sidebar
s.header("Scenario")
PRESET = {
    "Giornata normale": sm.Scenario(),
    "Guasto della funicolare (1 h dalle 02:00)": sm.Scenario(guasto_inizio="02:00", guasto_durata=60),
    "Guasto lungo della funicolare (2 h dalle 03:30)": sm.Scenario(guasto_inizio="03:30", guasto_durata=120),
    "Picco di domanda (+40%, Black Friday)": sm.Scenario(picco=0.4),
    "Un addetto assente": sm.Scenario(addetti_assenti=1),
    "Traffico lento (-30% velocità)": sm.Scenario(traffico=0.3),
}
scelta = s.selectbox("Scenario di partenza", list(PRESET))
base_sc = PRESET[scelta]
with s.expander("Modifica lo scenario", expanded=scelta != "Giornata normale"):
    guasto = st.toggle("Guasto della funicolare", value=base_sc.guasto_durata > 0)
    g_inizio = st.select_slider("Inizio del guasto", [f"{h:02d}:{m:02d}" for h in [22, 23, 0, 1, 2, 3, 4] for m in (0, 30)],
                                value=base_sc.guasto_inizio or "02:00", disabled=not guasto)
    g_durata = st.slider("Durata del guasto, min", 15, 240, int(base_sc.guasto_durata or 60), 15, disabled=not guasto)
    picco = st.slider("Picco di domanda, %", 0, 80, int(base_sc.picco * 100), 10)
    assenti = st.slider("Addetti assenti", 0, 3, base_sc.addetti_assenti)
    traffico = st.slider("Rallentamento del traffico, %", 0, 50, int(base_sc.traffico * 100), 5)
modificato = scelta == "Giornata normale" and (guasto or picco or assenti or traffico)
sc = sm.Scenario("Scenario modificato" if modificato else scelta,
                 guasto_inizio=g_inizio if guasto else None, guasto_durata=g_durata if guasto else 0,
                 picco=picco / 100, addetti_assenti=assenti, traffico=traffico / 100)

s.header("Risorse dell'hub")
p = dict(P0)
p["H09"] = s.slider("Addetti nel turno di notte (H09)", 2, 8, int(P0["H09"]))
p["R09"] = s.slider("Navette verso i depositi (R09)", 5, 30, int(P0["R09"]))
p["R05"] = s.slider("Camion elettrici per i micro-hub (R05)", 3, 6, int(P0["R05"]))
p["L04"] = s.radio("Posizione hub (D3)", ["bordo città", "urbano"], horizontal=True)
p["D11e"] = s.slider("Corrieri aderenti (D11e)", 1, 4, int(P0["D11e"]))


def chiave(d: dict) -> tuple:
    return tuple(sorted((k, v) for k, v in d.items() if isinstance(v, (int, float, str))))


@st.cache_data(show_spinner="Calcolo dei giri…")
def piano(k: tuple, picco: float):
    q = sm.Scenario(picco=picco).parametri(dict(k))
    return rt.risolvi(q, secondi=3)


SOLO_SIMULAZIONE = {"H09", "R09"}  # risorse dell'hub: non cambiano il piano dei giri, quindi niente nuovo VRP


@st.cache_data(show_spinner="Simulazione della notte…")
def simula(k: tuple, sc: sm.Scenario):
    k_piano = tuple(x for x in k if x[0] not in SOLO_SIMULAZIONE)
    return sm.simula(dict(k), sc, piano=piano(k_piano, sc.picco))


k = chiave(p)
normale = simula(k, sm.Scenario())
reale = simula(k, sc)
i0, i1 = normale["indicatori"], reale["indicatori"]

# ---------------------------------------------------------------- indicatori
c = st.columns(6)
c[0].metric("Micro-hub puntuali", f"{i1['puntuali_B']}/{i1['consegne_B_attese']}",
            f"{i1['puntuali_B'] - i0['puntuali_B']:+d} vs normale" if sc != sm.Scenario() else None)
c[1].metric("Ultima consegna B", i1["ultima_consegna_B"], help="Finestra 04:00–08:00 (D10c)")
c[2].metric("Depositi puntuali", f"{i1['quota_puntuale_A']:.0%}",
            f"{(i1['quota_puntuale_A'] - i0['quota_puntuale_A']) * 100:+.0f} pt" if sc != sm.Scenario() else None,
            help="Quota dei roll container consegnati ai depositi entro le 07:00 (D10b)")
c[3].metric("Coda massima, container", f"{i1['coda_massima']}",
            f"{i1['coda_massima'] - i0['coda_massima']:+d}" if sc != sm.Scenario() else None, delta_color="inverse")
c[4].metric("Addetti occupati", f"{i1['utilizzo_addetti']:.0%}", help="Sulle 12 ore del turno 22:00–10:00")
c[5].metric("Ultimo miglio B, CHF/EUP", f"{i1['costo_lm_B_eup']:.1f}",
            f"{i1['costo_lm_B_eup'] - i0['costo_lm_B_eup']:+.1f}" if sc != sm.Scenario() else None, delta_color="inverse")

tardive = [e for e in reale["registro"].eventi if e["tipo"] == "consegna tardiva"]
if i1["non_servite"]:
    st.error(f"Il piano dei giri non riesce a servire {', '.join(i1['non_servite'])} nella finestra: servono più camion.")
if tardive:
    st.error(f"{len(tardive)} consegne ai micro-hub dopo le 08:00: " + ", ".join(e["chi"] for e in tardive) +
             ". Leve: più addetti, più camion, sequenza della funicolare.")
elif i1["non_servite"]:
    pass
elif i1["quota_puntuale_A"] < 0.999:
    st.warning("I micro-hub sono serviti in tempo, ma non tutti i roll container arrivano ai depositi entro le 07:00. "
               "Leve: più navette o più addetti.")
else:
    st.success("Tutte le consegne avvengono dentro le finestre.")

# ---------------------------------------------------------------- mappa animata (deck.gl TripsLayer)
rete = reale["piano"]["rete"]
viaggi = reale["registro"].viaggi
mezzi = sorted({v["mezzo"] for v in viaggi if v["segmento"] == "B"})
colore = {m: rgb(MAPPA[j % len(MAPPA)]) for j, m in enumerate(mezzi)}
trips = [dict(path=[pt[:2] for pt in v["percorso"]], ts=[pt[2] for pt in v["percorso"]],
              color=colore.get(v["mezzo"], [170, 170, 170]), label=v["mezzo"]) for v in viaggi]
prima_consegna = {}
for v in viaggi:
    if v["segmento"] != "B":
        continue
    for pt in v["percorso"][1:-1]:
        pos = (round(pt[0], 6), round(pt[1], 6))
        prima_consegna.setdefault(pos, pt[2])
fine_B = sm.minuti(P0["D10c"].split("-")[1])
mh = []
for j in range(1, len(rete["ids"])):
    pos = (round(rete["xy"][j][1], 6), round(rete["xy"][j][0], 6))
    t = prima_consegna.get(pos)
    mh.append(dict(pos=list(pos), nome=f"{rete['ids'][j]}: {rete['nomi'][j]}", t=t if t is not None else 1e9,
                   tardi=bool(t is not None and t > fine_B), rc=rete["domanda_rc"][j]))
dati = dict(trips=trips, mh=mh, hub=[rete["xy"][0][1], rete["xy"][0][0]], dep=[8.48157, 47.39239],
            serie=[[x["t"], x["in_coda"], x["arrivati"], x["consegne_B"]] for x in reale["registro"].serie],
            tot_cont=reale["registro"].serie[-1]["arrivati"], n_mh=len(mh),
            guasto=[sm.minuti(sc.guasto_inizio), sm.minuti(sc.guasto_inizio) + sc.guasto_durata] if sc.guasto_durata else None,
            inizio=sm.INIZIO)

HTML = """
<div id="wrap" style="position:relative;height:560px;font-family:system-ui,sans-serif;background:#111">
 <div id="map" style="position:absolute;inset:0"></div>
 <div style="position:absolute;top:12px;left:12px;background:rgba(20,20,20,.88);color:#eee;padding:10px 14px;border-radius:8px;min-width:250px">
  <div id="clock" style="font-size:34px;font-weight:600;letter-spacing:1px">22:00</div>
  <div id="stato" style="font-size:13px;line-height:1.5;color:#ccc"></div>
  <div style="margin-top:8px;display:flex;gap:6px;align-items:center">
   <button id="play" style="padding:4px 12px">▶ Play</button>
   <select id="vel"><option value="2">lenta</option><option value="5" selected>media</option><option value="12">veloce</option></select>
  </div>
  <input id="slider" type="range" min="0" max="720" step="1" value="400" style="width:100%;margin-top:6px">
 </div>
 <div style="position:absolute;bottom:12px;left:12px;background:rgba(20,20,20,.88);color:#ccc;padding:8px 12px;border-radius:8px;font-size:12px;line-height:1.6">
  <span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:#fff;border:2px solid #191919"></span> hub (si allarga con la coda)&nbsp;
  <span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:#9c9c9c"></span> micro-hub in attesa&nbsp;
  <span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:#338ced"></span> servito entro le 08:00&nbsp;
  <span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:#e76624"></span> servito in ritardo<br>
  scie colorate: camion verso i micro-hub (un colore per camion); scie grigie: navette verso i depositi
 </div>
 <div style="position:absolute;bottom:4px;right:8px;color:#999;font-size:10px">© OpenStreetMap contributors</div>
</div>
<script src="https://unpkg.com/deck.gl@9.0.38/dist.min.js"></script>
<script>
const D = __DATI__;
let t = 400, playing = false;
const hhmm = x => { const m = Math.round(D.inizio + x) % 1440; return String(Math.floor(m/60)).padStart(2,'0')+':'+String(m%60).padStart(2,'0'); };
const campione = x => { let s = D.serie[0]; for (const r of D.serie) { if (r[0] <= x) s = r; else break; } return s; };
// mappa di base OpenStreetMap, desaturata e scurita per far risaltare i mezzi
const base = new deck.TileLayer({id:'base', data:'https://tile.openstreetmap.org/{z}/{x}/{y}.png', minZoom:0, maxZoom:19, tileSize:256,
  renderSubLayers: props => { const b = props.tile.boundingBox;
    return new deck.BitmapLayer(props, {data:null, image:props.data, bounds:[b[0][0], b[0][1], b[1][0], b[1][1]],
      desaturate:1, tintColor:[125,125,125]}); }});
const dk = new deck.Deck({parent: document.getElementById('map'), initialViewState:{longitude:8.515, latitude:47.383, zoom:11.6},
  controller:true, getTooltip: ({object}) => object && (object.nome || object.label)});
function layers() {
  const s = campione(t);
  return [base,
    new deck.TripsLayer({id:'trips', data:D.trips, getPath:d=>d.path, getTimestamps:d=>d.ts, getColor:d=>d.color,
      widthMinPixels:4, trailLength:25, currentTime:t, capRounded:true, jointRounded:true, fadeTrail:true, pickable:true}),
    new deck.ScatterplotLayer({id:'mh', data:D.mh, getPosition:d=>d.pos, radiusMinPixels:6, radiusMaxPixels:16, getRadius:d=>60+d.rc*20,
      getFillColor:d=> t < d.t ? [156,156,156] : (d.tardi ? [231,102,36] : [51,140,237]), stroked:true, getLineColor:[25,25,25],
      lineWidthMinPixels:2, pickable:true, updateTriggers:{getFillColor:t}}),
    new deck.ScatterplotLayer({id:'dep', data:[{pos:D.dep, nome:'Deposito corriere (segmento A)'}], getPosition:d=>d.pos,
      radiusMinPixels:8, getFillColor:[170,170,170], stroked:true, getLineColor:[25,25,25], lineWidthMinPixels:2, pickable:true}),
    new deck.ScatterplotLayer({id:'hub', data:[{pos:D.hub, nome:'Hub di distribuzione: '+s[1]+' container in coda'}], getPosition:d=>d.pos,
      radiusUnits:'pixels', getRadius:8+Math.sqrt(s[1])*2, getFillColor:[255,255,255], stroked:true, getLineColor:[25,25,25],
      lineWidthMinPixels:2, pickable:true, updateTriggers:{getRadius:t}}),
  ];
}
function disegna() {
  const s = campione(t);
  document.getElementById('clock').textContent = hhmm(t);
  const g = D.guasto && t >= D.guasto[0] && t < D.guasto[1];
  document.getElementById('stato').innerHTML =
    (g ? '<b style="color:#e76624">Funicolare ferma (guasto)</b><br>' : '') +
    'Container arrivati: ' + s[2] + ' / ' + D.tot_cont + '<br>In coda allo scarico: ' + s[1] +
    '<br>Consegne ai micro-hub: ' + s[3] + ' / ' + D.n_mh;
  document.getElementById('slider').value = t;
  dk.setProps({layers: layers()});
}
let ultimo = null;
function passo(ts) { if (!playing) return; if (ultimo !== null) { t += (ts-ultimo)/1000 * +document.getElementById('vel').value;
  if (t >= 720) { t = 720; playing = false; document.getElementById('play').textContent = '▶ Play'; } disegna(); }
  ultimo = ts; requestAnimationFrame(passo); }
document.getElementById('play').onclick = () => { playing = !playing; ultimo = null;
  if (playing && t >= 719) t = 400;
  document.getElementById('play').textContent = playing ? '❚❚ Pausa' : '▶ Play'; if (playing) requestAnimationFrame(passo); };
document.getElementById('slider').oninput = e => { t = +e.target.value; disegna(); };
disegna();
</script>
"""
st.subheader("La notte sulla mappa")
st.iframe(HTML.replace("__DATI__", json.dumps(dati)), height=570)
st.caption("Premi Play o trascina il cursore del tempo. L'animazione parte alle 04:40, poco prima dei primi camion "
           "(divieto notturno fino alle 05:00). Tratti dritti tra le fermate; i tempi della simulazione usano le "
           "distanze stradali OSRM e la velocità media in città.")

# ---------------------------------------------------------------- grafici normale vs scenario
hhmm = lambda m: sm.ora(m)  # noqa: E731
ticks = list(range(0, 721, 60))
confronto = sc != sm.Scenario()


def grafico(campo: str, titolo: str, y: str):
    fig = go.Figure()
    serie = [("Giornata normale", normale, NORMALE)] + ([(sc.nome, reale, SCENARIO)] if confronto else [])
    for nome, r, col in serie:
        df = pd.DataFrame(r["registro"].serie)
        fig.add_scatter(x=df.t, y=df[campo], name=nome, mode="lines", line=dict(color=col, width=2),
                        hovertemplate="%{customdata}<br>%{y}<extra>" + nome + "</extra>", customdata=df.ora)
    if sc.guasto_durata:
        g0 = sm.minuti(sc.guasto_inizio)
        fig.add_vrect(x0=g0, x1=g0 + sc.guasto_durata, fillcolor="#9c9c9c", opacity=0.15, line_width=0,
                      annotation_text="guasto", annotation_position="top left")
    fig.update_layout(height=300, margin=dict(t=30, b=10), title=dict(text=titolo, font=dict(size=14)),
                      hovermode="x unified", legend=dict(orientation="h", y=-0.25),
                      xaxis=dict(tickvals=ticks, ticktext=[hhmm(x) for x in ticks]), yaxis=dict(title=y, rangemode="tozero"))
    return fig


g = st.columns(2)
g[0].plotly_chart(grafico("in_coda", "Container in coda allo scarico", "container"), width="stretch")
g[1].plotly_chart(grafico("consegne_B", "Consegne ai micro-hub, cumulate", "consegne"), width="stretch")

# ---------------------------------------------------------------- piano contro realtà
st.subheader("Piano contro realtà: viaggi verso i micro-hub")
vb = sorted([v for v in viaggi if v["segmento"] == "B"], key=lambda v: (v["mezzo"], v["partenza"]))
fig = go.Figure()
for v in vb:
    riga = v["mezzo"].replace("camion 18 t elettrico", "camion")
    fig.add_bar(y=[riga], x=[v["ritorno"] - v["partenza"]], base=[v["partenza"]], orientation="h",
                marker_color=SCENARIO if v["partenza"] > v["pianificata"] + 5 else NORMALE,
                marker_line_color="white", marker_line_width=2, showlegend=False,
                hovertemplate=f"{riga}, viaggio {v['viaggio']}<br>previsto {hhmm(v['pianificata'])}, partito {hhmm(v['partenza'])}"
                              f"<br>rientro {hhmm(v['ritorno'])}<extra></extra>")
    fig.add_scatter(y=[riga], x=[v["pianificata"]], mode="markers", marker=dict(symbol="line-ns", size=22, line_width=3,
                    line_color="#9c9c9c"), showlegend=False, hoverinfo="skip")
fig.add_vline(x=fine_B, line_dash="dot", line_color="#9c9c9c", annotation_text="08:00")
fig.update_layout(barmode="overlay", height=120 + 40 * len(mezzi), margin=dict(t=10, b=10),
                  xaxis=dict(tickvals=list(range(360, 721, 30)), ticktext=[hhmm(x) for x in range(360, 721, 30)],
                             range=[400, 720]))
st.plotly_chart(fig, width="stretch")
st.caption("Barre: viaggi simulati (blu = partito in orario, arancio = partito con più di 5 minuti di ritardo). "
           "Trattino grigio: partenza prevista dal piano OR-Tools.")

st.subheader("Registro eventi")
ev = pd.DataFrame(reale["registro"].eventi)
if ev.empty:
    st.write("Nessun evento anomalo: la notte va secondo il piano.")
else:
    st.dataframe(ev[["ora", "tipo", "chi", "testo"]].rename(columns=str.capitalize), hide_index=True, width="stretch")
