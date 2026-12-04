"""Verifiche della simulazione SimPy (fase 5) sui parametri congelati."""
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))
from cst import routing as rt  # noqa: E402
from cst import simulation as sm  # noqa: E402

P = json.loads((HERE / "fixtures" / "parametri_base.json").read_text())


@pytest.fixture(scope="module")
def piano():
    return rt.risolvi(P, secondi=2)


@pytest.fixture(scope="module")
def base(piano):
    return sm.simula(P, piano=piano)


def test_orari():
    assert sm.minuti("22:00") == 0 and sm.minuti("05:00") == 420 and sm.ora(600) == "08:00"


def test_giornata_normale_tutto_puntuale(base):
    i = base["indicatori"]
    assert i["puntuali_B"] == i["consegne_B_attese"] == 16
    assert i["quota_puntuale_A"] == pytest.approx(1.0)
    assert i["rc_A_consegnati"] == pytest.approx(i["rc_A_attesi"])


def test_tutti_i_container_arrivano_e_vengono_scaricati(base):
    ultimo = base["registro"].serie[-1]
    assert ultimo["in_coda"] == 0 and ultimo["arrivati"] > 0


def test_nessun_camion_parte_prima_delle_5(base):
    assert all(v["partenza"] >= sm.minuti("05:00") - 1e-9 for v in base["registro"].viaggi)


def test_costo_vicino_al_piano(base, piano):
    assert base["indicatori"]["costo_lm_B_eup"] == pytest.approx(piano["costo_eup"], rel=0.05)


def test_percorsi_con_tempi_crescenti(base):
    for v in base["registro"].viaggi:
        tempi = [t for _, _, t in v["percorso"]]
        assert tempi == sorted(tempi)


def test_deterministica(piano, base):
    assert sm.simula(P, piano=piano)["indicatori"] == base["indicatori"]


def test_guasto_peggiora_e_viene_registrato(piano, base):
    r = sm.simula(P, sm.Scenario("guasto", guasto_inizio="03:30", guasto_durata=120), piano=piano)
    tipi = {e["tipo"] for e in r["registro"].eventi}
    assert {"guasto", "ripresa"} <= tipi
    assert r["indicatori"]["puntuali_B"] <= base["indicatori"]["puntuali_B"]
    assert r["indicatori"]["coda_massima"] >= base["indicatori"]["coda_massima"]


def test_addetto_assente_peggiora(piano, base):
    r = sm.simula(P, sm.Scenario("assente", addetti_assenti=1), piano=piano)
    assert r["indicatori"]["puntuali_B"] < base["indicatori"]["puntuali_B"]


def test_traffico_costa_di_piu(piano, base):
    r = sm.simula(P, sm.Scenario("traffico", traffico=0.3), piano=piano)
    assert r["indicatori"]["costo_lm_B_eup"] > base["indicatori"]["costo_lm_B_eup"]


def test_fermate_non_servite_contano_come_in_ritardo():
    q = {**P, "R05": 3}
    piano3 = rt.risolvi(q, secondi=2)
    r = sm.simula(q, piano=piano3)
    i = r["indicatori"]
    assert i["consegne_B_attese"] == 16
    assert i["non_servite"] == piano3["non_servite"]
    assert i["puntuali_B"] <= 16 - len(piano3["non_servite"])
