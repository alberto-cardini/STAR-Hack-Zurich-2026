"""Verifiche a mano del modello dei costi (fase 3).

I valori attesi sono ricalcolati con carta e penna dalle righe del registro indicate.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from cst import cost_model as cm  # noqa: E402
from cst.params import intervalli, parametri  # noqa: E402

P = parametri()


def test_camion_A_a_mano():
    # 40 t: 54 RC x 0.85 = 45.9 RC = 22.95 EUP; 130 km; 130/55 h + (30+20+30)/60 h = 3.697 h
    costo = 130 * 1.80 + (130 / 55 + 80 / 60) * 93.01
    assert cm.camion_diretto_A(P, False)["costo_eup"] == pytest.approx(costo / 22.95, abs=0.01)
    # supplementi: +15.28% sul costo, +50% della tariffa oraria sul 50% delle ore
    supp = costo * 1.1528 + (130 / 55 + 80 / 60) * 93.01 * 0.5 * 0.5
    assert cm.camion_diretto_A(P, True)["costo_eup"] == pytest.approx(supp / 22.95, abs=0.01)


def test_camion_B_riproduce_benchmark_docs02():
    # 18 t, 15 EUP x 0.85, 3 fermate da 4.25 EUP, 5 km a fermata: ~50.8 CHF/EUP (docs/02, con D4 = 65 km)
    assert cm.camion_diretto_B(P, False, 4.25)["costo_eup"] == pytest.approx(50.8, abs=0.1)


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


@pytest.mark.parametrize("supp", [False, True])
def test_direzioni_attese(supp):
    base = cm.calcola(P, supp)["margine_pesato"]
    piu = lambda k, v: cm.calcola({**P, k: v}, supp)["margine_pesato"]  # noqa: E731
    assert piu("H01", 7.30) < base  # movimentazione più cara: margine più basso
    assert piu("C08", 0.15) >= base or not supp  # più traffico favorisce l'hub (il camion fa più strada)
    assert piu("D11e", 4) > base  # più corrieri: margine più alto (bundling)
    assert piu("D11b", 0.5) > base  # più volume verso i micro-hub: margine più alto


def test_sensibilita_ordinata():
    _, righe = cm.sensibilita(P, intervalli())
    ampiezze = [abs(r[4] - r[3]) for r in righe]
    assert ampiezze == sorted(ampiezze, reverse=True)


def test_break_even_quota_microhub():
    q = cm.break_even(lambda x: cm.curva(P, "D11b", [x])[0], 0, 1)
    assert q is not None and cm.curva(P, "D11b", [q])[0] == pytest.approx(0, abs=0.05)
