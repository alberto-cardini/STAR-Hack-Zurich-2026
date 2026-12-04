"""Summarise Overpass extract around candidate A (Herdern). [OSM]"""
import json, math, collections, sys
P0 = (47.3839, 8.5070)
def d(a, b):
    R=6371000; la1,lo1,la2,lo2=map(math.radians,(a[0],a[1],b[0],b[1]))
    h=math.sin((la2-la1)/2)**2+math.cos(la1)*math.cos(la2)*math.sin((lo2-lo1)/2)**2
    return 2*R*math.asin(math.sqrt(h))
E = json.load(open(sys.argv[1]))["elements"]
def c(e):
    if "center" in e: return (e["center"]["lat"], e["center"]["lon"])
    return (e.get("lat"), e.get("lon"))
P = tuple(map(float, sys.argv[2:4])) if len(sys.argv) > 3 else P0
print("ref point", P)
lu = [(round(d(P,c(e))), e["tags"].get("landuse"), e["tags"].get("name",""), e["type"], e["id"]) for e in E if "landuse" in e["tags"]]
print("LANDUSE (dist to centroid m):"); [print(" ", x) for x in sorted(lu)[:25]]
res = sorted((round(d(P,c(e))), e["tags"].get("building"), e["tags"].get("addr:street",""), e["tags"].get("addr:housenumber",""), e["tags"].get("name",""))
             for e in E if e["tags"].get("building") in ("apartments","residential","house","dormitory","terrace","yes") and "building" in e["tags"])
print("BUILDINGS within 250 m (residential-type tags highlighted):")
for x in res:
    if x[0] <= 250: print(" ", x)
cnt = collections.Counter(e["tags"]["building"] for e in E if "building" in e["tags"] and d(P,c(e))<=300)
print("building tag counts <=300 m:", dict(cnt))
print("NAMED non-highway features:")
for e in sorted([e for e in E if "name" in e["tags"] and "highway" not in e["tags"]], key=lambda e:d(P,c(e)))[:40]:
    t=e["tags"]; print(" ", round(d(P,c(e))), t.get("name"), {k:t[k] for k in t if k in ("landuse","building","amenity","shop","industrial","operator","railway","office")})
print("MOTORWAY JUNCTIONS:")
for e in sorted([e for e in E if e["tags"].get("highway")=="motorway_junction"], key=lambda e:d(P,c(e))):
    print(" ", round(d(P,c(e))), e["tags"].get("name"), e["tags"].get("ref"))
print("HIGHWAYS <=300 m:", sorted({(e["tags"].get("name",""), e["tags"]["highway"], e["tags"].get("maxweight",""), e["tags"].get("hgv",""), e["tags"].get("maxspeed","")) for e in E if e["type"]=="way" and "highway" in e["tags"]}))
rw = collections.Counter((e["tags"].get("railway"), e["tags"].get("service",""), e["tags"].get("usage","")) for e in E if "railway" in e["tags"])
print("RAILWAY:", dict(rw))
