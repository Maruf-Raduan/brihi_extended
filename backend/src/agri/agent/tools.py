"""Agent tools. Each tool is a thin wrapper over the deterministic services; the model never does the maths itself.

The caller's identity comes from the LangGraph run config (configurable.user_id / land_id) - it is never an
argument the model can set, so one farmer cannot read another's land.
"""
from __future__ import annotations

import json
from datetime import date, timedelta
from typing import Literal
from uuid import UUID

from langchain_core.runnables import RunnableConfig
from langchain_core.tools import tool

from agri.clock import bd_today
from agri.db.pool import connection
from agri.domain import aez as aezmod
from agri.rag import store
from agri.services import calendar as cal_svc
from agri.services import fertilizer as fert_svc
from agri.services import irrigation as irr_svc
from agri.services import satellite as sat_svc
from agri.services import variety as var_svc
from agri.services.errors import NotFound, Unprocessable
from agri.weather.factory import make_provider
from agri.weather.openmeteo import WeatherError

MAX_CHARS = 20000  # the largest fertilizer answer (AEZ 3 Aman, 14 options) is ~16k chars compacted
TRUNCATED = (' ... [OUTPUT TRUNCATED: values after this point are missing. Do not state, estimate or compute any value '
             'that is not shown above; tell the farmer the answer is incomplete.]')
# bookkeeping fields the farmer never needs; dropping them keeps multi-option fertilizer advice inside MAX_CHARS
_DROP = {"table_id", "product_factor", "as_printed", "land_id", "engine_version"}


def _out(obj) -> str:
    s = json.dumps(obj, ensure_ascii=False, default=str)
    return s if len(s) <= MAX_CHARS else s[:MAX_CHARS] + TRUNCATED


def _compact(obj):
    """Smaller copy for the model: no empty or bookkeeping fields, and equal min/max pairs become one value
    (min_kg_ha=max_kg_ha=174 -> kg_ha=174; for_land_product_kg_min=..._max -> for_land_product_kg). No number is changed."""
    if isinstance(obj, list):
        return [_compact(x) for x in obj]
    if not isinstance(obj, dict):
        return obj
    d = {k: _compact(v) for k, v in obj.items() if v is not None and v != [] and k not in _DROP}
    for k in list(d):
        if k.startswith("min_") and f"max_{k[4:]}" in d:
            base, mx = k[4:], f"max_{k[4:]}"
        elif k.endswith("_min") and f"{k[:-4]}_max" in d:
            base, mx = k[:-4], f"{k[:-4]}_max"
        else:
            continue
        if d[k] == d[mx]:
            d[base] = d.pop(k)
            del d[mx]
    return d


def _span(lo, hi):
    """'a-b' for a range, the number when both ends are equal, None when missing."""
    if lo is None:
        return None
    return lo if hi is None or lo == hi else f"{lo}-{hi}"


# FRG-2024 p.72: urea N in equal splits (the general section, p.48, excludes broadcast B. Aman from the three-split rule)
_N_SPLITS = {
    "transplanted": ["at final land preparation or just after the seedlings establish",
                     "at early (rapid) tillering", "5-7 days before panicle initiation"],
    "direct_seeded": ["basal (at sowing)", "at maximum tillering"],
}
_N_SPLITS_BN = {  # farmer terms: কুশি = tiller, কাইচ থোড় = panicle initiation (not থোড় = booting)
    "transplanted": ["শেষ চাষের সময় অথবা চারা লেগে যাওয়ার পর", "কুশি গজানোর শুরুতে (দ্রুত কুশি গজানোর সময়)",
                     "কাইচ থোড় আসার ৫-৭ দিন আগে"],
    "direct_seeded": ["বীজ বোনার সময় (মৌল সার হিসেবে)", "সর্বোচ্চ কুশি গজানোর সময়"],
}


def _split(v, n: int):
    """kg per split for a number or an 'a-b' range."""
    if isinstance(v, (int, float)):
        return round(v / n, 2)
    lo, hi = (float(x) for x in str(v).split("-"))
    return f"{round(lo / n, 2)}-{round(hi / n, 2)}"


def _urea_splits(options: list[dict], establishment: str | None, urea_applied_kg: float | None,
                 yield_goal: float | None = None) -> dict | None:
    """One entry per distinct urea dose (the cropping-pattern options often repeat the same dose), labelled with its yield
    goal; only the crop's own yield goal when it is recorded and printed."""
    timing = _N_SPLITS.get(establishment or "transplanted")
    if not timing:
        return None
    choices: dict = {}
    for i, o in enumerate(options, 1):
        for dz in o["doses"]:
            if dz["nutrient"] == "N" and "urea" in str(dz.get("product", "")).lower() and dz.get("product_kg_for_this_land") is not None:
                k = (o.get("yield_goal_t_ha"), str(dz["product_kg_for_this_land"]))
                c = choices.setdefault(k, {"yield_goal_t_ha": o.get("yield_goal_t_ha"), "options": [],
                                           "urea_kg_total_for_this_land": dz["product_kg_for_this_land"],
                                           "urea_kg_per_split_for_this_land": _split(dz["product_kg_for_this_land"], len(timing))})
                c["options"].append(i)
    per_choice = list(choices.values())
    if yield_goal is not None and any(c["yield_goal_t_ha"] == yield_goal for c in per_choice):
        per_choice = [c for c in per_choice if c["yield_goal_t_ha"] == yield_goal]
    if not per_choice:
        return None
    out = {"rule": f"{len(timing)} equal splits of urea ({establishment or 'transplanted'} rice)", "page": "72",
           "timing": [f"split {i}: {w}" for i, w in enumerate(timing, 1)],
           "timing_bn": [f"কিস্তি {i}: {w}" for i, w in enumerate(_N_SPLITS_BN[establishment or "transplanted"], 1)],
           "choices": per_choice}
    if len(per_choice) > 1:
        out["note"] = "the dose depends on the yield goal: give each choice with its yield goal, or ask the farmer's target yield"
    if urea_applied_kg is not None:
        out["urea_kg_already_applied_this_crop"] = urea_applied_kg
    return out


def _match_aman(out: dict, establishment: str | None) -> dict:
    """Ch.8 prints T. Aman (transplanted) and B. Aman (broadcast) patterns side by side; keep the ones that match how this
    crop was planted (eval 2026-10-21: a transplanted crop was given the B. Aman urea dose)."""
    want = {"transplanted": "T. Aman", "direct_seeded": "B. Aman"}.get(establishment or "")
    opts = out.get("options") or []
    if not want or out.get("season") != "Aman":
        return out
    keep = [o for o in opts if str(o.get("season", "")).replace(".", ". ").replace("  ", " ").strip() == want]
    if not keep or len(keep) == len(opts):
        return out
    return {**out, "options": keep, "options_note": f"only the {want} patterns are shown: this crop is {establishment.replace('_', ' ')}"}


def _fertilizer_view(out: dict, establishment: str | None = None, urea_applied_kg: float | None = None,
                     yield_goal: float | None = None) -> dict:
    """Fertilizer advice for the model with self-explaining names, so per-hectare and whole-land amounts, and nutrient and
    product amounts, cannot be mixed up (eval 2026-10-20: per-hectare urea was given as the amount for the land)."""
    options = []
    for o in out["options"]:
        doses = [{k: v for k, v in {
            "nutrient": d["nutrient"], "soil_class": d.get("soil_class"), "page": d.get("page"), "note": d.get("note"),
            "product": d.get("product"),
            "product_kg_for_this_land": _span(d.get("for_land_product_kg_min"), d.get("for_land_product_kg_max")),
            "product_kg_per_ha": _span(d.get("product_min_kg_ha"), d.get("product_max_kg_ha")),
            "nutrient_kg_for_this_land": _span(d.get("for_land_nutrient_kg_min"), d.get("for_land_nutrient_kg_max")),
            "nutrient_kg_per_ha": _span(d.get("min_kg_ha"), d.get("max_kg_ha")),
            "already_applied_nutrient_kg_per_ha": d.get("applied_kg_ha") or None,
            "still_needed_product_kg_for_this_land": _span(d.get("for_land_still_needed_product_kg_min"),
                                                            d.get("for_land_still_needed_product_kg_max"))
            if d.get("applied_kg_ha") else None,
            "enough_already_applied": True if d.get("enough_applied") else None,
        }.items() if v is not None} for d in o["doses"]]
        options.append({**_compact({k: v for k, v in o.items() if k != "doses"}), "doses": doses})
    top = _compact({k: v for k, v in out.items() if k != "options"})
    splits = _urea_splits(options, establishment, urea_applied_kg, yield_goal)
    if splits:
        top["urea_split"] = splits
    top["how_to_read"] = (f"product_kg_for_this_land = kg of the fertilizer product for the farmer's whole land ({out['area_decimal']} decimal); "
                          "*_per_ha values are per hectare, not for this land; nutrient_* values are kg of N, P, K, S or Zn, not kg of product.")
    return {**top, "options": options}


def _ctx(config: RunnableConfig) -> dict:
    c = (config or {}).get("configurable", {})
    if not c.get("user_id"):
        raise PermissionError("no user in context")
    return c


def _land_id(config: RunnableConfig, land_id: str | None) -> UUID:
    c = _ctx(config)
    lid = land_id or c.get("land_id")
    if not lid:
        raise Unprocessable("no land selected: call list_my_lands and ask the farmer which land")
    with connection() as conn:
        if not conn.execute("select 1 from lands where id=%s and user_id=%s", (lid, c["user_id"])).fetchone():
            raise NotFound("land not found")
    return UUID(str(lid))


def _today(config: RunnableConfig) -> date:
    """The day the farmer is asking on: today, or configurable.today for replays of a past season (evaluation)."""
    t = ((config or {}).get("configurable") or {}).get("today")
    return date.fromisoformat(str(t)) if t else bd_today()


def land_context(land_id, today: date) -> str:
    """The selected land and its active crop in words, for the system prompt: the model must not ask the farmer for these."""
    with connection() as conn:
        r = conn.execute(
            "select l.name, l.area_decimal, l.aez_no, l.soil_type_id, l.land_type, cc.season, cc.establishment, cc.sowing_date, "
            "cc.transplanting_date, cc.expected_harvest_date, v.variety_name, v.maturity_days from lands l left join crop_cycles cc on cc.land_id=l.id and cc.status='active' "
            "left join varieties v on v.variety_id=cc.variety_id where l.id=%s", (land_id,)).fetchone()
    if not r:
        return ""
    land = (f"Selected land: {r['name']}, {r['area_decimal']} decimal, AEZ {r['aez_no']}, soil {r['soil_type_id'] or 'not set'}, "
            f"land type {r['land_type'] or 'not set'}.")
    if not r["season"]:
        return land + " No active crop is recorded on it."
    crop = f" Active crop: {r['season']} rice, {r['variety_name'] or 'variety not set'}, {r['establishment']}"
    if r["sowing_date"]:
        crop += f", seedbed sown {r['sowing_date']} ({(today - r['sowing_date']).days} days ago)"
    if r["transplanting_date"]:
        crop += f", transplanted {r['transplanting_date']} ({(today - r['transplanting_date']).days} days ago)"
    harvest = r["expected_harvest_date"]
    if harvest is None and r["maturity_days"] and r["sowing_date"]:  # BRRI durations count from seeding
        harvest = r["sowing_date"] + timedelta(days=int(r["maturity_days"]))
        crop += f"; BRRI duration of the variety {int(r['maturity_days'])} days from seeding"
    if harvest:
        crop += f"; expected harvest around {harvest} ({(harvest - today).days} days from today)"
    return land + crop + "."


def _provider(config: RunnableConfig):
    return ((config or {}).get("configurable") or {}).get("weather") or make_provider()


def _guard(fn):
    try:
        return _out(fn())
    except (NotFound, Unprocessable) as e:
        return _out({"error": str(e)})
    except PermissionError as e:
        return _out({"error": str(e)})


@tool
def aez_lookup(lat: float, lon: float) -> str:
    """Find the BARC agro-ecological zone (AEZ) for a latitude/longitude in Bangladesh."""
    return _out(aezmod.lookup(lat, lon))


@tool
def knowledge_search(query: str, domain: Literal["fertilizer", "irrigation"] | None = None) -> str:
    """Search the FRG-2024 fertilizer guide and the irrigation method notes. Use it to quote rules and book pages."""
    return _out([{"text": h["text"], "page": h["metadata"].get("source_book_page"), "id": h["id"]} for h in store.search(query, 5, domain)])


@tool
def list_my_lands(config: RunnableConfig) -> str:
    """List the farmer's lands (id, name, area, AEZ, soil) and the active crop of each."""
    c = _ctx(config)
    with connection() as conn:
        rows = conn.execute(
            "select l.id, l.name, l.area_decimal, l.aez_no, l.aez_status, l.soil_type_id, cc.season, cc.variety_id, cc.sowing_date, cc.transplanting_date "
            "from lands l left join crop_cycles cc on cc.land_id=l.id and cc.status='active' where l.user_id=%s order by l.created_at",
            (c["user_id"],)).fetchall()
    return _out(rows)


@tool
def get_land_history(config: RunnableConfig, land_id: str | None = None, limit: int = 10) -> str:
    """Recent irrigation and fertilizer history and the last stored water state for a land."""
    def run():
        lid = _land_id(config, land_id)
        n = max(1, min(limit, 30))
        with connection() as conn:
            return {
                "irrigation": conn.execute("select irrigated_on, amount_mm, method, tube_level_before_mm from irrigation_logs where land_id=%s order by irrigated_on desc limit %s", (lid, n)).fetchall(),
                "fertilizer": conn.execute("select applied_on, material_name, amount_kg, purpose, n_kg, p_kg, k_kg, s_kg, zn_kg from fertilizer_logs where land_id=%s order by applied_on desc limit %s", (lid, n)).fetchall(),
                "water_state": conn.execute("select state_date, s_mm, z_obs_mm, source from field_water_state where land_id=%s order by state_date desc limit 3", (lid,)).fetchall(),
            }
    return _guard(run)


@tool
def get_fertilizer_advice(season: Literal["Aus", "Aman", "Boro"], config: RunnableConfig, land_id: str | None = None,
                          yield_goal_t_ha: float | None = None, soil_N_pct: float | None = None, soil_P_ugg: float | None = None,
                          soil_K_meq: float | None = None, soil_S_ugg: float | None = None, soil_Zn_ugg: float | None = None) -> str:
    """Fertilizer doses from BARC FRG-2024 for the land. With soil-test values (N %, Olsen P ug/g, K meq/100g, S ug/g, Zn ug/g)
    it uses the Ch.7 tables (yield_goal_t_ha is then required); without them it gives the zone patterns of Ch.8."""
    def run():
        lid = _land_id(config, land_id)
        soil = {k: v for k, v in {"N": soil_N_pct, "P": soil_P_ugg, "K": soil_K_meq, "S": soil_S_ugg, "Zn": soil_Zn_ugg}.items() if v is not None}
        with connection() as conn:
            adv = fert_svc.fertilizer_advice(conn, lid, season, yield_goal_t_ha, soil or None)
            cyc = conn.execute("select id, establishment, yield_goal_t_ha from crop_cycles where land_id=%s and status='active'", (lid,)).fetchone()
            urea = None
            if cyc:
                urea = float(conn.execute("select coalesce(sum(amount_kg),0) kg from fertilizer_logs where crop_cycle_id=%s "
                                          "and lower(material_name) like '%%urea%%'", (cyc["id"],)).fetchone()["kg"])
            est = cyc["establishment"] if cyc else None
            goal = yield_goal_t_ha or (float(cyc["yield_goal_t_ha"]) if cyc and cyc["yield_goal_t_ha"] is not None else None)
            return _fertilizer_view(_match_aman(adv, est), est, urea, goal)
    return _guard(run)


@tool
def get_irrigation_advice(config: RunnableConfig, land_id: str | None = None, flowering: bool = False,
                          percolation_scenario: Literal["low", "typical", "high"] = "typical") -> str:
    """Today's irrigation advice for a land (FAO-56 ET0 x Kc, AWD water balance with weather from Open-Meteo).
    Set flowering=true only when the farmer says the crop is flowering. The result's `percolation` block says where the
    percolation rate came from (the farmer's own value or a sourced soil value, with status and citations): tell the farmer
    when it is a non-Bangladesh or unverified value. If it errors because no typical value exists, ask whether to use the low or high scenario."""
    def run():
        lid = _land_id(config, land_id)
        with connection() as conn:
            out = irr_svc.irrigation_advice(conn, lid, _today(config), _provider(config), flowering=flowering,
                                            percolation_scenario=percolation_scenario)
        out.pop("replayed_days", None)
        return out
    return _guard(run)


@tool
def get_variety_advice(season: Literal["Aus", "Aman", "Boro"], config: RunnableConfig, land_id: str | None = None,
                       transplanting_date: str | None = None, needs: list[Literal["salinity", "drought", "flood", "cold", "tidal", "haor", "char"]] | None = None,
                       max_duration_days: int | None = None) -> str:
    """Rice variety shortlist (BRRI data) for the land: filters by season, land type, transplanting window (date as YYYY-MM-DD,
    default today), optional stress needs and maximum duration; ranks by BRRI average yield. Explain the `reasons` of each variety."""
    def run():
        lid = _land_id(config, land_id)
        try:
            on = date.fromisoformat(transplanting_date) if transplanting_date else _today(config)
        except ValueError:
            raise Unprocessable("transplanting_date must be YYYY-MM-DD")
        with connection() as conn:
            return var_svc.variety_advice(conn, lid, season, on, needs or None, max_duration_days)
    return _guard(run)


@tool
def get_weather(config: RunnableConfig, land_id: str | None = None, days_ahead: int = 3, days_back: int = 3) -> str:
    """Daily weather at the land: the last days and the forecast for the next days (rain mm, max/min temperature C,
    min/max humidity %). Use it for questions about rain or the weather. It does not change irrigation amounts:
    those come only from get_irrigation_advice."""
    def run():
        lid = _land_id(config, land_id)
        today = _today(config)
        ahead, back = max(0, min(days_ahead, 7)), max(0, min(days_back, 7))
        with connection() as conn:
            land = conn.execute("select latitude, longitude from lands where id=%s", (lid,)).fetchone()
        try:
            wx = _provider(config).daily(float(land["latitude"]), float(land["longitude"]),
                                         today - timedelta(days=back), today + timedelta(days=ahead))
        except WeatherError as e:
            raise Unprocessable(str(e)) from e
        days, missing = [], []
        for i in range(-back, ahead + 1):
            d = today + timedelta(days=i)
            w = wx.get(d)
            if w is None:
                missing.append(d.isoformat())
                continue
            days.append({"date": d.isoformat(), "when": "past" if i < 0 else "today" if i == 0 else "forecast",
                         "rain_mm": round(w.precip, 1), "temp_max_c": round(w.tmax, 1), "temp_min_c": round(w.tmin, 1),
                         "humidity_min_pct": None if w.rh_min is None else round(w.rh_min),
                         "humidity_max_pct": None if w.rh_max is None else round(w.rh_max)})
        out = {"today": today.isoformat(), "days": days}
        if missing:
            out["no_data_for"] = missing
        return out
    return _guard(run)


@tool
def get_crop_calendar(config: RunnableConfig, land_id: str | None = None) -> str:
    """Dated tasks for the land's active crop: basal fertilizer, urea top dressings, when to stop irrigating and the
    harvest, with product kg for the land where the guide gives one dose. Use it for "what should I do now / this week /
    next". Dates with estimated=true are estimates from the variety's duration, not from a source."""
    def run():
        lid = _land_id(config, land_id)
        with connection() as conn:
            return cal_svc.crop_calendar(conn, lid, _today(config))
    return _guard(run)


@tool
def get_satellite_observation(config: RunnableConfig, land_id: str | None = None) -> str:
    """How the field looks from Sentinel-2 satellite images: NDVI (plant density) and NDWI (surface water) by date, and
    a plain state per date and per period (water, bare, dense, growing, falling, some), and
    risk flags: flood (water where plants stood), waterlogging (water for two weeks or more), decline (plant density
    well below its recent peak, harvest not near). `behind` means the field is thinner than its neighbourhood today;
    `inspect` says whether someone should go and look. For "which of my lands need a visit" call list_my_lands, then
    this for each. `risks` at the top is today's; status old or no_data means there is
    no recent clear image, so today's risks cannot be judged. Explain in words rather than numbers. The flags are
    signals to go and check, not a diagnosis: it cannot tell disease or nutrient lack. Use it for "how is my field
    doing / is there a flood / what does the satellite show"."""
    def run():
        lid = _land_id(config, land_id)
        with connection() as conn:
            land = conn.execute("select * from lands where id=%s", (lid,)).fetchone()
            out = sat_svc.land_observation(conn, land, _today(config))
        # enough for a trend, and without the picture links: small enough for the model
        out["points"] = [{k: p[k] for k in ("date", "ndvi", "ndwi", "state", "risks")} for p in out["points"][-12:]]
        return out
    return _guard(run)


ALL_TOOLS = [get_satellite_observation, get_crop_calendar, aez_lookup, knowledge_search, list_my_lands, get_land_history, get_fertilizer_advice, get_irrigation_advice,
             get_variety_advice, get_weather]
