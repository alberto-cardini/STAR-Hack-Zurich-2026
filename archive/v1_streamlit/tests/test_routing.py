"""Verifiche del VRP (fase 4) sui parametri congelati."""
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))
from cst import cost_model as cm  # noqa: E402
from cst import routing as rt  # noqa: E402

P = json.loads((HERE / "fixtures" / "parametri_base.json").read_text())


@pytest.fixture(scope="module")
def soluzione():
    return rt.risolvi(P, secondi=2)


def test_rete_usa_distanze_osrm():
    r = rt.rete(P)
    assert r["fonte_distanze"].startswith("OSRM")
    assert len(r["ids"]) == 17 and r["ids"][0] == "HUB-BORDO"
    assert all(r["dist_km"][i][i] == 0 for i in range(17))


def test_tutti_i_microhub_serviti(soluzione):
    assert soluzione["non_servite"] == []
    serviti = {f for g in soluzione["giri"] for f in g["fermate"]}
    assert len(serviti) == 16


def test_domanda_consegnata(soluzione):
    attesa = sum(rt.rete(P)["domanda_rc"])
    assert sum(g["rc"] for g in soluzione["giri"]) == pytest.approx(attesa, abs=0.2)


def test_capacita_rispettate(soluzione):
    cap = {"camion 18 t elettrico": P["D07e"], "furgone elettrico": P["D07f"], "bici cargo": P["D07c"]}
    for g in soluzione["giri"]:
        assert g["rc"] <= cap[g["tipo"]] * P["D06c"] + 1e-6


def test_viaggi_dello_stesso_mezzo_non_si_sovrappongono(soluzione):
    per_mezzo = {}
    for g in soluzione["giri"]:
        per_mezzo.setdefault((g["tipo"], g["mezzo"]), []).append(g)
    for giri in per_mezzo.values():
        giri.sort(key=lambda g: g["partenza"])
        for a, b in zip(giri, giri[1:]):
            assert b["partenza"] >= a["ritorno"]


def test_vrp_vicino_alla_stima_analitica(soluzione):
    analitico = cm.ultimo_miglio_B(P, False)["costo_eup"]
    assert soluzione["costo_eup"] == pytest.approx(analitico, rel=0.15)


def test_costo_vrp_nel_modello(soluzione):
    r = cm.calcola(P, costo_lm_B=soluzione["costo_eup"])
    assert r["B"]["hub"]["veicolo"] == "giri OR-Tools"
    assert r["B"]["hub"]["ultimo_miglio"] == pytest.approx(soluzione["costo_eup"])
