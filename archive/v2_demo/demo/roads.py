"""Street geometry for the map, from OpenRouteService (https://openrouteservice.org, free key).

Key: environment variable ORS_API_KEY, or the file demo/.ors_key (git-ignored). Without a key, or offline, the map
draws straight segments between stops. Every geometry is cached on disk (demo/cache/roads.json), so a tour fetched
once is drawn offline afterwards. Fetching runs in a background thread: the page never waits for it.
Only public coordinates (hub, motorway exit, OpenStreetMap pharmacies) are sent.
"""
import hashlib
import json
import os
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
CACHE_FILE = HERE / "cache" / "roads.json"
KEY_FILE = HERE / ".ors_key"
URL = "https://api.heigit.org/openrouteservice/v2/directions/{profile}/geojson"   # old api.openrouteservice.org closed 2026-11-24
MAX_WAYPOINTS = 50            # ORS directions limit per request
MIN_GAP_S = 1.6               # free plan: 40 requests per minute

_lock = threading.Lock()
_pool = ThreadPoolExecutor(max_workers=1)
_inflight = {}
_errors = []
_last_call = [0.0]
_data = json.loads(CACHE_FILE.read_text()) if CACHE_FILE.exists() else {}


def api_key():
    k = os.environ.get("ORS_API_KEY", "").strip()
    if not k and KEY_FILE.exists():
        k = KEY_FILE.read_text().strip()
    return k


def profile_for(vehicle):
    v = vehicle.lower()
    if "bike" in v:
        return "cycling-regular"
    if "van" in v or "car" in v:
        return "driving-car"
    return "driving-hgv"


def _key(profile, lonlat):
    raw = profile + "|" + ";".join(f"{x:.5f},{y:.5f}" for x, y in lonlat)
    return hashlib.sha256(raw.encode()).hexdigest()[:24]


def cached(profile, lonlat):
    """Street polyline [[lon, lat], ...] for the tour, or None if not fetched yet."""
    return _data.get(_key(profile, lonlat))


def count():
    return len(_data)


def pending():
    with _lock:
        return any(not f.done() for f in _inflight.values())


def last_error():
    return _errors[-1] if _errors else None


def _post(profile, coords, key):
    wait = MIN_GAP_S - (time.time() - _last_call[0])
    if wait > 0:
        time.sleep(wait)
    _last_call[0] = time.time()
    req = urllib.request.Request(URL.format(profile=profile), data=json.dumps({"coordinates": coords}).encode(),
                                 headers={"Authorization": key, "Content-Type": "application/json",
                                          "Accept": "application/geo+json"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        gj = json.loads(resp.read())
    return gj["features"][0]["geometry"]["coordinates"]


def _fetch(profile, lonlat, key):
    line = []
    i = 0
    while i < len(lonlat) - 1:                      # chunks of at most 50 waypoints, sharing their end points
        chunk = lonlat[i:i + MAX_WAYPOINTS]
        line += _post(profile, chunk, key)
        i += MAX_WAYPOINTS - 1
    with _lock:
        _data[_key(profile, lonlat)] = line
        CACHE_FILE.parent.mkdir(exist_ok=True)
        CACHE_FILE.write_text(json.dumps(_data, separators=(",", ":")))


def _job(profile, lonlat, key):
    try:
        _fetch(profile, lonlat, key)
    except Exception as e:  # noqa: BLE001   offline, wrong key, quota: keep straight segments
        _errors.append(f"{type(e).__name__}: {e}")


def prefetch(tours):
    """tours: list of (profile, [[lon, lat], ...]). Queues the ones not cached; returns how many are queued."""
    key = api_key()
    if not key:
        return 0
    n = 0
    with _lock:
        for profile, lonlat in tours:
            k = _key(profile, lonlat)
            if k in _data or (k in _inflight and not _inflight[k].done()):
                continue
            if len(_errors) > 3:                    # stop hammering when offline or the key is refused
                break
            _inflight[k] = _pool.submit(_job, profile, lonlat, key)
            n += 1
    return n
