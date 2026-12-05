"""Replaces the straight lines in routes.json by real street geometry from openrouteservice (HeiGIT).
Usage: ORS_KEY=your_key python3 fetch_roads.py routes.json        (resumable: run again if it stops)
Runs the truck profile cannot reach (pedestrian zones): run again with ORS_PROFILE=driving-car.
Writes routes.json in place (keeps routes_straight.json as backup), then run build_demo.py."""
import json, os, sys, time, shutil, urllib.request, urllib.error
KEY = os.environ.get("ORS_KEY") or sys.exit("set ORS_KEY")
URL = "https://api.heigit.org/openrouteservice/v2/directions/%s/geojson"
p = sys.argv[1]; d = json.load(open(p))
if not os.path.exists(p.replace(".json", "_straight.json")): shutil.copy(p, p.replace(".json", "_straight.json"))
def fetch(path, profile):
    body = json.dumps({"coordinates": [[lo, la] for la, lo in path], "radiuses": [-1] * len(path), "instructions": False}).encode()
    for attempt in range(5):
        try:
            req = urllib.request.Request(URL % profile, data=body, headers={"Authorization": KEY, "Content-Type": "application/json"})
            g = json.load(urllib.request.urlopen(req, timeout=60))
            f = g["features"][0]; c = f["geometry"]["coordinates"]; out = []
            for lo, la in c:                                    # round to ~10 m and drop repeats
                q = [round(la, 4), round(lo, 4)]
                if not out or out[-1] != q: out.append(q)
            return out, round(f["properties"]["summary"]["distance"] / 1000, 1)
        except urllib.error.HTTPError as e:
            msg = e.read().decode()[:200]
            if e.code == 429: time.sleep(20 * (attempt + 1)); continue
            if e.code in (401, 403): sys.exit(f"key refused: {msg}")
            print("  skipped:", e.code, msg); return None, None
        except Exception as e:
            print("  retry:", e); time.sleep(5)
    return None, None
runs = [(k, side, r) for k, s in d["segs"].items() for side in ("cst", "road") for r in s[side]]
todo = [x for x in runs if not x[2].get("road_km")]   # also retries runs that failed before; print(len(runs), "runs,", len(todo), "to fetch")
for i, (k, side, r) in enumerate(todo):
    geo, km = fetch(r["path"], os.environ.get("ORS_PROFILE") or ("driving-hgv" if (side == "road" or "truck" in r.get("veh", "")) else "driving-car"))
    if geo: r["path"], r["road_km"] = geo, km
    else: r["road_km"] = None
    time.sleep(1.6)                                             # stay under the per-minute limit
    if i % 20 == 19 or i == len(todo) - 1:
        d["streets"] = True; json.dump(d, open(p, "w"), separators=(",", ":")); print(i + 1, "/", len(todo), flush=True)
