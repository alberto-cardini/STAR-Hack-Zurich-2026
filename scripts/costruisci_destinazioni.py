"""Costruisce data/destinazioni.csv: le destinazioni dell'ultimo miglio (D13).

Ingressi (in data/raw/):
- zh_popolazione_kreis.csv  popolazione per Stadtkreis (Open Data Zürich, BEV324OD3242)
- osm_zurigo_posta.json     uffici postali e armadietti a Zurigo (OpenStreetMap, ODbL)

Regole (ipotesi nostre, vedi docs/03):
- un micro-hub per Stadtkreis, in un ufficio postale esistente; due o tre nei Kreis sopra 50.000 abitanti;
- la popolazione di un Kreis si divide in parti uguali tra i suoi micro-hub;
- i depositi dei corrieri sono elencati a mano; senza coordinate verificate restano "da individuare".

I volumi (roll container al giorno) NON sono qui: li calcola il modello dai parametri del registro,
così la giuria può cambiarli live. Qui c'è solo la quota di popolazione di ogni destinazione.

Avvio: python scripts/costruisci_destinazioni.py
"""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "destinazioni.csv"
ANNO = 2025

# Micro-hub scelti: Kreis -> nomi OSM degli uffici postali (devono esistere nel file OSM).
MICROHUB = {
    1: ["Poststelle 8025 Zürich 25 Urania"],
    2: ["Poststelle 8027 Zürich 27 Enge"],
    3: ["Poststelle 8036 Zürich 36 Wiedikon", "Postagentur 8045 Zürich Friesenbergplatz"],
    4: ["Poststelle 8021 Zürich 1 Sihlpost"],
    5: ["Poststelle 8031 Zürich 31 Industriequartier"],
    6: ["Poststelle 8033 Zürich 33 Oberstrass"],
    7: ["Postagentur 8030 Zürich Hottingen"],
    8: ["Poststelle 8034 Zürich 34 Riesbach"],
    9: ["Postfiliale Zürich 48 Altstetten", "Poststelle 8047 Zürich 47 Albisrieden"],
    10: ["Poststelle 8037 Zürich 37 Wipkingen"],
    11: ["Poststelle 8050 Zürich 50 Oerlikon", "Poststelle 8046 Zürich 46 Affoltern", "Poststelle 8052 Zürich 52 Seebach"],
    12: ["Poststelle 8051 Zürich 51 Schwamendingen"],
}

# Depositi dei corrieri: coordinate solo se verificate (fonte indicata).
DEPOSITI = [
    dict(id="DEP-PLANZER", nome="Planzer Paket, Hermetschloostrasse 12", corriere="Planzer",
         lat=47.39239, lon=8.48157, fonte="indirizzo da annuncio di lavoro; geocodifica Nominatim (OSM)"),
    dict(id="DEP-POST", nome="Base di distribuzione pacchi Posta (Zurigo)", corriere="Posta",
         lat=None, lon=None, fonte="da individuare: chiedere ai mentor"),
    dict(id="DEP-DPD", nome="Deposito DPD (regione Zurigo)", corriere="DPD",
         lat=None, lon=None, fonte="da individuare; sede DPD Schweiz a Buchs ZH"),
    dict(id="DEP-DHL", nome="Deposito DHL Parcel (regione Zurigo)", corriere="DHL",
         lat=None, lon=None, fonte="da individuare"),
]


def main() -> None:
    pop = pd.read_csv(RAW / "zh_popolazione_kreis.csv")
    pop = pop[pop.StichtagDatJahr == ANNO].set_index("KreisSort")["AnzBestWir"]
    totale = pop.sum()

    osm = json.loads((RAW / "osm_zurigo_posta.json").read_text())["elements"]
    per_nome = {}
    for e in osm:
        nome = e.get("tags", {}).get("name")
        if nome:
            per_nome[nome] = (e.get("lat") or e["center"]["lat"], e.get("lon") or e["center"]["lon"])

    righe = []
    for kreis, nomi in MICROHUB.items():
        for i, nome in enumerate(nomi, 1):
            if nome not in per_nome:
                raise SystemExit(f"Ufficio postale non trovato nel file OSM: {nome}")
            lat, lon = per_nome[nome]
            ab = pop[kreis] / len(nomi)
            righe.append(dict(
                id=f"MH-K{kreis:02d}-{i}", tipo="micro-hub", nome=nome, kreis=kreis, corriere="neutro",
                lat=round(lat, 5), lon=round(lon, 5), abitanti=round(ab),
                quota_popolazione=round(ab / totale, 5),
                fonte=f"ufficio postale OSM; popolazione Kreis {kreis} {ANNO} (Open Data Zürich)",
            ))
    for d in DEPOSITI:
        righe.append(dict(id=d["id"], tipo="deposito", nome=d["nome"], kreis=None, corriere=d["corriere"],
                          lat=d["lat"], lon=d["lon"], abitanti=None, quota_popolazione=None, fonte=d["fonte"]))

    df = pd.DataFrame(righe)
    df[["kreis", "abitanti"]] = df[["kreis", "abitanti"]].astype("Int64")
    df.to_csv(OUT, index=False)
    mh = df[df.tipo == "micro-hub"]
    print(f"{len(mh)} micro-hub, {len(df) - len(mh)} depositi -> {OUT.relative_to(ROOT)}")
    print(f"Popolazione {ANNO}: {totale:,}; somma quote micro-hub = {mh.quota_popolazione.sum():.3f}")


if __name__ == "__main__":
    main()
