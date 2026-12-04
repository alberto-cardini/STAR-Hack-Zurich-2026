"""One Overpass query (250-300 m around the candidate) via curl. Output -> osm/sihlpost_250m.json [OSM].
Nominatim reverse was fetched with curl into osm/nominatim_reverse.json."""
import json, subprocess, sys
LAT, LON = 47.3771, 8.5351
q = f"""[out:json][timeout:60];
(
 nwr(around:250,{LAT},{LON})[building];
 nwr(around:300,{LAT},{LON})[amenity~"parking|parking_entrance|loading_dock|post_office|school|kindergarten"];
 nwr(around:300,{LAT},{LON})[maxheight];
 way(around:250,{LAT},{LON})[highway];
 nwr(around:300,{LAT},{LON})[railway];
 nwr(around:300,{LAT},{LON})[landuse];
);
out tags center;"""
url = sys.argv[1] if len(sys.argv) > 1 else "https://overpass-api.de/api/interpreter"
out = subprocess.run(["curl", "-s", "-A", "hackathon-logistics-study/0.1", "--data-urlencode", f"data={q}", url],
                     capture_output=True, text=True).stdout
d = json.loads(out); json.dump(d, open("osm/sihlpost_250m.json", "w"), indent=1); print(len(d["elements"]))
