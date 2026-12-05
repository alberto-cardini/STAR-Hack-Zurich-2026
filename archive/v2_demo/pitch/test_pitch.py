"""Pitch page == engine. Run: .venv/bin/python -m pytest -q pitch/test_pitch.py"""
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "demo"))
sys.path.insert(0, str(HERE))


def load():
    s = (HERE / "data.js").read_text()
    return json.loads(s[s.index("{"):s.rindex(";")])


def test_data_js_is_current():
    import build
    import engine
    data = build.main()
    assert load() == json.loads(json.dumps(data))           # file on disk = fresh export
    res = engine.scenario(dict(engine.DEFAULTS), engine.SolveCache(strict=True))["res"]
    assert data["money"]["max"] == pytest.approx(res["max_main_haul_eup"], abs=0.01)
    assert data["env"]["road_day"] == pytest.approx(res["road_co2_kg_day"], abs=1)
    assert data["twin"]["crew2"]["kpi"]["on_time"] == data["stops"] == 101


def test_waterfall_adds_up():
    m = load()["money"]
    assert m["truck"] - sum(v for _, v in m["steps"]) == pytest.approx(m["max"], abs=0.05)


def test_no_secret_in_page():
    key = HERE.parent / "demo" / ".ors_key"
    if not key.exists():
        pytest.skip("no key on this machine")
    k = key.read_text().strip()
    for f in HERE.glob("*.*"):
        assert k not in f.read_text(errors="ignore"), f.name
