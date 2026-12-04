import argparse
import csv
import os
from pathlib import Path
import requests
import pandas as pd
import numpy as np
import time

MAX_RETRIES      = 5    # maximum attempts per location
RETRY_DELAY      = 50   # base delay (s) after a 429; doubles each retry (exponential backoff)
REQUEST_GAP      = 20   # seconds to wait between successful location downloads
COLD_START_DELAY = 10   # seconds to wait before the very first API call

# =============================================================================
# CONFIGURATION: locations are NOT hard-coded here any more.
# The single source is data/raw/locations_input.csv (location_id, Division, District, Upazila,
# Approx. latitude, Approx. longitude). Add a row there, run this script, then run
# scripts/build_locations.py to refresh data/reference/locations.csv.
# elevation_m is filled automatically from the API response.
# =============================================================================
ROOT = Path(__file__).resolve().parents[1]
LOCATIONS_INPUT = ROOT / "data" / "raw" / "locations_input.csv"
OUTPUT_DIR = ROOT / "data" / "weather"


def load_locations() -> list[dict]:
    with open(LOCATIONS_INPUT, newline="", encoding="utf-8-sig") as fh:
        return [
            {
                "location_id": r["location_id"],
                "division": r["Division"],
                "district": r["District"],
                "upazila": r["Upazila"],
                "latitude": float(r["Approx. latitude"]),
                "longitude": float(r["Approx. longitude"]),
            }
            for r in csv.DictReader(fh)
        ]


LOCATIONS = load_locations()

API_URL    = "https://archive-api.open-meteo.com/v1/archive"
START_DATE = "2015-01-01"
END_DATE   = "2025-12-31"

DAILY_VARS = [
    "temperature_2m_max",
    "temperature_2m_min",
    "relative_humidity_2m_max",
    "relative_humidity_2m_min",
    "relative_humidity_2m_mean",
    "precipitation_sum",
    "shortwave_radiation_sum",
    "wind_speed_10m_mean",
    "wind_speed_10m_max",
    "et0_fao_evapotranspiration",
]

# Leading columns in every saved CSV
META_COLS = [
    "location_id", "division", "district", "upazila",
    "latitude", "longitude", "elevation_m", "time", "julian_day",
]


# =============================================================================
# MODULE 1 -- fetch_weather
# Handles HTTP request + rate-limit retry logic.
# =============================================================================
def fetch_weather(lat: float, lon: float, start: str, end: str):
    """
    Fetch daily weather data from Open-Meteo for one coordinate.
    Retries up to MAX_RETRIES times on HTTP 429 responses.

    Returns the parsed JSON dict on success, or None on persistent failure.
    """
    params = {
        "latitude":        lat,
        "longitude":       lon,
        "start_date":      start,
        "end_date":        end,
        "daily":           DAILY_VARS,
        "wind_speed_unit": "ms",
        "timezone":        "Asia/Dhaka",
        "models":          "era5_seamless",
    }

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = requests.get(API_URL, params=params, timeout=60)
            if response.status_code == 429:
                # Exponential backoff: 30s, 60s, 120s, 240s, ...
                wait = RETRY_DELAY * (2 ** (attempt - 1))
                print(f"  429 rate-limit (attempt {attempt}/{MAX_RETRIES})."
                      f" Waiting {wait}s before retry ...")
                time.sleep(wait)
                continue
            response.raise_for_status()
            return response.json()
        except requests.RequestException as exc:
            wait = RETRY_DELAY * (2 ** (attempt - 1))
            print(f"  ERROR (attempt {attempt}/{MAX_RETRIES}): {exc}")
            if attempt < MAX_RETRIES:
                print(f"  Retrying in {wait}s ...")
                time.sleep(wait)

    return None  # all retries exhausted


# =============================================================================
# MODULE 2 -- compute_fao56_et0
# Pure FAO-56 Penman-Monteith calculation; no I/O.
# =============================================================================
def compute_fao56_et0(df: pd.DataFrame, lat_deg: float, z_elev: float) -> pd.Series:
    """
    Compute daily FAO-56 reference ET0 (mm/day) from Open-Meteo columns.

    Parameters
    ----------
    df      : DataFrame with weather columns + a 'julian_day' column.
    lat_deg : Site latitude in decimal degrees.
    z_elev  : Site elevation in metres above sea level.

    Returns
    -------
    pd.Series of ET0 values (mm/day).
    """
    T_max  = df["temperature_2m_max"]
    T_min  = df["temperature_2m_min"]
    T_mean = (T_max + T_min) / 2.0

    # Saturation vapor pressure (kPa)
    e_o_Tmax = 0.6108 * np.exp((17.27 * T_max) / (T_max + 237.3))
    e_o_Tmin = 0.6108 * np.exp((17.27 * T_min) / (T_min + 237.3))
    e_s      = (e_o_Tmax + e_o_Tmin) / 2.0

    # Actual vapor pressure (kPa) -- RH_max & RH_min method
    RH_max = df["relative_humidity_2m_max"]
    RH_min = df["relative_humidity_2m_min"]
    e_a    = (e_o_Tmin * (RH_max / 100.0) + e_o_Tmax * (RH_min / 100.0)) / 2.0

    # Slope of vapor pressure curve (kPa/degC)
    e_o_Tmean = 0.6108 * np.exp((17.27 * T_mean) / (T_mean + 237.3))
    Delta      = (4098.0 * e_o_Tmean) / ((T_mean + 237.3) ** 2)

    # Atmospheric pressure (kPa) & psychrometric constant
    P     = 101.3 * (((293.0 - 0.0065 * z_elev) / 293.0) ** 5.26)
    gamma = 0.000665 * P

    # Wind speed at 2 m height (from 10 m measurement)
    u_2 = df["wind_speed_10m_mean"] * (4.87 / np.log(67.8 * 10.0 - 5.42))

    # Net radiation (MJ/m2/day)
    phi     = np.radians(lat_deg)
    J       = df["julian_day"]
    d_r     = 1.0 + 0.033 * np.cos((2.0 * np.pi / 365.0) * J)
    delta   = 0.409 * np.sin((2.0 * np.pi / 365.0) * J - 1.39)
    omega_s = np.arccos(-np.tan(phi) * np.tan(delta))

    G_sc = 0.0820  # solar constant (MJ/m2/min)
    R_a  = ((24.0 * 60.0) / np.pi) * G_sc * d_r * (
        omega_s * np.sin(phi) * np.sin(delta)
        + np.cos(phi) * np.cos(delta) * np.sin(omega_s)
    )
    R_so = (0.75 + 2e-5 * z_elev) * R_a   # clear-sky solar radiation
    R_s  = df["shortwave_radiation_sum"]   # measured solar radiation
    R_ns = (1.0 - 0.23) * R_s             # net shortwave radiation

    sigma        = 4.903e-9  # Stefan-Boltzmann constant (MJ/m2/K4/day)
    T_max_K      = T_max + 273.16
    T_min_K      = T_min + 273.16
    rs_rso_ratio = np.clip(R_s / R_so, 0.3, 1.0)  # clamped per FAO-56 rule
    R_nl = (
        sigma
        * ((T_max_K**4 + T_min_K**4) / 2.0)
        * (0.34 - 0.14 * np.sqrt(e_a))
        * (1.35 * rs_rso_ratio - 0.35)
    )

    R_n = R_ns - R_nl
    G   = 0.0  # daily soil heat flux ~= 0

    # Penman-Monteith FAO-56 governing equation
    et0 = (
        0.408 * Delta * (R_n - G)
        + gamma * (900.0 / (T_mean + 273.0)) * u_2 * (e_s - e_a)
    ) / (Delta + gamma * (1.0 + 0.34 * u_2))

    return et0


# =============================================================================
# MODULE 3 -- build_dataframe
# Converts raw API JSON into a structured, column-ordered DataFrame.
# =============================================================================
def build_dataframe(raw: dict, loc: dict) -> pd.DataFrame:
    """
    Convert a raw Open-Meteo JSON response into a tidy DataFrame with
    location metadata columns and a computed custom_et0_mm column.

    Parameters
    ----------
    raw : Parsed JSON dict from fetch_weather().
    loc : Location entry dict from LOCATIONS.

    Returns
    -------
    pd.DataFrame ready for CSV export.
    """
    lat_deg = raw["latitude"]
    lon_deg = raw["longitude"]
    z_elev  = raw["elevation"]

    df = pd.DataFrame(raw["daily"])
    df["julian_day"] = pd.to_datetime(df["time"]).dt.dayofyear

    # Attach location metadata
    df["location_id"] = loc["location_id"]
    df["division"]    = loc["division"]
    df["district"]    = loc["district"]
    df["upazila"]     = loc["upazila"]
    df["latitude"]    = lat_deg
    df["longitude"]   = lon_deg
    df["elevation_m"] = z_elev

    # Compute custom FAO-56 ET0
    df["custom_et0_mm"] = compute_fao56_et0(df, lat_deg, z_elev)

    # Reorder columns: metadata first, then weather & ET0 data
    data_cols = [c for c in df.columns if c not in META_COLS]
    return df[META_COLS + data_cols]


# =============================================================================
# MODULE 4 -- save_location_csv
# Handles all file I/O for a single location output.
# =============================================================================
def save_location_csv(df: pd.DataFrame, loc_id: str, start: str, end: str) -> str:
    """
    Save a location DataFrame to its own CSV file.
    Filename pattern: <loc_id>_<start_year>_<end_year>_fao56.csv
    Returns the filename that was written.
    """
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    filename = str(OUTPUT_DIR / f"{loc_id}_{start[:4]}_{end[:4]}_fao56.csv")
    df.to_csv(filename, index=False)
    return filename


# =============================================================================
# MODULE 5 -- process_location
# Ties modules 1-4 together for a single location.
# =============================================================================
def process_location(loc: dict, force: bool = False):
    """
    Fetch weather, compute ET0, save CSV, and report progress for one location.

    Parameters
    ----------
    loc   : Location entry dict from LOCATIONS.
    force : If True, re-download even if the CSV already exists on disk.

    Returns
    -------
    The DataFrame on success, or None if fetching failed.
    Loads from disk (no API call) if the CSV exists and force=False.
    """
    loc_id   = loc["location_id"]
    filename = str(OUTPUT_DIR / f"{loc_id}_{START_DATE[:4]}_{END_DATE[:4]}_fao56.csv")

    print(f"\n[{loc_id}]  {loc['upazila']}, {loc['district']} -- {loc['division']}")

    # ---- Skip if already downloaded ----
    if not force and os.path.exists(filename):
        df = pd.read_csv(filename)
        print(f"  SKIPPED (already exists) -- loaded {len(df):,} rows from {filename}")
        return df

    # ---- Fetch from API ----
    raw = fetch_weather(loc["latitude"], loc["longitude"], START_DATE, END_DATE)
    if raw is None:
        print(f"  FAILED -- all {MAX_RETRIES} fetch attempts exhausted.")
        return None

    df       = build_dataframe(raw, loc)
    filename = save_location_csv(df, loc_id, START_DATE, END_DATE)

    print(f"  OK   {len(df):,} rows  |  elev = {raw['elevation']} m  "
          f"|  lat = {raw['latitude']:.4f}, lon = {raw['longitude']:.4f}")
    print(f"  CSV  -> {filename}")
    return df


# =============================================================================
# MAIN -- orchestrates all locations
# =============================================================================
def main():
    parser = argparse.ArgumentParser(
        description="Download Open-Meteo weather data and compute FAO-56 ET0."
    )
    parser.add_argument(
        "--force", action="store_true",
        help="Re-download even if the CSV already exists on disk.",
    )
    parser.add_argument(
        "--location", metavar="ID",
        help=("Fetch only this one location ID (e.g. --location BD-MYM-01). "
              "Use this to avoid rate-limiting: run once per location "
              "and wait ~60s between runs."),
    )
    args = parser.parse_args()

    # Determine which locations to process this run
    targets = LOCATIONS
    if args.location:
        targets = [l for l in LOCATIONS if l["location_id"] == args.location]
        if not targets:
            valid = ", ".join(l["location_id"] for l in LOCATIONS)
            print(f"ERROR: '{args.location}' not found. Valid IDs: {valid}")
            return

    already_done = [
        loc["location_id"] for loc in targets
        if os.path.exists(
            f"{loc['location_id']}_{START_DATE[:4]}_{END_DATE[:4]}_fao56.csv"
        )
    ]
    pending = [
        loc for loc in targets
        if loc["location_id"] not in already_done or args.force
    ]

    print(f"Locations total : {len(LOCATIONS)}  |  In this run: {len(targets)}")
    print(f"Already on disk : {len(already_done)}"
          f"  ({', '.join(already_done) if already_done else 'none'})")
    print(f"To download     : {len(pending)}"
          f"{' (--force active)' if args.force else ''}")
    print(f"Date range      : {START_DATE} -> {END_DATE}")
    print(f"Retry settings  : {MAX_RETRIES} retries | {REQUEST_GAP}s gap"
          f" | exponential backoff (base {RETRY_DELAY}s)")
    print("=" * 60)

    if not pending:
        print("Nothing to download. Use --force to re-download existing files.")
        return

    # Brief warm-up only when we know API calls are needed
    print(f"Waiting {COLD_START_DELAY}s before first API call ...")
    time.sleep(COLD_START_DELAY)

    results   = []
    succeeded = []
    failed    = []
    skipped   = []

    for i, loc in enumerate(targets):
        loc_id   = loc["location_id"]
        filename = f"{loc_id}_{START_DATE[:4]}_{END_DATE[:4]}_fao56.csv"
        will_fetch = args.force or not os.path.exists(filename)

        df = process_location(loc, force=args.force)

        if df is not None:
            results.append(df)
            if will_fetch:
                succeeded.append(loc_id)
            else:
                skipped.append(loc_id)
        else:
            failed.append(loc_id)

        # Only pause when the next location also needs an API call
        if will_fetch and i < len(targets) - 1:
            remaining = targets[i + 1:]
            more_api = args.force or any(
                not os.path.exists(
                    f"{r['location_id']}_{START_DATE[:4]}_{END_DATE[:4]}_fao56.csv"
                )
                for r in remaining
            )
            if more_api:
                print(f"  Waiting {REQUEST_GAP}s before next request ...")
                time.sleep(REQUEST_GAP)

    # ---- Summary ----
    print(f"\n{'=' * 60}")
    print("Done.")
    if succeeded:
        print(f"  Downloaded : {', '.join(succeeded)}")
    if skipped:
        print(f"  Skipped    : {', '.join(skipped)}  (CSV already exists)")
    if failed:
        print(f"  Failed     : {', '.join(failed)}")

    # Show what's still missing across ALL locations and the next command to run
    all_missing = [
        loc["location_id"] for loc in LOCATIONS
        if not os.path.exists(
            f"{loc['location_id']}_{START_DATE[:4]}_{END_DATE[:4]}_fao56.csv"
        )
    ]
    if all_missing:
        print(f"\nStill missing  : {', '.join(all_missing)}")
        print(f"  Next command : python data_fetch.py --location {all_missing[0]}")
    else:
        total_rows = sum(len(d) for d in results)
        print(f"\nAll {len(LOCATIONS)} locations on disk."
              f" Total rows : {total_rows:,}")
        if results:
            print("\nSample validation (Custom ET0 vs Open-Meteo ET0):")
            print(results[0][["location_id", "time", "custom_et0_mm",
                               "et0_fao_evapotranspiration"]].head(5).to_string(index=False))


if __name__ == "__main__":
    main()

