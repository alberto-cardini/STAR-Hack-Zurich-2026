"""Verifiche a mano del modello dei costi (fase 3).

I test a mano usano i parametri congelati in tests/fixtures/parametri_base.json, così una modifica
al registro non li rompe. Per aggiornarli dopo una decisione del team, rigenerare il file:
    python -c "import sys,json; sys.path.insert(0,'src'); from cst.params import parametri; \
json.dump(parametri(), open('tests/fixtures/parametri_base.json','w'), ensure_ascii=False, indent=1, sort_keys=True)"
"""
import json
import math
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))
from cst import cost_model as cm  # noqa: E402
from cst.params import intervalli, parametri  # noqa: E402

P = json.loads((HERE / "fixtures" / "parametri_base.json").read_text())


def test_camion_A_a_mano():
    rc = 54 * 0.85  # 45.9 roll container = 22.95 EUP
    ore = 130 / 55 + rc * 1.0 / 60 + (10 + rc * 1.0) / 60  # viaggio + carico + fermata
    costo = 130 * 1.80 + ore * 93.01
    assert cm.camion_diretto_A(P, False)["costo_eup"] == pytest.approx(costo / (rc / 2), abs=0.01)
    supp = costo * (1 + 0.0728 + 0.08) + ore * 93.01 * 0.5 * 0.5
    assert cm.camion_diretto_A(P, True)["costo_eup"] == pytest.approx(supp / (rc / 2), abs=0.01)


def test_camion_B_a_mano():
    rc, rc_fermata = 30 * 0.85, 8.5  # 4.25 EUP per fermata -> 3 fermate
    km_citta = 2 * 6 + 2 * 2.3
    ore = 130 / 55 + km_citta / 20 + 3 * (10 + rc_fermata) / 60 + rc / 60
    costo = (130 + km_citta) * 1.36 + ore * 90.92
    assert cm.camion_diretto_B(P, False, 4.25)["costo_eup"] == pytest.approx(costo / (rc / 2), abs=0.01)


def test_movimentazione_tre_passaggi():
    assert cm.movimentazione_eup(P, False) == pytest.approx(3 * 5.28, abs=0.01)
    assert cm.movimentazione_eup(P, True) == pytest.approx(3 * 5.28 * (1 + 0.5 * 0.38), abs=0.01)


def test_spazio_hub_a_mano():
    # 31 000 pacchi / 50 = 620 RC = 310 EUP al giorno; area max(1000, 2.5 x 310) = 1000 m2
    annuo = 1000 * 130 + 2 * 36.5 * 1900
    assert cm.spazio_hub_eup(P) == pytest.approx(annuo / (310 * 300), abs=0.01)


def test_margine_pesato():
    r = cm.calcola(P)
    assert r["margine_pesato"] == pytest.approx(0.75 * r["A"]["margine"] + 0.25 * r["B"]["margine"])
    for seg in "AB":
        assert r[seg]["margine"] == pytest.approx(r[seg]["camion"]["costo_eup"] - r[seg]["hub"]["costo_eup"])


def test_bundling_per_corriere():
    r = cm.calcola({**P, "D11e": 4})
    costi = r["B"]["camion"]["per_corriere"]
    assert set(costi) == {"Posta", "Planzer", "DPD", "DHL"}
    assert costi["Planzer"] > costi["Posta"]  # fermate più piccole: camion diretto più caro per EUP


@pytest.mark.parametrize("supp", [False, True])
def test_direzioni_attese(supp):
    base = cm.calcola(P, supp)["margine_pesato"]
    con = lambda k, v: cm.calcola({**P, k: v}, supp)["margine_pesato"]  # noqa: E731
    assert con("H01", 7.30) < base  # movimentazione più cara: margine più basso
    assert con("D11e", 4) > base  # più corrieri: bundling
    assert con("D11b", 0.4) > base  # più volume verso i micro-hub


def test_simmetria_tempo_per_roll():
    # stesso tempo per roll container sulle due catene: aumentarlo non deve favorire il camion diretto nel segmento A
    lento = cm.calcola({**P, "D09e": 1.5})["A"]
    base = cm.calcola(P)["A"]
    assert (lento["camion"]["costo_eup"] - base["camion"]["costo_eup"]) > 0
    assert (lento["hub"]["costo_eup"] - base["hub"]["costo_eup"]) > 0


def test_break_even_quota_microhub():
    q = cm.break_even(lambda x: cm.curva(P, "D11b", [x])[0], 0, 1)
    assert q is not None and cm.curva(P, "D11b", [q])[0] == pytest.approx(0, abs=0.05)


def test_registro_vivo_gira():
    """Smoke test sul registro attuale: tutti i parametri usati esistono e i risultati sono finiti."""
    p = parametri()
    for supp in (False, True):
        r = cm.calcola(p, supp)
        assert math.isfinite(r["margine_pesato"])
    base, righe = cm.sensibilita(p, intervalli())
    ampiezze = [abs(r[4] - r[3]) for r in righe]
    assert ampiezze == sorted(ampiezze, reverse=True)
