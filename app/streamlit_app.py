"""App Streamlit: modello dei costi live, mappa dei giri, digital twin.

Avvio: streamlit run app/streamlit_app.py
"""
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from cst.params import carica_registro  # noqa: E402

st.set_page_config(page_title="CST ultimo miglio", layout="wide")
st.title("CST ultimo miglio")
st.caption("Fase 0: scheletro. Registro delle ipotesi qui sotto.")
st.dataframe(carica_registro(), width="stretch", hide_index=True)
