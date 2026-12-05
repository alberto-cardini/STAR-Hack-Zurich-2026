"""Verifiche di beneficio pubblico, ricavi aggiuntivi e pilota (fase 6) sui parametri congelati."""
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))
from cst import business as bz  # noqa: E402
from cst import cost_model as cm  # noqa: E402

P = json.loads((HERE / "fixtures" / "parametri_base.json").read_text())
IV = {"E01": (1.2, 1.7), "E02": (1.3, 2.0), "E03": (0.30, 0.60), "E04": (0.10, 0.20), "E05": (0.01, 0.04)}


def test_semirimorchi_della_strada():
    b = bz.beneficio_pubblico(P)
    rc_A = cm._base(P)["rc_giorno"] * (1 - P["D11b"])
    assert b["strada"][0]["viaggi"] == pytest.approx(rc_A / (P["D07d"] * P["D06c"]))
    assert b["giorno"]["semirimorchi_in_citta_evitati"] == pytest.approx(b["strada"][0]["viaggi"])


def test_tutti_i_km_diesel_sono_evitati():
    b = bz.beneficio_pubblico(P)
    assert b["giorno"]["km_diesel_evitati"] == pytest.approx(b["giorno"]["km_strada"])


def test_co2_in_intervallo_ordinato_e_positivo():
    c = bz.beneficio_pubblico(P, IV)["co2_t_anno"]
    assert 0 < c["min"] < c["medio"] < c["max"]


def test_co2_divisa_tra_citta_e_tratta_principale():
    b = bz.beneficio_pubblico(P)
    assert b["co2_citta_t_anno"] + b["co2_tratta_principale_t_anno"] == pytest.approx(b["co2_t_anno"]["medio"])
    assert b["funicolare_kwh_pareggio"] > 1  # molto più di quanto consuma un camion elettrico per EUP-km


def test_giri_reali_sostituiscono_la_stima():
    b = bz.beneficio_pubblico(P, km_B_hub=100.0, viaggi_B_hub=7, veicolo_B_hub="camion 18 t elettrico")
    assert b["hub"][1]["km"] == 100.0 and b["hub"][1]["viaggi"] == 7


def test_ricavi_si_sommano_al_margine():
    r = bz.ricavi_aggiuntivi(P)
    assert r["margine_con_ricavi"] == pytest.approx(r["margine_pesato"] + sum(v["chf_eup"] for v in r["voci"] if v["sommata"]))
    # niente doppi conteggi: roll container vuoti (anche la strada li fattura) e spazio minimo dell'hub restano fuori
    assert {v["voce"] for v in r["voci"] if not v["sommata"]} == {"Gestione dei roll container vuoti",
                                                                  "Affitto dello spazio libero dell'hub"}
    assert r["margine_con_premi"] == pytest.approx(r["margine_con_ricavi"] + sum(v["chf_eup"] for v in r["premi"]))
    resi = next(v for v in r["voci"] if v["voce"].startswith("Resi"))
    assert resi["chf_eup"] == pytest.approx(P["B01"] * (P["B02"] - 2 * P["H01"]))
    citta = next(v for v in r["voci"] if "città" in v["voce"])
    assert citta["chf_eup"] == 0  # B10 = 0 nel caso base


def test_flotta_solo_notturna_e_un_rischio():
    assert bz.ricavi_aggiuntivi(P)["rischio_flotta_notturna"] < 0


def test_matrice_wtp_completa():
    assert all(len(r["livelli"]) == len(bz.FATTORI) for r in bz.MATRICE_WTP)


def test_pilota():
    pl = bz.pilota(P)
    assert pl["microhub"] == ["MH-K04-1", "MH-K05-1", "MH-K09-1", "MH-K09-2"]
    assert pl["costo_netto"] == pytest.approx(pl["costo_catena"] + pl["costo_fisso"] - pl["costo_evitato"])
    uno, due = pl["fasi"]
    assert due["margine_B"] > uno["margine_B"]  # il secondo corriere aumenta il vantaggio (bundling)
    assert all(f["catena_eup"] > f["strada_eup"] for f in pl["fasi"])  # senza funicolare il pilota costa di più
    assert all(f["viaggi_navetta"] == 1 for f in pl["fasi"])  # meno di un semirimorchio al giorno, pagato intero
