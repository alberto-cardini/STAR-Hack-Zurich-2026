"""[OSRM] Real road distances/times portal S0-BINZ -> all base customers (+ customer<->customer) via the public
OSRM demo server (driving profile). One batched table call (<=100 coords), cached in osrm/. Only coordinates sent."""
import json, sys, time
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "02_scenarios" / "S0"))
import s0_model as m  # noqa: E402

PORTAL = (47.3615, 8.5200)


def coords_list(customers):
    seen, pts = {}, [PORTAL]
    for c in customers:
        k = (round(c["lat"], 6), round(c["lon"], 6))
        if k not in seen:
            seen[k] = len(pts)
            pts.append(k)
    return pts


def table(pts, name):
    p = HERE / "osrm" / name
    if p.exists():
        return json.loads(p.read_text())
    url = "https://router.project-osrm.org/table/v1/driving/" + ";".join(f"{lo:.6f},{la:.6f}" for la, lo in pts)
    for attempt in range(2):
        try:
            # system curl: the venv's LibreSSL fails the TLS handshake with the OSRM demo server
            txt = subprocess.run(["curl", "-s", "-m", "120", "-A", "hackathon-logistics-study/1.0",
                                  url + "?annotations=distance,duration"], capture_output=True, text=True).stdout
            d = json.loads(txt)
            if d.get("code") != "Ok":
                raise RuntimeError(d.get("code"))
            d["_points_latlon"] = pts
            p.write_text(json.dumps(d))
            return d
        except Exception as e:
            print("OSRM fail", e, file=sys.stderr)
            time.sleep(5)
    return None


if __name__ == "__main__":
    cust = m.load_customers("3_shippers_100eup")
    pts = coords_list(cust)
    print(len(pts), "points")
    d = table(pts, "table_base.json")
    print("ok" if d else "FAILED")
    # second call: Kreis 6/7-shifted variant (3 shippers) -> detour factor for the far-side customers
    k67 = json.load(open(HERE / "results" / "customers_k67_shift.json"))["3_shippers_100eup"]["customers"]
    pts2 = coords_list(k67)
    print(len(pts2), "points (K6/7 variant)")
    print("ok" if table(pts2, "table_k67.json") else "FAILED")
