"""Lettura del registro delle ipotesi (data/ipotesi.csv).

Unica fonte dei parametri: modello dei costi, giri, simulazione e app leggono da qui.
"""
from pathlib import Path

import pandas as pd

REGISTRO = Path(__file__).resolve().parents[2] / "data" / "ipotesi.csv"


def carica_registro(percorso: Path = REGISTRO) -> pd.DataFrame:
    """Restituisce il registro delle ipotesi come tabella."""
    return pd.read_csv(percorso)
