"""Variety recommendation for one land: loads the BRRI rows and applies agri.domain.variety."""
from __future__ import annotations

from datetime import date
from uuid import UUID

from psycopg.types.json import Jsonb

from agri import __version__
from agri.domain import variety as V
from agri.services.errors import NotFound, Unprocessable

SQL = """
select v.variety_id, v.variety_name, v.variety_name_bn, v.season, v.maturity_days, v.yield_t_ha, v.source_url,
       s.land_type, s.transplanting_window, s.seedling_age_text,
       t.frg_dose_tier, t.salinity_tolerant, t.drought_tolerant, t.flood_tolerant, t.cold_tolerant,
       t.tidal_suitable, t.haor_suitable, t.char_suitable
from varieties v
left join variety_seasons s using (variety_id)
left join variety_stress_tags t using (variety_id)
"""


def variety_advice(conn, land_id: UUID, season: str, on: date, needs: list[str] | None = None,
                   max_duration_days: int | None = None, limit: int = 5, save: bool = True) -> dict:
    land = conn.execute("select * from lands where id=%s", (land_id,)).fetchone()
    if not land:
        raise NotFound("land not found")
    rows = conn.execute(SQL).fetchall()
    try:
        res = V.recommend(rows, season=season, land_type=land["land_type"], on=on, needs=needs,
                          max_duration_days=max_duration_days, limit=limit)
    except ValueError as e:
        raise Unprocessable(str(e)) from e
    notes = ["Ranking is by BRRI's printed average yield (t/ha) of each variety; it is not a forecast for this field.",
             "Filters used: season, BRRI land-type text, BRRI transplanting window, optional stress tags and maximum duration.",
             "The YES/NO/CONDITIONAL location-suitability labels are not used (no generating rule in the repository).",
             "The AEZ/region is not used as a filter; ask for salinity/drought/flood needs explicitly via `needs`."]
    if not land["land_type"]:
        notes.append("The land has no land_type, so land-type suitability was not checked.")
    if res["excluded_counts"]["no_season_in_brri_data"]:
        notes.append(f"{res['excluded_counts']['no_season_in_brri_data']} older varieties have no season in the BRRI data and are never recommended.")
    if not res["recommended"]:
        notes.append("No variety passed every filter; relax `needs`, `max_duration_days` or change the date.")
    out = {"land_id": str(land_id), "season": season, "date": on.isoformat(), "land_type": land["land_type"], "aez_no": land["aez_no"],
           "needs": needs or [], "max_duration_days": max_duration_days, **res, "notes": notes,
           "engine_version": __version__, "source": "BRRI Rice Knowledge Bank variety profiles (riceprofile.brri.gov.bd), as collected in data/reference/brri"}
    if save:
        conn.execute("insert into advice_records(land_id,kind,engine_version,input,output) values (%s,'variety',%s,%s,%s)",
                     (land_id, __version__, Jsonb({"season": season, "date": on.isoformat(), "needs": needs or [],
                                                   "max_duration_days": max_duration_days}), Jsonb(out)))
    return out
