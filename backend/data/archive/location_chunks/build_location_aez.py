#!/usr/bin/env python3
"""frg2024_locations.csv (5 start locations, user list) -> frg2024_location_aez.csv + frg2024_rag_part5.jsonl.
AEZ comes from the BARC AEZ polygons (aez_lookup.py), not from FRG-2024 text. FRG names/numbers are used for display."""
import csv, json
from aez_lookup import lookup
SRC = ("BARC 'major_aez' shapefile (user-supplied; .shp/.dbf dated 2002-11-26); no .prj, WGS84 lon/lat assumed; "
       "coordinates are approximate upazila centres from the user's list, not field positions")
guide = {int(r["aez_no"]): r["aez_name"] for r in csv.DictReader(open("frg2024_aez.csv", encoding="utf-8"))}
rows, docs = [], []
for L in csv.DictReader(open("frg2024_locations.csv", encoding="utf-8")):
    lat, lon = float(L["Approx. latitude"]), float(L["Approx. longitude"])
    r = lookup(lat, lon)
    nb = r.get("neighbor", "")
    nb_no = str(nb).split(" ", 1)[0] if nb else ""
    rows.append(dict(location_id=L["location_id"], upazila=L["Upazila"], latitude=lat, longitude=lon,
                     aez_no=r["aez_no"] if r["aez_no"] is not None else "", aez_name=guide.get(r["aez_no"], ""),
                     aez_status=r["status"], distance_to_polygon_edge_km=r.get("distance_to_polygon_edge_km", ""),
                     neighbor_aez=nb_no, neighbor_km=r.get("neighbor_km", ""), near_map_edge=r.get("near_map_edge", False), aez_source=SRC))
    if r["aez_no"] is None:
        txt = f"Location {L['location_id']}: {L['Upazila']} (approx lat {lat}, lon {lon}) is not inside an FRG zone on the AEZ map (status {r['status']}); do not assume a zone."
    else:
        a = r["aez_no"]
        txt = (f"Location {L['location_id']}: {L['Upazila']} upazila, approx lat {lat}, lon {lon}. On the BARC AEZ map this point is in "
               f"AEZ {a} {guide[a]}.")
        if r["status"] == "near_boundary":
            txt += (f" It is only {r['distance_to_polygon_edge_km']} km from the zone edge and the neighbouring map zone is {nb} "
                    f"({r['neighbor_km']} km away), so confirm the field's own position before relying on this zone.")
        if r.get("near_map_edge"):
            txt += (f" The point is {r['distance_to_polygon_edge_km']} km from the zone's edge (coast, border or an uncovered strip); the next map zone, "
                    f"{r['nearest_other_zone']}, is {r['nearest_other_zone_km']} km away.")
        txt += (" The zone comes from the map, not from FRG-2024 text; the coordinates are an approximate upazila centre, not a field position. "
                f"Land types, soil status and rice doses for AEZ {a} are in the aez-{a:02d} profile and the Chapter 8 patterns.")
    docs.append(dict(id=f"location-{L['location_id'].lower()}", type="location_aez", text=txt,
                     metadata=dict(source="BARC AEZ map + user location list", location_id=L["location_id"],
                                   upazila=L["Upazila"], aez=r["aez_no"], aez_status=r["status"], neighbor_aez=nb_no or None)))
docs.append(dict(id="aez-from-coordinates", type="method",
    text=("How the AEZ is found: the user's latitude/longitude is placed on the BARC AEZ map (30 zones, same numbers and names as FRG-2024 plus "
          "map-only classes 41 Urban, 42 Kaptai Lake, 43 Waterbodies, 44 Reserved Forest). A zone is given only when the point is inside zones 1-30. "
          "If another map zone is within 1 km (near_boundary) the answer names the neighbouring zone and asks the user to confirm; if only the map edge (coast, border, uncovered strip) is within 1 km the zone is given with a near_map_edge note. "
          "If the point is in class 41-44 or outside the map, no zone is given; the nearest zone is only a suggestion. "
          "Map limits: no .prj file (WGS84 assumed), file dated 2002, small scale, so boundaries are approximate; zone areas on the map differ from the "
          "guide's printed areas by more than 10% for AEZ 2, 6, 7, 10, 13, 16, 18, 23, 29, 30. The map does not give the field's land type (highland/medium/lowland); ask the user."),
    metadata=dict(source="dataset notes")))
with open("frg2024_location_aez.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
with open("frg2024_rag_part5.jsonl", "w", encoding="utf-8") as fh:
    for d in docs: fh.write(json.dumps(d, ensure_ascii=False) + "\n")
for r in rows: print(r["location_id"], r["aez_no"], r["aez_status"], r["distance_to_polygon_edge_km"], r["neighbor_aez"])
