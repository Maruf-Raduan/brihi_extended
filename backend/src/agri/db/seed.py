"""Seeding: load the reference CSVs under data/ into PostgreSQL with plain SQL upserts.

Each seed is idempotent: rows are upserted on their natural key; rows that are no longer in the
source file are pruned from tables nothing else points at. seed_history stores a checksum of the
source files, so unchanged seeds are skipped unless --force is given.
"""
from __future__ import annotations

import csv
import hashlib
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

import psycopg

from agri.paths import REFERENCE_DIR, WEATHER_DIR

SEED_VERSION = "1"  # bump to force every seed to re-run


# ---------------------------------------------------------------- value helpers
def s(v):
    v = (v or "").strip()
    return v or None


def n(v):
    v = (v or "").strip()
    return None if v in ("", "-", "NA") else Decimal(v)


def i(v):
    d = n(v)
    return None if d is None else int(d)


def b(v):
    v = (v or "").strip().lower()
    return {"true": True, "false": False, "": None}[v]


def read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def mapped(path: Path, spec: dict[str, tuple[str, Callable]]) -> list[dict]:
    """spec: db_column -> (csv_header, converter)."""
    return [{col: conv(r[src]) for col, (src, conv) in spec.items()} for r in read_csv(path)]


# ---------------------------------------------------------------- upsert
def upsert(conn: psycopg.Connection, table: str, rows: list[dict], key: tuple[str, ...], prune: bool) -> int:
    if not rows:
        return 0
    cols = list(rows[0])
    update = [c for c in cols if c not in key]
    sql = (f"insert into {table} ({', '.join(cols)}) values ({', '.join(['%s'] * len(cols))}) "
           f"on conflict ({', '.join(key)}) do ")
    sql += ("update set " + ", ".join(f"{c} = excluded.{c}" for c in update)) if update else "nothing"
    with conn.cursor() as cur:
        cur.executemany(sql, [tuple(r[c] for c in cols) for r in rows])
        if prune:
            cur.execute(f"create temp table _seed_keys on commit drop as select {', '.join(key)} from {table} where false")
            cur.executemany(f"insert into _seed_keys ({', '.join(key)}) values ({', '.join(['%s'] * len(key))})",
                            [tuple(r[k] for k in key) for r in rows])
            cond = " and ".join(f"k.{k} = t.{k}" for k in key)
            cur.execute(f"delete from {table} t where not exists (select 1 from _seed_keys k where {cond})")
    return len(rows)


@dataclass(frozen=True)
class Seed:
    name: str
    table: str
    key: tuple[str, ...]
    sources: tuple[Path, ...]
    rows: Callable[[], list[dict]]
    prune: bool = True


F = REFERENCE_DIR / "frg"
B = REFERENCE_DIR / "brri"
IRR = REFERENCE_DIR / "irrigation"


def _age(text: str | None):
    nums = [int(x) for x in re.findall(r"\d+", text or "")]
    return (min(nums), max(nums)) if nums else (None, None)


def _seasons():
    out = []
    for r in read_csv(B / "variety_seasons.csv"):
        lo, hi = _age(r["seedling_age_days"])
        out.append({"variety_id": r["variety_id"], "suitable_area": s(r["suitable_area"]),
                    "planting_window": s(r["planting_window"]), "sowing_window": s(r["sowing_window"]),
                    "transplanting_window": s(r["transplanting_window"]), "seedling_age_text": s(r["seedling_age_days"]),
                    "seedling_age_min_days": lo, "seedling_age_max_days": hi, "land_type": s(r["land_type"]),
                    "cropping_pattern": s(r["cropping_pattern"]), "source_url": s(r["source_url"])})
    return out


def _suitability():
    rows = read_csv(B / "variety_location_suitability.csv")
    loc_cols = [c for c in rows[0] if c.startswith("BD-")]
    return [{"variety_id": r["variety_id"], "location_id": c, "suitability": r[c]} for r in rows for c in loc_cols]


def _weather():
    out = []
    for p in sorted(WEATHER_DIR.glob("*_fao56.csv")):
        for r in read_csv(p):
            out.append({
                "location_id": r["location_id"], "obs_date": r["time"], "julian_day": int(r["julian_day"]),
                "temperature_2m_max": n(r["temperature_2m_max"]), "temperature_2m_min": n(r["temperature_2m_min"]),
                "relative_humidity_2m_max": n(r["relative_humidity_2m_max"]),
                "relative_humidity_2m_min": n(r["relative_humidity_2m_min"]),
                "relative_humidity_2m_mean": n(r["relative_humidity_2m_mean"]),
                "precipitation_sum": n(r["precipitation_sum"]), "shortwave_radiation_sum": n(r["shortwave_radiation_sum"]),
                "wind_speed_10m_mean": n(r["wind_speed_10m_mean"]), "wind_speed_10m_max": n(r["wind_speed_10m_max"]),
                "et0_open_meteo": n(r["et0_fao_evapotranspiration"]), "et0_custom_mm": n(r["custom_et0_mm"]),
            })
    return out


def _simple(name, table, key, path, spec, prune=True):
    return Seed(name, table, key, (path,), lambda: mapped(path, spec), prune)


SEEDS: list[Seed] = [
    _simple("aez", "aez", ("aez_no",), F / "frg2024_aez.csv", {
        "aez_no": ("aez_no", i), "aez_name": ("aez_name", s), "area_ha": ("area_ha", i),
        "listed_district_area_vs_total": ("listed_district_area_vs_total", n), "source_book_page": ("source_book_page", s)}, prune=False),
    _simple("aez_land_types", "aez_land_types", ("aez_no", "land_type"), F / "frg2024_aez_land_types.csv", {
        "aez_no": ("aez_no", i), "aez_name": ("aez_name", s), "land_type": ("land_type", s),
        "extent_pct": ("extent_pct", n), "source_book_page": ("source_book_page", s)}),
    _simple("aez_soil_status", "aez_soil_status", ("aez_no", "land_type"), F / "aez_landtype_soil_status_full.csv", {
        "aez_no": ("aez_no", i), "land_type": ("land_type", s), "extent_pct": ("extent_pct", n),
        "status_source": ("status_source", s), "inferred_from": ("inferred_from", s), "soil_ph_range": ("soil_ph_range", s),
        "om": ("OM", s), "n": ("N", s), "p": ("P", s), "k": ("K", s), "s": ("S", s), "ca": ("Ca", s), "mg": ("Mg", s),
        "zn": ("Zn", s), "b": ("B", s), "source_book_page": ("source_book_page", s), "caveat": ("caveat", s)}),
    Seed("soil_classes", "soil_classes", ("soil_test_class",), (F / "frg2024_soil_classes.csv",),
         lambda: [{"soil_test_class": r["soil_test_class"], "percent_of_critical_limit": r["percent_of_critical_limit"],
                   "expected_crop_response": s(r["expected_crop_response"]), "source_book_page": s(r["source_book_page"]),
                   "sort_order": k + 1} for k, r in enumerate(read_csv(F / "frg2024_soil_classes.csv"))]),
    _simple("critical_limits", "critical_limits", ("nutrient",), F / "frg2024_critical_limits.csv", {
        "nutrient": ("nutrient", s), "unit": ("unit", s), "critical_limit": ("critical_limit", s),
        "extraction_method": ("extraction_method", s), "source_book_page": ("source_book_page", s)}),
    _simple("soil_test_interpretation", "soil_test_interpretation", ("nutrient", "applies_to", "soil_class"),
            F / "frg2024_soil_test_interpretation.csv", {
        "nutrient": ("nutrient", s), "applies_to": ("applies_to", s), "unit": ("unit", s), "soil_class": ("soil_class", s),
        "lower_value": ("lower", n), "upper_value": ("upper", n), "as_printed": ("as_printed", s),
        "source_book_page": ("source_book_page", s), "note": ("note", s)}),
    _simple("rice_dose_table", "rice_dose_table", ("table_id", "nutrient", "soil_class"), F / "frg2024_rice_dose_table.csv", {
        "table_id": ("table_id", s), "season": ("season", s), "yield_goal_t_ha": ("yield_goal_t_ha", n),
        "yield_goal_tolerance": ("yield_goal_tolerance", n), "nutrient": ("nutrient", s), "soil_class": ("soil_class", s),
        "dose_min_kg_ha": ("dose_min_kg_ha", n), "dose_max_kg_ha": ("dose_max_kg_ha", n), "dose_as_printed": ("dose_as_printed", s),
        "organic_fertilizer_t_ha_as_printed": ("organic_fertilizer_t_ha_as_printed", s),
        "source_book_page": ("source_book_page", s), "note": ("note", s)}),
    _simple("frg_dose_table_varieties", "frg_dose_table_varieties", ("table_id", "variety"), F / "frg2024_rice_varieties.csv", {
        "table_id": ("table_id", s), "season": ("season", s), "yield_goal_t_ha": ("yield_goal_t_ha", n), "variety": ("variety", s),
        "variety_type": ("variety_type", s), "also_listed_in": ("also_listed_in", s), "source_book_page": ("source_book_page", s)}),
    _simple("ch8_rice_patterns", "ch8_rice_patterns", ("pattern_id", "season", "crop"), F / "frg2024_ch8_rice_patterns.csv", {
        "pattern_id": ("pattern_id", s), "pattern": ("pattern", s), "aez_no": ("aez", i), "book_page": ("book_page", s), "season": ("season", s), "crop": ("crop", s),
        "yield_goal_t_ha": ("yield_goal_t_ha", n), "n_kg_ha": ("N_kg_ha", n), "p_kg_ha": ("P_kg_ha", n), "k_kg_ha": ("K_kg_ha", n),
        "s_kg_ha": ("S_kg_ha", n), "mg_kg_ha": ("Mg_kg_ha", n), "zn_kg_ha": ("Zn_kg_ha", n), "b_kg_ha": ("B_kg_ha", n),
        "of_t_ha_pattern": ("of_t_ha_pattern", lambda v: (v or "").strip()), "ocr_crosscheck": ("ocr_crosscheck", s)}),
    _simple("fertilizer_composition", "fertilizer_composition", ("fertilizer",), F / "frg2024_fertilizer_composition.csv", {
        "fertilizer": ("fertilizer", s), "formula": ("formula", s), "n_pct": ("N_pct", n), "p_pct": ("P_pct", n), "k_pct": ("K_pct", n),
        "s_pct": ("S_pct", n), "zn_pct": ("Zn_pct", n), "mn_pct": ("Mn_pct", n), "ca_pct": ("Ca_pct", n), "mg_pct": ("Mg_pct", n),
        "b_pct": ("B_pct", n), "mo_pct": ("Mo_pct", n), "source_book_page": ("source_book_page", s)}),
    _simple("conversion_factors", "conversion_factors", ("nutrient", "fertilizer"), F / "frg2024_conversion_factors.csv", {
        "nutrient": ("nutrient", s), "fertilizer": ("fertilizer", s), "multiply_by": ("multiply_by", n),
        "source_book_page": ("source_book_page", s), "note": ("note", s)}),
    _simple("organic_manure_composition", "organic_manure_composition", ("appendix", "material"),
            F / "frg2024_organic_manure_composition.csv", {
        "appendix": ("appendix", i), "material": ("material", s), "moisture_pct": ("moisture_pct", s), "n_pct": ("N_pct", s),
        "p_pct": ("P_pct", s), "k_pct": ("K_pct", s), "s_pct": ("S_pct", s), "source_book_page": ("source_book_page", s)}),
    _simple("organic_nutrient_supply", "organic_nutrient_supply", ("material",), F / "frg2024_organic_nutrient_supply.csv", {
        "material": ("material", s), "n_kg_per_t": ("N_kg_per_t", n), "p_kg_per_t": ("P_kg_per_t", n), "k_kg_per_t": ("K_kg_per_t", n),
        "source_book_page": ("source_book_page", s)}),
    _simple("regression_equations_rice", "regression_equations_rice", ("crop", "nutrient"), F / "frg2024_regression_equations_rice.csv", {
        "crop": ("crop", s), "nutrient": ("nutrient", s), "intercept_a": ("intercept_a", n), "slope_b": ("slope_b", n),
        "equation_as_printed": ("equation_as_printed", s), "source_book_page": ("source_book_page", s), "note": ("note", s)}),
    _simple("frg_rules", "frg_rules", ("id",), F / "frg2024_rules.csv", {
        "id": ("id", s), "season_or_crop": ("season_or_crop", s), "topic": ("topic", s),
        "rule_text": ("rule_text_en_paraphrased", s), "source_book_page": ("source_book_page", s)}),
    _simple("frg_ecosystems", "frg_ecosystems", ("ecosystem",), F / "frg2024_ecosystems.csv", {
        "ecosystem": ("ecosystem", s), "title": ("title", s), "summary": ("summary_paraphrased", s),
        "relevant_target_regions": ("relevant_target_regions", s), "delta_plan_region": ("delta_plan_region", s),
        "source_book_page": ("source_book_page", s)}),
    _simple("frg_limitations", "frg_limitations", ("id",), F / "frg2024_limitations.csv", {
        "id": ("id", s), "area": ("area", s), "limitation": ("limitation", s), "detail": ("detail", s),
        "impact": ("impact", s), "how_handled": ("how_handled", s)}),
    _simple("locations", "locations", ("location_id",), REFERENCE_DIR / "locations.csv", {
        "location_id": ("location_id", s), "division": ("division", s), "district": ("district", s), "upazila": ("upazila", s),
        "latitude": ("latitude", n), "longitude": ("longitude", n), "weather_grid_latitude": ("weather_grid_latitude", n),
        "weather_grid_longitude": ("weather_grid_longitude", n), "weather_grid_offset_km": ("weather_grid_offset_km", n),
        "elevation_m": ("elevation_m", n), "aez_no": ("aez_no", i), "aez_status": ("aez_status", s),
        "aez_distance_to_edge_km": ("aez_distance_to_edge_km", n), "aez_neighbor_no": ("aez_neighbor_no", i),
        "aez_neighbor_name": ("aez_neighbor_name", s), "aez_neighbor_km": ("aez_neighbor_km", n),
        "aez_at_weather_grid": ("aez_at_weather_grid", i), "aez_same_at_grid": ("aez_same_at_grid", b),
        "aez_source": ("aez_source", s)}, prune=False),
    _simple("varieties", "varieties", ("variety_id",), B / "rice_varieties.csv", {
        "variety_id": ("variety_id", s), "variety_name": ("variety_name", s), "variety_name_bn": ("variety_name_bn", s),
        "season": ("season", lambda v: v.strip() if (v or "").strip() in ("Aus", "Aman", "Boro") else None),
        "maturity_days": ("maturity_days", i), "yield_t_ha": ("yield_t_ha", n), "plant_height_cm": ("plant_height_cm", n),
        "source_url": ("source_url", s)}, prune=False),
    Seed("variety_seasons", "variety_seasons", ("variety_id",), (B / "variety_seasons.csv",), _seasons),
    _simple("variety_kc_stages", "variety_kc_stages", ("variety_id", "stage"), B / "rice_crop_coefficients.csv", {
        "variety_id": ("variety_id", s), "stage": ("stage", s), "kc_value": ("kc_value", n),
        "stage_length_days": ("stage_length_days", i), "source_type": ("source_type", s)}),
    _simple("variety_stress_tags", "variety_stress_tags", ("variety_id",), B / "variety_stress_tags.csv", {
        "variety_id": ("variety_id", s), "frg_dose_tier": ("frg_dose_tier", s), "suitable_area_bn": ("suitable_area_bn", s),
        **{c: (c, b) for c in ["salinity_tolerant", "drought_tolerant", "flood_tolerant", "tidal_suitable", "cold_tolerant",
                               "haor_suitable", "char_suitable", "hill_suitable", "general_all_region", "northern_region",
                               "southern_region", "eastern_region", "not_saline", "not_drought"]}}),
    Seed("variety_location_suitability", "variety_location_suitability", ("variety_id", "location_id"),
         (B / "variety_location_suitability.csv",), _suitability),
    _simple("soil_types", "soil_types", ("soil_type_id",), IRR / "soil_types.csv", {
        "soil_type_id": ("soil_type_id", s), "display_name": ("display_name", s),
        "percolation_min_mm_day": ("percolation_min_mm_day", n), "percolation_max_mm_day": ("percolation_max_mm_day", n),
        "percolation_typical_mm_day": ("percolation_typical_mm_day", n), "percolation_status": ("percolation_status", s),
        "percolation_note": ("percolation_note", s),
        "drainable_porosity": ("drainable_porosity", n), "source": ("source", s), "verified": ("verified", b)}, prune=False),
    _simple("percolation_evidence", "percolation_evidence", ("evidence_id",), IRR / "percolation_evidence.csv", {
        "evidence_id": ("evidence_id", s), "soil_type_id": ("soil_type_id", s), "low_mm_day": ("low_mm_day", n),
        "typical_mm_day": ("typical_mm_day", n), "high_mm_day": ("high_mm_day", n), "method": ("method", s),
        "crop_season": ("crop_season", s), "location": ("location", s), "soil_texture_reported": ("soil_texture_reported", s),
        "in_bangladesh": ("in_bangladesh", b), "citation": ("citation", s), "url": ("url", s), "status": ("status", s),
        "note": ("note", s)}),
    _simple("irrigation_protocols", "irrigation_protocols", ("protocol_id",), IRR / "irrigation_protocols.csv", {
        "protocol_id": ("protocol_id", s), "description": ("description", s), "z_trigger_mm": ("z_trigger_mm", n),
        "z_trigger_flowering_mm": ("z_trigger_flowering_mm", n), "s_target_mm": ("s_target_mm", n),
        "source": ("source", s), "verified": ("verified", b)}, prune=False),
    Seed("weather_daily", "weather_daily", ("location_id", "obs_date"), tuple(sorted(WEATHER_DIR.glob("*_fao56.csv"))),
         _weather, prune=False),
]


def checksum(seed: Seed) -> str:
    h = hashlib.sha256(SEED_VERSION.encode())
    for p in seed.sources:
        h.update(p.name.encode())
        h.update(p.read_bytes())
    return h.hexdigest()


def run(conn: psycopg.Connection, only: Iterable[str] | None = None, force: bool = False) -> list[dict]:
    """Run seeds in dependency order. Each seed commits on its own."""
    only = set(only or [])
    unknown = only - {sd.name for sd in SEEDS}
    if unknown:
        raise ValueError(f"unknown seed(s): {', '.join(sorted(unknown))}")
    report = []
    done = {r["name"]: r["checksum"] for r in conn.execute("select name, checksum from seed_history")}
    for sd in SEEDS:
        if only and sd.name not in only:
            continue
        cs = checksum(sd)
        if not force and done.get(sd.name) == cs:
            report.append({"seed": sd.name, "rows": None, "state": "unchanged"})
            continue
        try:
            rows = sd.rows()
            count = upsert(conn, sd.table, rows, sd.key, sd.prune)
            conn.execute(
                "insert into seed_history (name, checksum, row_count) values (%s,%s,%s) "
                "on conflict (name) do update set checksum = excluded.checksum, row_count = excluded.row_count, seeded_at = now()",
                (sd.name, cs, count))
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        report.append({"seed": sd.name, "rows": count, "state": "seeded"})
    return report
