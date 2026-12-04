#!/usr/bin/env python3
"""One-time: BARC 'major_aez' shapefile -> aez_map/aez_polygons.geojson (repaired, 6-decimal coordinates).
Usage: python3 build_aez_map.py <path/to/major_aez (no extension)>
Needs: pyshp, shapely>=2.  Reads the shapefile as data only.
Source: user-supplied major_aez.zip (BARC, as stated by the user). .shp/.dbf dated 2002-11-26, index files 2015-01-08.
No .prj in the zip: coordinates are degrees; WGS84 lon/lat is ASSUMED (see LIMITATIONS.md)."""
import sys, json, shapefile
from shapely.geometry import shape, mapping, MultiPolygon
from shapely import make_valid, set_precision
def polys(g):
    if g.geom_type == "Polygon": return [g]
    if g.geom_type in ("MultiPolygon", "GeometryCollection"):
        out = []
        for p in g.geoms: out += polys(p)
        return out
    return []
r = shapefile.Reader(sys.argv[1])
feats, repaired = [], []
for rec, s in zip(r.records(), r.shapes()):
    g = shape(s.__geo_interface__)
    if not g.is_valid:
        repaired.append(int(rec["MAJOR_AEZ"])); g = make_valid(g)
    g = set_precision(g, 1e-6)
    if not g.is_valid: g = make_valid(g)
    ps = polys(g)
    g = ps[0] if len(ps) == 1 else MultiPolygon(ps)
    feats.append({"type": "Feature",
                  "properties": {"aez_no": int(rec["MAJOR_AEZ"]), "aez_name": rec["AEZ_NAME"],
                                 "kind": "aez" if 1 <= int(rec["MAJOR_AEZ"]) <= 30 else "non_agricultural_class"},
                  "geometry": mapping(g)})
json.dump({"type": "FeatureCollection", "features": feats,
           "note": "BARC major_aez shapefile; WGS84 lon/lat assumed (no .prj). IDs 41-44 are not FRG-2024 AEZs."},
          open("aez_map/aez_polygons.geojson", "w"), separators=(",", ":"))
print(len(feats), "features; repaired:", repaired)
