"""Builds demo_v2/index.html: one self-contained offline page from results/headline.json
(and results/sensitivity.json, dayplan.json, surrogate.json when they exist).
Usage: python3 build_demo.py [path/to/results]   (default: this folder)"""
import json, sys, pathlib
here = pathlib.Path(__file__).parent
res = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else here
def load(n):
    p = res / n
    return json.loads(p.read_text()) if p.exists() else None
data = {"headline": load("headline.json"), "sensitivity": load("sensitivity.json"), "dayplan": load("dayplan.json"), "surrogate": load("surrogate.json"), "routes": load("routes.json"), "screen": load("screen.json"), "streets": load("streets.json")}
html = (here / "template.html").read_text().replace("/*DATA*/null", json.dumps(data))
(here / "index.html").write_text(html)
print("wrote", here / "index.html", {k: bool(v) for k, v in data.items()})
