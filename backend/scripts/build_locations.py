#!/usr/bin/env python
"""Build the single canonical locations file: data/reference/locations.csv

Inputs
  data/raw/locations_input.csv   the user's list (requested latitude/longitude)
  data/weather/*_fao56.csv       Open-Meteo downloads (their grid-cell centre and elevation)
  data/reference/geo/aez_polygons.geojson  via agri.domain.aez.lookup
  data/reference/frg/frg2024_aez.csv       zone names

Why this file exists: the requested coordinates, the weather grid cell and the AEZ were kept in
three different places (a hard-coded list in data_fetch.py, location.csv, and an archived FRG
file). Weather rows are stored at the Open-Meteo grid centre (up to ~6 km from the requested
point), so both coordinates and the offset are recorded, and the AEZ is looked up at BOTH points
so a grid cell that falls in another zone is visible.

Run:  .venv/bin/python scripts/build_locations.py
"""
import csv
import glob
import os
import sys

from pyproj import Geod

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
from agri.domain.aez import lookup  # noqa: E402

GEOD = Geod(ellps="WGS84")
SRC = "BARC major_aez map (2002-dated, no .prj; WGS84 assumed); zone comes from the map, not the FRG text"


def read(path):
    with open(path, newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def main():
    zones = {int(r["aez_no"]): r["aez_name"] for r in read(f"{ROOT}/data/reference/frg/frg2024_aez.csv")}
    rows = []
    for L in read(f"{ROOT}/data/raw/locations_input.csv"):
        lid = L["location_id"]
        lat, lon = float(L["Approx. latitude"]), float(L["Approx. longitude"])
        files = sorted(glob.glob(f"{ROOT}/data/weather/{lid}_*_fao56.csv"))
        grid = {"weather_grid_latitude": "", "weather_grid_longitude": "", "weather_grid_offset_km": "",
                "elevation_m": "", "weather_file": "", "weather_start": "", "weather_end": ""}
        g_lat = g_lon = None
        if files:
            data = read(files[0])
            g_lat, g_lon = float(data[0]["latitude"]), float(data[0]["longitude"])
            off = GEOD.inv(lon, lat, g_lon, g_lat)[2] / 1000
            grid = {"weather_grid_latitude": g_lat, "weather_grid_longitude": g_lon,
                    "weather_grid_offset_km": round(off, 2), "elevation_m": data[0]["elevation_m"],
                    "weather_file": os.path.basename(files[0]), "weather_start": data[0]["time"],
                    "weather_end": data[-1]["time"]}
        a = lookup(lat, lon)
        nb = a.get("neighbor", "")
        nb_no, _, nb_name = nb.partition(" ")
        ag = lookup(g_lat, g_lon) if g_lat is not None else {}
        rows.append({
            "location_id": lid, "division": L["Division"], "district": L["District"], "upazila": L["Upazila"],
            "latitude": lat, "longitude": lon, **grid,
            "aez_no": a["aez_no"] if a["aez_no"] is not None else "",
            "aez_name": zones.get(a["aez_no"], ""),
            "aez_status": a["status"],
            "aez_distance_to_edge_km": a.get("distance_to_polygon_edge_km", ""),
            "aez_neighbor_no": nb_no, "aez_neighbor_name": nb_name, "aez_neighbor_km": a.get("neighbor_km", ""),
            "aez_at_weather_grid": ag.get("aez_no", "") if ag.get("aez_no") is not None else "",
            "aez_same_at_grid": (ag.get("aez_no") == a["aez_no"]) if ag else "",
            "aez_source": SRC,
        })
    out = f"{ROOT}/data/reference/locations.csv"
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(r["location_id"], r["upazila"], "AEZ", r["aez_no"], r["aez_status"], "grid offset km", r["weather_grid_offset_km"],
              "same zone at grid:", r["aez_same_at_grid"])


if __name__ == "__main__":
    main()
