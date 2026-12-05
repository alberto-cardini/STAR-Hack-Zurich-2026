"""
Customer set for the product test: Zurich Kreis 1 (Altstadt) - pharmacies + post + bakery chain.

Source of locations: OpenStreetMap via Overpass (overpass.osm.ch), query run 2026-12-05 inside the
admin boundary "Altstadt" (Kreis 1, relation 1693096) and its four quarters
(Rathaus 1693095, Lindenhof 1693094, Hochschulen 1693093, City 1693092).
Tags queried: amenity=pharmacy|post_office|parcel_locker, healthcare=pharmacy, shop=bakery|pastry|chemist.
(c) OpenStreetMap contributors, ODbL. Raw list: osm_kreis1_pois.json.

Volumes, windows, weights and chilled shares are OUR ASSUMPTIONS (reasons below), not CST data.
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent

# (osm id, lat, lon, quarter, kind, name, address, opening_hours) - copied from the Overpass result
POIS = [
    # ---- pharmacies (amenity=pharmacy) ----
    ("n272354353", 47.36767, 8.54528, "Rathaus", "pharmacy", "Odeon Apotheke", "Limmatquai 2", "Mo-Su 08:00-20:00"),
    ("n916616131", 47.36811, 8.54589, "Rathaus", "pharmacy", "Sonnen-Apotheke", "Torgasse 10", "Mo-Fr 09:00-18:30"),
    ("n693318670", 47.37669, 8.53995, "Lindenhof", "pharmacy", "Amavita", "Bahnhofstrasse 108", "Mo-Fr 07:00-20:00"),
    ("n1110775501", 47.37331, 8.53846, "Lindenhof", "pharmacy", "Loewen Apotheke", "Bahnhofstrasse 58", "Mo-Fr 09:30-19:00"),
    ("n3645780293", 47.36987, 8.54031, "Lindenhof", "pharmacy", "Apotheke Paradeplatz (TopPharm)", "Poststrasse 6", "Mo-Fr 07:30-19:30"),
    ("n268603397", 47.36680, 8.54614, "Hochschulen", "pharmacy", "Bellevue Apotheke", "Theaterstrasse 14", "24/7"),
    ("n443662303", 47.36609, 8.54823, "Hochschulen", "pharmacy", "Dr. Andres Apotheke Stadelhofen", "Goethestrasse 22", "Mo-Fr 07:15-19:00"),
    # n443662304 = duplicate node of the same pharmacy (30 m away) -> dropped
    ("n703216769", 47.37764, 8.54359, "Hochschulen", "pharmacy", "TopPharm Stampfenbach", "Stampfenbachstrasse 7", "Mo-Fr 07:45-18:45"),
    ("n4833061654", 47.36661, 8.54888, "Hochschulen", "pharmacy", "Amavita Stadelhofen", "Stadelhofen", "Mo-Fr 07:00-20:00"),
    ("n693318441", 47.37428, 8.53830, "City", "pharmacy", "Victoria Apotheke", "Bahnhofstrasse 71", "Mo-Fr 08:00-19:00"),
    ("n693318592", 47.37587, 8.53910, "City", "pharmacy", "Coop Vitality", "Bahnhofstrasse 81", "Mo-Fr 09:00-20:00"),
    ("n3324778715", 47.37516, 8.53798, "City", "pharmacy", "Apotheke Lintheschergasse", "Lintheschergasse 3", "Mo-Fr 08:00-19:00"),
    ("n3645923695", 47.37617, 8.53726, "City", "pharmacy", "Victoria Apotheke (Loewenstrasse)", "Loewenstrasse 49", ""),
    ("n4244047594", 47.37300, 8.53432, "City", "pharmacy", "City Apotheke zur Sihlporte", "Loewenstrasse 1", "Mo-Fr 07:45-19:00"),
    # n4244056190 = second node at the same address (Loewenstrasse 1) -> dropped
    ("n4424600895", 47.37743, 8.54002, "City", "pharmacy", "Bahnhof Apotheke (Amavita)", "Bahnhofplatz 15", "07:00-24:00"),
    ("n4424939138", 47.37733, 8.53967, "City", "pharmacy", "Amavita HB Shopville", "Hauptbahnhof", "Mo-Fr 07:30-21:00"),
    ("n4833061534", 47.37835, 8.53966, "City", "pharmacy", "Medbase Apotheke HB", "Hauptbahnhof", "Mo-Fr 07:00-21:00"),
    ("n4833061651", 47.37537, 8.53596, "City", "pharmacy", "Amavita Loewenstrasse", "Loewenstrasse 31-35", "Mo-Sa 09:00-18:30"),
    ("n4838594382", 47.37109, 8.53802, "City", "pharmacy", "St. Peter Apotheke", "St. Peterstrasse 16", "Mo-Su 08:00-20:00"),
    ("n4848816877", 47.37158, 8.53673, "City", "pharmacy", "Pelikan Apotheke", "Pelikanstrasse 19", "Mo-Fr 08:00-18:30"),
    # ---- independent drugstore supplied by the same pharma/drugstore wholesaler ----
    ("n370837565", 47.37451, 8.54371, "Rathaus", "chemist", "Drogerie Nature First", "Niederdorfstrasse 29", "Mo-Fr 09:00-19:00"),
    # (Rossmann, Mueller x3 = retail chains with their own logistics -> not in the wholesaler flow)
    # ---- post access points ----
    ("n271411934", 47.37430, 8.53984, "Lindenhof", "post_office", "Poststelle 8025 Zuerich 25 Urania", "Uraniastrasse 7", "Mo-Fr 09:00-18:00"),
    ("n955271561", 47.36897, 8.54529, "Rathaus", "post_partner", "Post partner Papeterie Zumstein", "Oberdorfstrasse 24", "Mo-Fr 09:00-19:00"),
    ("n11150158351", 47.37547, 8.53627, "City", "parcel_locker", "PickMup parcel locker", "Loewenstrasse", "Mo-Sa 09:00-20:00"),
    # ---- bakery shops (locations for the hypothetical cafe/bakery chain of the CST example) ----
    ("n4833061704", 47.36710, 8.54723, "Hochschulen", "bakery", "bakery shop Stadelhoferstrasse 22", "Stadelhoferstrasse 22", ""),
    ("n4833061706", 47.36733, 8.54735, "Hochschulen", "bakery", "bakery shop Stadelhoferstrasse 28", "Stadelhoferstrasse 28", ""),
    ("n4869996404", 47.36578, 8.54769, "Hochschulen", "bakery", "bakery shop Goethestrasse 14", "Goethestrasse 14", ""),
    ("n3645916198", 47.37248, 8.54014, "Lindenhof", "bakery", "bakery shop Rennweg 4", "Rennweg 4", ""),
    ("w1394201829", 47.37397, 8.53873, "Lindenhof", "bakery", "bakery shop Bahnhofstrasse/Rennweg", "Lindenhof", ""),
    ("n4860115703", 47.37253, 8.53504, "City", "bakery", "bakery shop Talacker 50", "Talacker 50", ""),
    ("n4424654345", 47.37876, 8.53979, "City", "bakery", "bakery shop HB north", "Hauptbahnhof", ""),
    ("n4424664342", 47.37818, 8.53804, "City", "bakery", "bakery shop HB west", "Hauptbahnhof", ""),
    ("n4424939143", 47.37709, 8.53920, "City", "bakery", "bakery shop HB Shopville", "Hauptbahnhof", ""),
    ("n4833061535", 47.37809, 8.54034, "City", "bakery", "bakery shop HB east", "Hauptbahnhof", ""),
]

# --------------------------------------------------------------------------------------------
# Assumptions (all [ASSUMPTION], to be checked with mentors / a pharma wholesaler)
# --------------------------------------------------------------------------------------------
# PHARMA: a full-line pharma wholesaler serves every pharmacy daily in returnable totes.
#   ~10-15 totes/day for a normal pharmacy ~ 1 roll container = 0.5 EUP-eq (1 EUP footprint ~ 20 totes).
#   High-turnover pharmacies at HB / Bahnhofplatz / Stadelhofen / 24-7 Bellevue: 1.0 EUP-eq.
#   Light goods: 150 kg per EUP-eq. Chilled (2-8 C) about 10 % of volume.
#   Window: before opening, 05:00-07:30 (Altstadt delivery from 05:00 [handbook R13]; most open 07:00-09:00).
PHARMA_BIG = {"n4424600895", "n4424939138", "n4833061534", "n268603397", "n4833061654", "n693318592"}
# POST: Swiss Post supplies its branch, a post partner and a parcel locker before opening.
#   Branch Urania: 4 roll containers = 2.0 EUP-eq (parcels + letters for counter/PO boxes), 250 kg/EUP.
#   Post partner and locker: 1 roll container = 0.5 EUP-eq. Window 05:00-08:00. Not chilled.
# CAFE: the CST handbook example (10 shops x 2 EUP before 07:00, 30 % chilled, 200 kg/EUP),
#   placed on real bakery locations in Kreis 1 (chain is hypothetical).


def build():
    out = []
    for oid, lat, lon, q, kind, name, addr, oh in POIS:
        base = dict(lat=lat, lon=lon, kreis=1, quarter=q, osm_ref=oid, site_id=oid, address=addr)
        if kind in ("pharmacy", "chemist"):
            eup = 1.0 if oid in PHARMA_BIG else 0.5
            out.append(dict(base, name=f"PHARMA {name}", shipper="PHARMA", segment=kind, eup_per_day=eup,
                            chilled_share=0.10 if kind == "pharmacy" else 0.0, eup_weight_kg=150,
                            window="05:00-07:30", opening_hours=oh))
        elif kind in ("post_office", "post_partner", "parcel_locker"):
            eup = 2.0 if kind == "post_office" else 0.5
            out.append(dict(base, name=f"POST {name}", shipper="POST", segment=kind, eup_per_day=eup,
                            chilled_share=0.0, eup_weight_kg=250, window="05:00-08:00", opening_hours=oh))
        elif kind == "bakery":
            out.append(dict(base, name=f"CAFE {name}", shipper="CAFE", segment="cafe_bakery_shop", eup_per_day=2.0,
                            chilled_share=0.30, eup_weight_kg=200, window="05:00-07:00"))
    meta = dict(
        area="Zurich Kreis 1 (Altstadt): quarters Rathaus, Lindenhof, Hochschulen, City",
        source="OpenStreetMap via Overpass (overpass.osm.ch), 2026-12-05, (c) OSM contributors ODbL",
        tag="[OSM] locations; [ASSUMPTION] volumes, windows, weights, chilled shares (see build_customers.py)",
        eup_by_shipper={s: sum(c["eup_per_day"] for c in out if c["shipper"] == s) for s in ("PHARMA", "POST", "CAFE")},
        stops_by_shipper={s: sum(1 for c in out if c["shipper"] == s) for s in ("PHARMA", "POST", "CAFE")},
    )
    json.dump(dict(_meta=meta, customers=out), open(HERE / "customers_kreis1.json", "w"), indent=1)
    return meta


if __name__ == "__main__":
    print(json.dumps(build(), indent=1))
