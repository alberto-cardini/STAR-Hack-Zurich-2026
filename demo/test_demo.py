"""Demo == engine. Run: .venv/bin/python -m pytest -q demo/test_demo.py   (FRESH=1 adds a live-solve smoke check)"""
import os
import sys
import time
from dataclasses import replace
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine  # noqa: E402

D = engine.DEFAULTS
CACHE = engine.SolveCache(path="/nonexistent")   # read-only copy of nothing: filled from the real file below
CACHE.data = engine.SolveCache().data            # tests read the precomputed solves and never write the file
COST_ONLY = [("staff_wage", 70000), ("rent_level", 1.0), ("handling_level", 0.0), ("main_haul_price", 80.0),
             ("cool_box", 20.0), ("min_crew", 3), ("chilled_share", 0.3)]
ROUTE = [("eup_per_stop", 1.0), ("road_km", 65.0), ("site", "way/39607078"), ("restocks", 2), ("shippers", 2)]


def engine_direct(state):
    """Independent path: plain engine objects and a hand-built Params; only the solver lookup is shared,
    so both sides see the same routes."""
    import chain
    import params
    from hub import locate

    params.STAFF_COST_H = chain.STAFF_COST_H = state["staff_wage"] * 1.19 / params.STAFF["hours_year"]
    ph = dict(params.PRODUCTS["pharmacy"], eup_per_stop=state["eup_per_stop"], cool_box_chf_eup=state["cool_box"],
              chilled_share=state["chilled_share"])
    p = replace(params.Params(), products={"pharmacy": ph, "food": dict(params.PRODUCTS["food"])},
                road_haul_km=state["road_km"], rent_level=state["rent_level"], handling_level=state["handling_level"],
                hub_min_crew=state["min_crew"], restocks=state["restocks"], shippers=state["shippers"])
    pts = engine.osm.load("pharmacies")
    _, rows, _ = locate(p, {"pharmacy": pts}, engine.osm.load("industrial"))
    row = next(r for r in rows if r["id"] == state["site"])
    orig = chain.solve
    chain.solve = CACHE.solve
    try:
        res, _, _ = chain.compare(p, "pharmacy", pts, row)
    finally:
        chain.solve = orig
        params.STAFF_COST_H = chain.STAFF_COST_H = engine._STAFF_DEFAULT
    return res


def run(state):
    return engine.scenario(dict(D, **state), CACHE)


def test_precomputed_and_reproduces_known_case():
    m0 = CACHE.misses
    res = run({})["res"]
    assert CACHE.misses == m0, "cache stale for current model/: run demo/precompute.py"
    assert 40 < res["max_main_haul_eup"] < 55      # engine run: +46.6 CHF/EUP (solver noise about +-4)
    assert res["stops"] == 101 and res["unserved"] == 0


@pytest.mark.parametrize("change", [None] + COST_ONLY + ROUTE)
def test_demo_equals_engine(change):
    state = dict(D) if change is None else dict(D, **{change[0]: change[1]})
    demo = run(state)["res"]
    direct = engine_direct(state)
    for k in ("road_eup", "lastmile_eup", "handling_eup", "hub_space_eup", "hub_crew_extra_eup",
              "max_main_haul_eup", "margin_day_chf", "hub_lead_min"):
        assert demo[k] == pytest.approx(direct[k], abs=1e-9), k


TEAM_CSV = Path(__file__).resolve().parent.parent / "out" / "demo_scenarios.csv"


@pytest.mark.skipif(not TEAM_CSV.exists(), reason="team export out/demo_scenarios.csv not present")
def test_default_case_matches_team_model_export():
    """The team model (model/demo_data.py, solver 4 s) exports its grid; at 50 km our default case is the same case."""
    import csv
    rows = {(r["restocks"], r["on"]): r for r in csv.DictReader(TEAM_CSV.open()) if r["km"] == "50"}
    ph, fd = rows[("0", "-")], rows[("0", "food")]
    out = run({"food": True})
    res, food = out["res"], out["food"]
    assert res["road_eup"] == pytest.approx(float(ph["road_chf_eup_pharmacy"]), abs=6)   # solver noise
    assert res["road_eup"] - res["max_main_haul_eup"] == pytest.approx(float(ph["cst_chf_eup_pharmacy"]), abs=6)
    assert food["road_eup"] == pytest.approx(float(fd["road_chf_eup_food"]), abs=6)
    assert food["road_eup"] - food["max_main_haul_eup"] == pytest.approx(float(fd["cst_chf_eup_food"]), abs=6)


def test_food_matches_engine_run():
    f = run({"food": True})["food"]
    assert f["food_stops"] == 174 and f["unserved"] == 0
    assert 3 < f["max_main_haul_eup"] < 15         # team run (fresh food exempt from the night ban): +9.1


def test_cost_sliders_never_resolve_and_move_as_expected():
    base = run({})["res"]
    m0 = CACHE.misses
    hi = run({"staff_wage": 70000})["res"]
    assert CACHE.misses == m0
    d_h = (70000 - D["staff_wage"]) * 1.19 / 1900   # 5 min per EUP x night +25% x chilled handling +2%
    assert hi["handling_eup"] - base["handling_eup"] == pytest.approx(d_h * 5 / 60 * 1.25 * 1.02, rel=1e-6)
    assert hi["road_eup"] == base["road_eup"]
    assert engine.params.STAFF_COST_H == pytest.approx(engine._STAFF_DEFAULT)


def test_breakdown_sums_to_engine_totals():
    for state in ({}, {"road_km": 80.0}, {"eup_per_stop": 1.5}):
        out = run(state)
        res, b = out["res"], engine.breakdown(out)
        assert sum(b["road"].values()) == pytest.approx(res["road_eup"], rel=1e-9)
        assert sum(b["hub"].values()) == pytest.approx(res["lastmile_eup"], rel=1e-9)
        cst = sum(b["hub"].values()) + b["handling"] + b["space"] + b["cool_box"] + b["crew"]
        assert cst == pytest.approx(res["road_eup"] - res["max_main_haul_eup"], rel=1e-9)


def test_cost_slider_update_is_fast():
    run({})
    t0 = time.perf_counter()
    for k, v in COST_ONLY:
        run({k: v})
    assert (time.perf_counter() - t0) / len(COST_ONLY) < 1.0


def test_excel_formulas_match_engine(tmp_path):
    import build_excel
    for state in ({}, {"staff_wage": 70000, "rent_level": 1.0, "handling_level": 0.0, "main_haul_price": 12.0}):
        out, res = build_excel.build(state, tmp_path / "x.xlsx")
        ev = lambda c: build_excel.evaluate(out, "Cost", c)  # noqa: E731
        assert ev("B12") == pytest.approx(res["road_eup"], rel=1e-6)
        assert ev("B13") == pytest.approx(res["lastmile_eup"], rel=1e-6)
        assert ev("B14") == pytest.approx(res["handling_eup"], rel=1e-9)
        assert ev("B15") == pytest.approx(res["hub_space_eup"], rel=1e-9)
        assert ev("B17") == pytest.approx(res["hub_crew_extra_eup"], rel=1e-9, abs=1e-12)
        assert ev("B18") == pytest.approx(res["max_main_haul_eup"], rel=1e-6)
        price = dict(D, **state)["main_haul_price"]
        assert ev("B21") == pytest.approx(res["road_eup"] - res["max_main_haul_eup"] + price, rel=1e-6)


@pytest.mark.skipif(not os.environ.get("FRESH"), reason="live solve: FRESH=1 to run")
def test_fresh_solve_within_solver_noise():
    fresh = engine.scenario(D, engine.SolveCache(path="/nonexistent", live_seconds=None))["res"]
    cached = run({})["res"]
    assert fresh["max_main_haul_eup"] == pytest.approx(cached["max_main_haul_eup"], abs=6)


def test_strict_cache_never_solves():
    strict = engine.SolveCache(path="/nonexistent", strict=True)
    strict.data = CACHE.data
    assert strict.solve.__self__ is strict
    run_state = dict(D, road_km=17.0)                  # a distance no one precomputes
    with pytest.raises(engine.MissingSolve):
        engine.scenario(run_state, strict)
    assert strict.misses == 0
    assert engine.chain.solve is engine._ORIGINAL_SOLVE   # scenario restored the engine after the miss
    assert engine.params.STAFF_COST_H == pytest.approx(engine._STAFF_DEFAULT)


class _NoPool:
    """Stands in for the background process pool: jobs are accepted and never run (no solving in tests)."""

    def __init__(self, *a, **k):
        pass

    def submit(self, *a, **k):
        from concurrent.futures import Future
        return Future()


@pytest.mark.parametrize("state", [{}, {"restocks": 2}, {"food": True}, {"food": True, "restocks": 2},
                                   {"map_which": "Direct truck"}, {"main_haul_price": 80.0, "staff_wage": 70000}])
def test_page_renders_every_tab(state, monkeypatch):
    import concurrent.futures
    import streamlit as st
    from streamlit.testing.v1 import AppTest
    monkeypatch.setattr(concurrent.futures, "ProcessPoolExecutor", _NoPool)
    st.cache_resource.clear()
    at = AppTest.from_file(str(Path(__file__).resolve().parent / "app.py"), default_timeout=60)
    at.run()                                   # first run: the page initialises its session state
    assert not at.exception, at.exception
    for k, v in state.items():
        at.session_state[k] = v
    at.run()
    assert not at.exception, at.exception
    text = " ".join(m.value for m in at.markdown)
    assert "Max CST price" in text and "Routing new tours" not in text   # all these states are precomputed
    assert "CO₂ saved per year" in text and "Diesel km avoided" in text      # Environment tab


def test_twin_normal_morning_on_time_and_incidents_hurt():
    import twin
    out = run({})
    h, p = out["h"], out["p"]
    normal = twin.simulate(h, p, 2)["kpi"]
    assert normal["on_time"] == normal["stops"] == 101 and normal["late_tours"] == 0
    assert normal["delivered"] == normal["stops"]
    outage = twin.simulate(h, p, 2, outage=(3.5, 120))["kpi"]
    assert outage["on_time"] < normal["on_time"] and outage["last"] > normal["last"]
    assert twin.simulate(h, p, 1)["kpi"]["on_time"] <= normal["on_time"]
    assert twin.crew_needed(h, p) == 2


@pytest.mark.parametrize("tw", [{"tw_out_min": 60}, {"tw_peak": 40, "tw_crew": 1}, {"tw_traffic": 30}])
def test_twin_tab_renders(tw, monkeypatch):
    import concurrent.futures
    import streamlit as st
    from streamlit.testing.v1 import AppTest
    monkeypatch.setattr(concurrent.futures, "ProcessPoolExecutor", _NoPool)
    st.cache_resource.clear()
    at = AppTest.from_file(str(Path(__file__).resolve().parent / "app.py"), default_timeout=60)
    at.run()
    for k, v in tw.items():
        at.session_state[k] = v
    at.run()
    assert not at.exception, at.exception
    assert any("Pharmacies on time" in m.value for m in at.markdown)
