"""App Streamlit: modello dei costi live, mappa dei giri, digital twin.

Avvio: streamlit run app/streamlit_app.py
"""
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from cst.params import carica_registro  # noqa: E402

st.set_page_config(page_title="CST ultimo miglio", layout="wide")
st.title("CST ultimo miglio")

st.subheader("Destinazioni dell'ultimo miglio")
dest = pd.read_csv(ROOT.parents[1] / "data" / "destinazioni.csv")
noti = dest.dropna(subset=["lat", "lon"]).assign(
    colore=lambda d: d.tipo.map({"micro-hub": "#1f77b4", "deposito": "#d62728"}),
    dimensione=lambda d: d.tipo.map({"micro-hub": 60, "deposito": 120}),
)
st.map(noti, latitude="lat", longitude="lon", color="colore", size="dimensione")
st.caption(f"Blu: micro-hub ({(dest.tipo == 'micro-hub').sum()}). Rosso: depositi con coordinate note "
           f"({noti.tipo.eq('deposito').sum()} su {(dest.tipo == 'deposito').sum()}).")
st.dataframe(dest, width="stretch", hide_index=True)

st.subheader("Registro delle ipotesi")
st.dataframe(carica_registro(), width="stretch", hide_index=True)
