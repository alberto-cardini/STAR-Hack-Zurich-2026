"""Lettura del registro delle ipotesi (data/ipotesi.csv).

Unica fonte dei parametri: modello dei costi, giri, simulazione e app leggono da qui.
"""
from pathlib import Path

import pandas as pd

REGISTRO = Path(__file__).resolve().parents[2] / "data" / "ipotesi.csv"


def carica_registro(percorso: Path = REGISTRO) -> pd.DataFrame:
    """Restituisce il registro delle ipotesi come tabella."""
    return pd.read_csv(percorso)


def _numero(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return None if v != v else v  # scarta NaN (celle vuote)


def parametri(percorso: Path = REGISTRO) -> dict:
    """Dizionario id -> valore.

    Numero se `valore` è numerico; altrimenti il punto medio di min e max se entrambi numerici;
    altrimenti il testo di `valore` (o None).
    """
    out = {}
    for r in carica_registro(percorso).itertuples(index=False):
        v = _numero(r.valore)
        if v is None:
            lo, hi = _numero(r.min), _numero(r.max)
            v = (lo + hi) / 2 if lo is not None and hi is not None else (None if pd.isna(r.valore) else r.valore)
        out[r.id] = v
    return out


def intervalli(percorso: Path = REGISTRO) -> dict:
    """Dizionario id -> (min, max) per le righe con un intervallo numerico."""
    out = {}
    for r in carica_registro(percorso).itertuples(index=False):
        lo, hi = _numero(r.min), _numero(r.max)
        if lo is not None and hi is not None and lo != hi:
            out[r.id] = (lo, hi)
    return out
