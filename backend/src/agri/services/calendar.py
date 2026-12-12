"""Crop calendar of a land's active cycle: the dates of `domain.calendar` plus fertilizer amounts from the fertilizer service."""
from __future__ import annotations

from datetime import date
from uuid import UUID

from agri.domain import calendar as C
from agri.services.errors import Unprocessable
from agri.services.fertilizer import fertilizer_advice

BASAL_ONLY = ("P", "K", "S", "Zn")  # FRG p.72: all of them at final land preparation


def _fertilizer_option(conn, land_id: UUID, cyc: dict) -> tuple[dict | None, dict | None]:
    """The one FRG dose option for this crop, or None when the guide offers several or none, and the soil test used."""
    saved = conn.execute(
        "select input from advice_records where land_id=%s and kind='fertilizer' and input->>'season'=%s and created_at>=%s "
        # a later question without soil values must not replace the soil-test doses
        "order by coalesce(input->'soil_test' not in ('null'::jsonb, '{}'::jsonb), false) desc, created_at desc limit 1",
        (land_id, cyc["season"], cyc["created_at"])).fetchone()
    last = saved["input"] if saved else {}
    goal = float(cyc["yield_goal_t_ha"]) if cyc["yield_goal_t_ha"] is not None else last.get("yield_goal")
    direct = cyc["establishment"] == "direct_seeded"
    try:
        out = fertilizer_advice(conn, land_id, cyc["season"], goal, last.get("soil_test"), save=False,
                                aman_type="B.Aman" if direct else "T.Aman")
    except Unprocessable:
        return None, None
    options = out["options"]
    # Ch.8 prints transplanted and broadcast patterns side by side (T./B. Aman, T./D. Aus): never the other kind's dose
    if out["method"] == "zone_pattern" and cyc["season"] in ("Aus", "Aman"):
        direct_name = {"Aus": "D. Aus", "Aman": "B. Aman"}[cyc["season"]]
        want = direct_name if direct else f"T. {cyc['season']}"
        options = [o for o in options if o["season"] == want]
    return (options[0] if len(options) == 1 else None), last.get("soil_test")


def _products(event: C.Event, option: dict, n_splits: int) -> list[dict]:
    out = []
    for d in option["doses"]:
        lo, hi = d["for_land_product_kg_min"], d["for_land_product_kg_max"]
        if not d["product"] or not hi:
            continue
        if d["nutrient"] == "N" and event.splits_n:
            out.append({"product": d["product"], "kg_min": round(lo / n_splits, 2), "kg_max": round(hi / n_splits, 2)})
        elif d["nutrient"] in BASAL_ONLY and event.key == "basal":
            out.append({"product": d["product"], "kg_min": lo, "kg_max": hi})
    return out


def crop_calendar(conn, land_id: UUID, on: date) -> dict:
    """Raises Unprocessable with a code (e.g. `no_transplanting_date`) that the clients translate."""
    out = {"land_id": str(land_id), "on": on.isoformat(), "cycle": None, "crop_day": None, "events": [], "notes": []}
    cyc = conn.execute(
        "select c.*, v.variety_name, v.variety_name_bn, v.maturity_days from crop_cycles c left join varieties v on v.variety_id=c.variety_id "
        "where c.land_id=%s and c.status='active'", (land_id,)).fetchone()
    if not cyc:
        return out
    try:
        harvest = C.harvest_date(cyc["expected_harvest_date"], cyc["sowing_date"], cyc["maturity_days"])
        events = C.build_events(cyc["season"], cyc["establishment"], cyc["sowing_date"], cyc["transplanting_date"],
                                harvest, cyc["expected_harvest_date"] is None)
    except ValueError as e:
        raise Unprocessable(str(e)) from e
    except OverflowError as e:
        raise Unprocessable("bad_dates") from e

    option, soil_test = _fertilizer_option(conn, land_id, cyc)
    n_splits = sum(e.splits_n for e in events)
    started = cyc["sowing_date"] or cyc["transplanting_date"]
    out["cycle"] = {"id": str(cyc["id"]), "season": cyc["season"], "establishment": cyc["establishment"],
                    "variety_name": cyc["variety_name"], "variety_name_bn": cyc["variety_name_bn"]}
    day = (on - started).days + 1  # 1-based, like the stage clock
    out["crop_day"] = day if day > 0 else None
    if option is None:
        out["notes"].append("see_fertilizer_tab")
    else:
        if soil_test and any(soil_test.get(k) is None for k in ("N", *BASAL_ONLY)):
            out["notes"].append("partial_soil_test")  # nutrients that were not tested have no amount
        if any(d["nutrient"] in ("Mg", "B") for d in option["doses"]):
            out["notes"].append("other_nutrients")
    for e in events:
        out["events"].append({
            "key": e.key,
            "date_from": e.date_from and e.date_from.isoformat(),
            "date_to": e.date_to and e.date_to.isoformat(),
            "estimated": e.estimated,
            "source_page": e.source_page,
            "products": _products(e, option, n_splits) if option else [],
            "notes": list(e.notes),
        })
    return out
