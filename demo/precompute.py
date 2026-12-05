"""Solve, at the engine's full time limit, the combinations a jury is most likely to try, and store them in
demo/cache/solves.json. Anything else is solved live (2 s, in a background process) the first time and cached.
Run again whenever model/ changes:  .venv/bin/python demo/precompute.py"""
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine  # noqa: E402

D = engine.DEFAULTS
STATES = [D, dict(D, food=True)]
STATES += [dict(D, restocks=n) for n in (1, 2, 3, 4, 5)]
STATES += [dict(D, eup_per_stop=x) for x in (1.0, 1.5, 2.0)]
STATES += [dict(D, active_share=x) for x in (0.5, 0.75)]
STATES += [dict(D, road_km=x) for x in (20.0, 30.0, 40.0, 60.0, 65.0, 80.0)]
STATES += [dict(D, shippers=n) for n in (2, 3)]
STATES += [dict(D, site=s) for s in ("way/14390488", "way/39607078", "way/28055049")]   # Schlachthof, Swissmill, KHKW
STATES += [dict(D, temp_vehicle=False), dict(D, night_ban_end=0.0)]
STATES += [dict(D, food=f, road_km=float(x)) for f in (False, True) for x in range(10, 125, 5)]   # distance curve
STATES += [dict(D, food=True, restocks=n) for n in (1, 2, 3)]
STATES += [dict(D, eup_per_stop=x, road_km=float(k)) for x in (1.0, 2.0) for k in range(10, 125, 10)]


def task(state, seed):
    """Solve at the full engine time limit whatever `seed` (plans already solved at that limit) lacks."""
    cache = engine.SolveCache(path="/nonexistent", live_seconds=None)
    cache.data = dict(seed)
    engine.scenario(state, cache)
    return cache.data


def main():
    t0 = time.time()
    cache = engine.SolveCache(live_seconds=None)
    seed = {k: v for k, v in cache.data.items() if v.get("seconds", 0) >= engine.ENGINE_SECONDS}
    with ProcessPoolExecutor(max_workers=4) as ex:
        for i, data in enumerate(ex.map(task, STATES, [seed] * len(STATES)), 1):
            fresh = engine.SolveCache(live_seconds=None).data       # the demo may have added plans meanwhile
            engine.merge(cache.data, fresh)
            if engine.merge(cache.data, data):
                cache.dirty = True
            cache.save()
            print(f"{i}/{len(STATES)} states, {len(cache.data)} solves cached, {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    main()
