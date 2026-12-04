"""Fertilizer advice for one land: FRG-2024 Ch.7 (soil test) or Ch.8 (zone pattern), plus what was already applied."""
from __future__ import annotations

from dataclasses import asdict
from uuid import UUID

from psycopg.types.json import Jsonb

from agri import __version__
from agri.domain import fertilizer as F
from agri.services.errors import NotFound, Unprocessable


def _all(conn, sql, params=()):
    return conn.execute(sql, params).fetchall()


def applied_so_far(conn, land_id: UUID, cycle_id: UUID | None, area_decimal: float) -> dict:
    rows = _all(conn, "select coalesce(sum(n_kg),0) n, coalesce(sum(p_kg),0) p, coalesce(sum(k_kg),0) k, coalesce(sum(s_kg),0) s, "
                      "coalesce(sum(zn_kg),0) zn from fertilizer_logs where land_id=%s and (%s::uuid is null or crop_cycle_id=%s)",
                (land_id, cycle_id, cycle_id))
    r = rows[0]
    ha = area_decimal / F.HA_TO_DECIMAL
    return {k.upper() if k != "zn" else "Zn": round(float(r[k]) / ha, 1) for k in ("n", "p", "k", "s", "zn")}


def _still_needed(dose: dict, done: dict, area: float) -> None:
    """What is left of the guide's season dose after the nutrients already logged for this crop.

    FRG-2024 prints a season total, so the remaining amount is the dose minus what was applied (never below 0).
    Logged organic manure counts with the nutrients it supplies (Appendix 6 values, or what the farmer entered).
    Nutrients the logs do not record (e.g. B, Mg) get no remaining amount: `applied_tracked` is False."""
    applied = done.get(dose["nutrient"])
    dose["applied_tracked"] = applied is not None
    if applied is None or (dose["min_kg_ha"] is None and dose["max_kg_ha"] is None):
        return
    dose["applied_kg_ha"] = applied
    left = lambda v: None if v is None else round(max(0.0, v - applied), 1)
    dose["still_needed_kg_ha_min"], dose["still_needed_kg_ha_max"] = left(dose["min_kg_ha"]), left(dose["max_kg_ha"])
    top = dose["max_kg_ha"] if dose["max_kg_ha"] is not None else dose["min_kg_ha"]
    dose["enough_applied"] = applied > 0 and applied >= top
    f = dose.get("product_factor")
    if f:
        prod = lambda v: None if v is None else round(v * f, 1)
        dose["still_needed_product_kg_ha_min"] = prod(dose["still_needed_kg_ha_min"])
        dose["still_needed_product_kg_ha_max"] = prod(dose["still_needed_kg_ha_max"])
        dose["for_land_still_needed_product_kg_min"] = F.per_area(dose["still_needed_product_kg_ha_min"], area)
        dose["for_land_still_needed_product_kg_max"] = F.per_area(dose["still_needed_product_kg_ha_max"], area)


def fertilizer_advice(conn, land_id: UUID, season: str, yield_goal: float | None, soil_test: dict | None, save: bool = True,
                      aman_type: str = "T.Aman") -> dict:
    land = conn.execute("select * from lands where id=%s", (land_id,)).fetchone()
    if not land:
        raise NotFound("land not found")
    conv = _all(conn, "select * from conversion_factors")
    advices: list[F.Advice]
    if soil_test:
        dose_season = {"Aus": "Aus", "Boro": "Boro", "Aman": aman_type}[season]
        dose = _all(conn, "select * from rice_dose_table where season = %s", (dose_season,))
        interp = _all(conn, "select * from soil_test_interpretation")
        try:
            advices = [F.advice_from_soil_test(dose_season, yield_goal, soil_test, dose, interp, conv)]
        except ValueError as e:
            raise Unprocessable(str(e)) from e
    else:
        if land["aez_no"] is None:
            raise Unprocessable("land has no AEZ (location outside the BARC map?); a soil test is needed")
        pat = _all(conn, "select * from ch8_rice_patterns where aez_no=%s", (land["aez_no"],))
        advices = F.advice_from_zone_pattern(int(land["aez_no"]), season, pat, conv)
        if yield_goal is not None:
            advices = [a for a in advices if a.yield_goal_t_ha == yield_goal]
        if not advices:
            raise Unprocessable(f"FRG Ch.8 prints no {season} pattern for AEZ {land['aez_no']}" +
                                (f" at yield goal {yield_goal}" if yield_goal else ""))
    cyc = conn.execute("select id from crop_cycles where land_id=%s and status='active'", (land_id,)).fetchone()
    done = applied_so_far(conn, land_id, cyc["id"] if cyc else None, float(land["area_decimal"]))
    area = float(land["area_decimal"])
    out = {"land_id": str(land_id), "aez_no": land["aez_no"], "aez_status": land["aez_status"], "season": season,
           "method": advices[0].method, "area_decimal": area, "applied_so_far_kg_ha": done,
           "options": []}
    for a in advices:
        d = asdict(a)
        for dose in d["doses"]:
            dose["for_land_nutrient_kg_min"] = F.per_area(dose["min_kg_ha"], area)
            dose["for_land_nutrient_kg_max"] = F.per_area(dose["max_kg_ha"], area)
            dose["for_land_product_kg_min"] = F.per_area(dose["product_min_kg_ha"], area)
            dose["for_land_product_kg_max"] = F.per_area(dose["product_max_kg_ha"], area)
            _still_needed(dose, done, area)
        out["options"].append(d)
    out["engine_version"] = __version__
    out["source"] = "BARC Fertilizer Recommendation Guide 2024; each dose carries its book page"
    if save:
        conn.execute("insert into advice_records(land_id,kind,engine_version,input,output) values (%s,'fertilizer',%s,%s,%s)",
                     (land_id, __version__, Jsonb({"season": season, "yield_goal": yield_goal, "soil_test": soil_test}), Jsonb(out)))
    return out
