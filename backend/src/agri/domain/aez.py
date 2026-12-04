#!/usr/bin/env python3
"""lat/lon -> FRG-2024 agro-ecological zone (AEZ), using the BARC 'major_aez' polygons in data/reference/geo/aez_polygons.geojson.

    from agri.domain.aez import lookup
    lookup(24.58, 90.39)   # Trishal  -> aez_no 9, status 'ok'

Needs: shapely>=2, pyproj.  CLI:  python -m agri.domain.aez <lat> <lon>

Design rules (so the answer is never silently wrong):
  * aez_no is returned ONLY when status == 'ok' (point inside AEZ 1-30).
  * status 'near_boundary'   : inside an AEZ but another map polygon (zone or class 41-44) is within `boundary_km`
                               (default 1 km); aez_no is still given, `neighbor` names it. Ask the user to confirm.
  * status 'ok' + near_map_edge: the zone edge is within `boundary_km` (coast, border or an uncovered strip) but no other
                               zone is that close; `nearest_other_zone` says how far the next zone is.
  * status 'non_agricultural': point is inside class 41 Urban / 42 Kaptai Lake / 43 Waterbodies / 44 Reserved Forest.
                               aez_no is None; `nearest_aez` and `nearest_aez_km` are suggestions only.
  * status 'outside_map'     : not inside any polygon; same suggestion fields.
  * status 'check_lat_lon'   : values look swapped or are outside Bangladesh.
The map has no .prj in the supplied zip; WGS84 lon/lat is ASSUMED. Boundaries of a 2002-dated small-scale map are approximate."""
import json
import math
import sys

from pyproj import Geod
from shapely.geometry import Point, shape
from shapely.ops import nearest_points

from agri.paths import REFERENCE_DIR

_GEOD = Geod(ellps="WGS84")
_FEATS = None
# Bangladesh bounding box, with a margin
_LAT = (20.0, 27.0)
_LON = (87.5, 93.0)


def _load():
    global _FEATS
    if _FEATS is None:
        with open(REFERENCE_DIR / "geo" / "aez_polygons.geojson", encoding="utf-8") as fh:
            fc = json.load(fh)
        _FEATS = [(f["properties"]["aez_no"], f["properties"]["aez_name"], f["properties"]["kind"], shape(f["geometry"]))
                  for f in fc["features"]]
    return _FEATS


def _km(p, g):
    """Geodesic distance (km) from point p to polygon g (0 if inside)."""
    if g.covers(p):
        return 0.0
    q = nearest_points(p, g)[1]
    return _GEOD.inv(p.x, p.y, q.x, q.y)[2] / 1000.0


def _km_to_edge(p, g):
    q = nearest_points(p, g.boundary)[1]
    return _GEOD.inv(p.x, p.y, q.x, q.y)[2] / 1000.0


def lookup(lat, lon, boundary_km=1.0):
    try:
        lat, lon = float(lat), float(lon)
    except (TypeError, ValueError):
        return {"status": "check_lat_lon", "aez_no": None, "message": "lat/lon must be numbers"}
    if math.isnan(lat) or math.isnan(lon):
        return {"status": "check_lat_lon", "aez_no": None, "message": "lat/lon must be numbers"}
    if not (_LAT[0] <= lat <= _LAT[1] and _LON[0] <= lon <= _LON[1]):
        swapped = _LAT[0] <= lon <= _LAT[1] and _LON[0] <= lat <= _LON[1]
        return {"status": "check_lat_lon", "aez_no": None, "lat": lat, "lon": lon,
                "message": ("lat and lon look swapped (latitude first, then longitude)" if swapped
                            else "point is outside Bangladesh")}
    feats = _load()
    p = Point(lon, lat)
    hits = [f for f in feats if f[3].covers(p)]
    out = {"lat": lat, "lon": lon, "aez_no": None, "aez_name": None}
    if hits:
        # prefer a real AEZ (1-30) if a point sits exactly on a shared edge
        hits.sort(key=lambda f: (f[2] != "aez", f[0]))
        no, name, kind, g = hits[0]
        if kind != "aez":
            na = _nearest_aez(p, feats)
            out.update(status="non_agricultural", map_class=no, map_class_name=name, **na)
            return out
        edge_km = _km_to_edge(p, g)
        nb = min(((f, _km(p, f[3])) for f in feats if f[0] != no), key=lambda x: x[1])
        out.update(aez_no=no, aez_name=name, distance_to_polygon_edge_km=round(edge_km, 3))
        if nb[1] < boundary_km:
            out.update(status="near_boundary", neighbor=f"{nb[0][0]} {nb[0][1]}", neighbor_km=round(nb[1], 3))
        else:
            out["status"] = "ok"
            if edge_km < boundary_km:   # close to the coast, border or an uncovered strip, but no other zone within boundary_km
                out["near_map_edge"] = True
                out["nearest_other_zone"] = f"{nb[0][0]} {nb[0][1]}"
                out["nearest_other_zone_km"] = round(nb[1], 3)
        return out
    out.update(status="outside_map", **_nearest_aez(p, feats))
    return out


def _nearest_aez(p, feats):
    best = min(((f, _km(p, f[3])) for f in feats if f[2] == "aez"), key=lambda x: x[1])
    return {"nearest_aez": best[0][0], "nearest_aez_name": best[0][1], "nearest_aez_km": round(best[1], 3),
            "note": "suggestion only; confirm with the user before using"}


if __name__ == "__main__":
    print(json.dumps(lookup(sys.argv[1], sys.argv[2]), indent=2, ensure_ascii=False))
