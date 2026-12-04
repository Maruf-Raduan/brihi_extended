"""Irrigation advice for one land: replays the daily water balance from the last stored state up to `on`."""
from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID

from psycopg.types.json import Jsonb

from agri import __version__
from agri.clock import bd_today
from agri.domain import water_balance as wb
from agri.domain.et0 import et0 as calc_et0
from agri.domain.kc import KcStages, kc_for_day
from agri.services.errors import NotFound, Unprocessable
from agri.weather.openmeteo import WeatherError, WeatherProvider

MAX_REPLAY_DAYS = 120
PROTOCOL_ID = "awd_brri"
# BRRI Rice Production Training Manual, Module 7 FS4 p.7.6: keep 2-4 cm of standing water for 10-15 days after
# transplanting and for two weeks from flowering. Read here as: irrigate when the water falls below 2 cm, refill to 4 cm.
ESTABLISH_DAYS = 15
PONDED_TRIGGER_MM = 20.0
PONDED_TARGET_MM = 40.0
# BRRI AWD factsheet p.7.6: stop irrigation 2 weeks before harvest (Boro: 15 days) and let the field dry
STOP_BEFORE_HARVEST_DAYS = {"Boro": 15}
STOP_BEFORE_HARVEST_DEFAULT = 14
RULES = {
    "establishment": f"first {ESTABLISH_DAYS} days after transplanting: keep 2-4 cm of standing water; irrigate when it falls below 2 cm (BRRI AWD factsheet p.7.6)",
    "flowering": "flowering: keep 2-4 cm of standing water for about two weeks; do not let the field dry (BRRI AWD factsheet p.7.6)",
    "awd": "AWD: irrigate when the water in the pipe has fallen to 15 cm below the soil surface, then fill to about 5 cm of standing water (BRRI AWD factsheet p.7.6)",
    "harvest_drain": "last weeks before harvest (2 weeks; Boro 15 days): stop irrigating and let the field dry (BRRI AWD factsheet p.7.6)",
}


def _f(v):
    return float(v) if isinstance(v, Decimal) else v


def resolve_percolation(conn, land, soil, scenario: str = "typical", required: bool = True):
    """Percolation (mm/day) and where it came from. Order: the land's own value, then the soil's sourced
    low/typical/high. Never averages a range: a soil with no 'typical' needs an explicit scenario."""
    base = {"soil_status": soil["percolation_status"], "soil_note": soil["percolation_note"]}
    if land["percolation_mm_day"] is not None:
        return float(land["percolation_mm_day"]), {"basis": "land_override", "scenario": None, **base}
    col = {"low": "percolation_min_mm_day", "typical": "percolation_typical_mm_day", "high": "percolation_max_mm_day"}[scenario]
    v = soil[col]
    if v is not None:
        ev = conn.execute("select evidence_id, low_mm_day, typical_mm_day, high_mm_day, in_bangladesh, citation, url, status "
                          "from percolation_evidence where soil_type_id=%s order by evidence_id", (soil["soil_type_id"],)).fetchall()
        ev = [{k: _f(v) for k, v in r.items()} for r in ev]
        return float(v), {"basis": f"soil_{scenario}", "scenario": scenario, **base, "evidence": ev}
    if not required:
        return None, {"basis": "none", "scenario": scenario, **base}
    lo, hi = soil["percolation_min_mm_day"], soil["percolation_max_mm_day"]
    if lo is None and hi is None and soil["percolation_typical_mm_day"] is None:
        raise Unprocessable(f"no sourced percolation rate for soil '{soil['soil_type_id']}'; enter the land's percolation rate (mm/day)")
    raise Unprocessable(
        f"no sourced '{scenario}' percolation for soil '{soil['soil_type_id']}' (sourced low {lo}, typical "
        f"{soil['percolation_typical_mm_day']}, high {hi} mm/day; status {soil['percolation_status']}). "
        "Choose the low, typical or high percolation scenario where a value exists, or enter the land's percolation rate (mm/day)")


def load_context(conn, land_id: UUID, cycle_id: UUID | None = None, scenario: str = "typical", need_perc: bool = True) -> dict:
    land = conn.execute("select * from lands where id=%s", (land_id,)).fetchone()
    if not land:
        raise NotFound("land not found")
    if cycle_id:
        cyc = conn.execute("select * from crop_cycles where id=%s and land_id=%s", (cycle_id, land_id)).fetchone()
    else:
        cyc = conn.execute("select * from crop_cycles where land_id=%s and status='active'", (land_id,)).fetchone()
    if not cyc:
        raise Unprocessable("no active crop cycle on this land; create one with a variety and sowing/transplanting date")
    if not cyc["variety_id"]:
        raise Unprocessable("the crop cycle has no variety; Kc stage lengths come from the variety")
    var = conn.execute("select * from varieties where variety_id=%s", (cyc["variety_id"],)).fetchone()
    kc_rows = conn.execute("select * from variety_kc_stages where variety_id=%s", (cyc["variety_id"],)).fetchall()
    if len(kc_rows) < 4:
        raise Unprocessable(f"variety {cyc['variety_id']} has no Kc stage data")
    if not land["soil_type_id"]:
        raise Unprocessable("land has no soil_type; drainable porosity depends on it")
    soil = conn.execute("select * from soil_types where soil_type_id=%s", (land["soil_type_id"],)).fetchone()
    perc, perc_info = resolve_percolation(conn, land, soil, scenario, need_perc)
    if land["bund_height_mm"] is None:
        raise Unprocessable("land has no bund_height_mm (H_bund) - needed for effective rainfall")
    proto = conn.execute("select * from irrigation_protocols where protocol_id=%s", (PROTOCOL_ID,)).fetchone()
    return {"land": land, "cycle": cyc, "variety": var, "kc_rows": kc_rows, "soil": soil, "perc": None if perc is None else float(perc), "perc_info": perc_info, "proto": proto}


def irrigation_advice(conn, land_id: UUID, on: date, provider: WeatherProvider, flowering: bool = False,
                      cycle_id: UUID | None = None, save: bool = True, percolation_scenario: str = "typical") -> dict:
    ctx = load_context(conn, land_id, cycle_id, scenario=percolation_scenario)
    land, cyc, var, proto = ctx["land"], ctx["cycle"], ctx["variety"], ctx["proto"]
    warnings: list[str] = []
    start = cyc["sowing_date"] or cyc["transplanting_date"]
    if cyc["sowing_date"] is None:
        warnings.append("no sowing_date: the Kc stage clock starts from transplanting_date")
    if start is None or on < start:
        raise Unprocessable("the crop cycle has not started yet on the requested date")
    # transplanted rice without a transplanting date: the seedbed would be replayed as the field (no 2-4 cm establishment
    # phase, seedbed days drained as field days; AWS 2026-10-23: 102 mm advised on day 3 after seeding). Ask for the date.
    if cyc["establishment"] == "transplanted" and cyc["transplanting_date"] is None:
        raise Unprocessable("no transplanting date: for transplanted rice, field irrigation advice starts at transplanting. "
                            "Add the transplanting date to the crop (or set it as direct seeded), then ask again")
    # the stage clock runs from seeding (BRRI durations count from seeding), but the field's water balance starts at
    # transplanting: the seedbed weeks are not field days (scenario round 2026-10-21: they made 14 of 49 answers 'unknown')
    field_start = cyc["transplanting_date"] if cyc["establishment"] == "transplanted" and cyc["transplanting_date"] else start
    if on < field_start:
        raise Unprocessable(f"the crop is still in the seedbed (transplanting on {field_start.isoformat()}); "
                            "field irrigation advice starts at transplanting")
    stages = KcStages.from_rows([{**r, "kc_value": _f(r["kc_value"])} for r in ctx["kc_rows"]])
    h = (_f(var["plant_height_cm"]) or 100.0) / 100.0
    if var["plant_height_cm"] is None:
        warnings.append("variety has no plant height; h=1.0 m used in the Kc adjustment")

    phi = float(ctx["soil"]["drainable_porosity"])
    z_trig = float(proto["z_trigger_mm"])  # AWD pipe trigger; flowering and establishment are ponded phases (below)
    s_target = float(proto["s_target_mm"])
    h_bund = float(land["bund_height_mm"])
    if not flowering:
        warnings.append("advice assumes the crop is not flowering; from flowering keep 2-4 cm of standing water (ask again saying the crop is flowering)")
    transplanted = cyc["establishment"] == "transplanted" and cyc["transplanting_date"] is not None
    # expected harvest: the crop's own date, else seeding + BRRI duration (BRRI durations count from seeding)
    harvest = cyc["expected_harvest_date"]
    if harvest is None and cyc["sowing_date"] and var["maturity_days"]:
        harvest = cyc["sowing_date"] + timedelta(days=int(var["maturity_days"]))
    stop_from = None if harvest is None else         harvest - timedelta(days=STOP_BEFORE_HARVEST_DAYS.get(cyc["season"], STOP_BEFORE_HARVEST_DEFAULT))

    def phase(day: date) -> str:
        if stop_from is not None and day >= stop_from:
            return "harvest_drain"
        if flowering and day == on:  # the farmer says the crop flowers now; past days keep their own phase
            return "flowering"
        if transplanted and (day - field_start).days < ESTABLISH_DAYS:
            return "establishment"
        return "awd"

    # starting state
    prev = conn.execute("select * from field_water_state where land_id=%s and state_date < %s and state_date >= %s "
                        "order by state_date desc limit 1", (land_id, on, field_start - timedelta(days=1))).fetchone()
    if prev:
        s, d0 = float(prev["s_mm"]), prev["state_date"] + timedelta(days=1)
    else:
        s, d0 = s_target, field_start
        warnings.append(f"no stored water state: assumed the field was at the target level ({s_target:+.0f} mm) at transplanting")
    if (on - d0).days + 1 > MAX_REPLAY_DAYS:
        raise Unprocessable(f"last water state is more than {MAX_REPLAY_DAYS} days old; log a tube reading (water observation) first")

    obs = {r["state_date"]: r for r in conn.execute(
        "select * from field_water_state where land_id=%s and state_date between %s and %s and source='farmer_observation'",
        (land_id, d0, on)).fetchall()}
    logged: dict[date, float] = {}
    for r in conn.execute("select irrigated_on, sum(amount_mm) as mm from irrigation_logs where land_id=%s and irrigated_on between %s and %s "
                          "group by 1", (land_id, d0, on)).fetchall():
        logged[r["irrigated_on"]] = float(r["mm"])

    try:
        wx = provider.daily(float(land["latitude"]), float(land["longitude"]), d0, on)
    except WeatherError as e:
        raise Unprocessable(str(e)) from e
    missing = [d0 + timedelta(days=i) for i in range((on - d0).days + 1) if (d0 + timedelta(days=i)) not in wx]
    if missing:
        raise Unprocessable(f"weather missing for {len(missing)} day(s), e.g. {missing[0].isoformat()}")

    elev = _f(land["elevation_m"]) or 0.0
    if land["elevation_m"] is None:
        warnings.append("land has no elevation_m; 0 m used (affects pressure/Rso slightly)")
    days = []
    saves = []
    d = d0
    res = None
    unknown_since: date | None = None
    assumed: list[tuple[date, float]] = []  # forecast days on which the advice was assumed to be followed
    logged_today: tuple[float, float] | None = None  # (already logged on the asked day, still needed)
    wait_for_pipe = False  # yesterday's reading was above the trigger: no irrigation until the pipe shows it
    read_today = False  # a tube reading on the asked day decided the advice
    # where the state entering the current day came from (a tube reading may legitimately lie below the trigger)
    start_src = prev["source"] if prev else "initial"
    history_until = bd_today()
    s_awd_trigger = z_trig * phi if z_trig < 0 else z_trig
    while d <= on:
        w = wx[d]
        e = calc_et0(w, float(land["latitude"]), elev, d.timetuple().tm_yday)
        k = kc_for_day(stages, (d - start).days + 1, u2=e.u2, rh_min=w.rh_min, h=h)
        etc_mm = e.et0 * k.kc
        # today and later days have not happened yet: nothing can be logged for them, so a forecast assumes the farmer
        # follows the advice (the standard way a water-balance schedule is projected forward). Past days use the logs.
        forecast_day = history_until <= d < on
        if d == on:
            actual = None  # the recommendation; an irrigation already logged for this day is counted just below
        elif forecast_day and d not in logged:
            actual = None
        else:
            actual = logged.get(d, 0.0)
        ph = phase(d)
        if ph == "harvest_drain":  # no irrigation: the trigger can never be reached
            z_d, target_d = -1e9, s_target
        else:
            z_d, target_d = (PONDED_TRIGGER_MM, PONDED_TARGET_MM) if ph != "awd" else (z_trig, s_target)
        res = wb.daily_step(s, w.precip, etc_mm, ctx["perc"], h_bund, z_d, target_d, phi, actual)
        if d == on and on in obs and ph != "harvest_drain":
            # the farmer read the pipe on the asked day: decide from that reading (BRRI: irrigate when the pipe shows the
            # trigger depth, up to about 5 cm). The replayed start of the day is not used for the decision; it may come
            # from weeks without records (AWS 2026-10-23: 175 mm advised after a same-day reading). An irrigation logged
            # for the same day is taken to be already in the reading.
            s_obs = float(obs[on]["s_mm"])
            more = max(0.0, target_d - s_obs) if s_obs <= res.s_trigger else 0.0
            res = replace(res, s_t=s_obs, s_prov=s_obs, irrigation=more, trigger_hit=more > 0, s_next=s_obs + more,
                          z_next=wb.s_to_z(s_obs + more, phi))
            read_today = True
        elif d == on and logged.get(on):
            # the farmer already irrigated today: advise only what is still needed to reach the target (none if the
            # logged water already lifted the field above the trigger), and show the level after both amounts
            after_log = res.s_prov + logged[on]
            more = max(0.0, target_d - after_log) if after_log <= res.s_trigger else 0.0
            res = replace(wb.daily_step(s, w.precip, etc_mm, ctx["perc"], h_bund, z_d, target_d, phi, logged[on] + more),
                          irrigation=more, trigger_hit=more > 0)
            logged_today = (logged[on], more)
        elif d == on and start_src == "farmer_observation" and res.trigger_hit and res.s_t > res.s_trigger:
            # yesterday's tube reading is still above the irrigation level: BRRI's rule is to irrigate when the pipe
            # shows the trigger depth, so wait for it instead of anticipating today's losses (farmer-question eval
            # 2026-10-23: 'irrigate now' with the pipe at 12 cm contradicted the guideline)
            res = replace(wb.daily_step(s, w.precip, etc_mm, ctx["perc"], h_bund, z_d, target_d, phi, 0.0),
                          irrigation=0.0, trigger_hit=False)
            wait_for_pipe = True
        if forecast_day and actual is None and res.irrigation > 0:
            assumed.append((d, res.irrigation))
        s_next = res.s_next
        src = "engine"
        if d in obs:
            s_next, src = float(obs[d]["s_mm"]), "farmer_observation"
        elif unknown_since is not None and d < on and d in logged:
            # the state was unknown, but the farmer irrigated: under AWD each irrigation refills the field to the target
            # (BRRI: about 5 cm), so that is the best estimate from here (scenario round 2026-10-21)
            s_next, src = (s_target if ph == "awd" else PONDED_TARGET_MM), "logged_irrigation_refill"
        days.append({"date": d.isoformat(), "et0": round(e.et0, 2), "kc": round(k.kc, 3), "stage": k.stage, "etc": round(etc_mm, 2),
                     "rain": w.precip, "effective_rain": round(res.pe, 1), "s_provisional": round(res.s_prov, 1),
                     "irrigation_mm": round(res.irrigation, 1) if d == on else (actual or 0.0), "s_end": round(s_next, 1), "state_source": src})
        # only finished days enter the history: today and later days are computed from the forecast and are shown,
        # not stored (stored forecasts would later be read back as what really happened)
        if d < on and d < history_until and src in ("engine", "logged_irrigation_refill"):
            saves.append((d, s_next))
        # a past day that reached the trigger with nothing logged: the farmer may or may not have irrigated, so the
        # field's state is unknown from here until a tube reading. Replaying it as "no irrigation" drains the field
        # without limit and produces impossible amounts (eval 2026-10-20: 876.5 mm for a 100 mm bund).
        if src in ("farmer_observation", "logged_irrigation_refill"):
            unknown_since = None
        # in every phase: the field fell to the AWD pipe depth with nothing logged (ponded phases fall further first)
        elif (d < on and d < history_until and ph != "harvest_drain" and res.s_prov <= s_awd_trigger and d not in logged
              and unknown_since is None):
            unknown_since = d
        if d < on:
            start_src = src
        s = s_next
        d += timedelta(days=1)
    assert res is not None and k is not None
    if unknown_since is not None:
        raise Unprocessable(
            f"water state unknown: the field reached the AWD trigger on {unknown_since.isoformat()} and no irrigation is logged "
            "since then. Log the irrigations you applied, or enter today's tube reading (water observation), then ask again")
    # Sanity limit: one irrigation refills the field from (at worst) one day below the AWD trigger up to the target.
    # Anything above that can only come from an impossible replayed state, never from a real field; ask for a reading.
    # Only an amount computed from a tube reading (on the asked day or the day before) may be larger: it is measured.
    target_on = PONDED_TARGET_MM if phase(on) != "awd" else s_target
    max_mm = target_on - min(res.s_trigger, s_awd_trigger) + res.etc + res.percolation
    if res.irrigation > max_mm + 1.0 and not read_today and start_src != "farmer_observation":
        raise Unprocessable(
            f"the computed irrigation ({res.irrigation:.0f} mm) is more than one irrigation can be (about {max_mm:.0f} mm); "
            "the field's recorded water state is not reliable. Enter today's tube reading (water observation), then ask again")
    if phase(on) == "harvest_drain":
        warnings.append(f"last weeks before harvest: stop irrigating from {stop_from.isoformat()} "
                        f"(expected harvest {harvest.isoformat()}); let the field dry")
    if wait_for_pipe:
        warnings.append("yesterday's tube reading is above the irrigation level: do not irrigate yet; read the pipe "
                        "again and irrigate when it reaches the irrigation level")
    if logged_today:
        done_mm, more_mm = logged_today
        warnings.append(f"already logged {done_mm:.0f} mm of irrigation on {on.isoformat()}; "
                        + (f"about {more_mm:.0f} mm more is needed" if more_mm > 0 else "no more is needed today"))
    for ad, amm in assumed:
        warnings.append(f"forecast: assumes you irrigate about {amm:.0f} mm on {ad.isoformat()} as advised; "
                        "if you do not, ask again on that day")
    if k.past_maturity:
        warnings.append("the crop is past its maturity duration; stage clock is beyond the late stage")

    out = {
        "land_id": str(land_id), "date": on.isoformat(), "variety_id": var["variety_id"], "stage": k.stage,
        "day_of_stage_clock": (on - start).days + 1,
        "et0_mm": days[-1]["et0"], "kc": days[-1]["kc"], "etc_mm": days[-1]["etc"],
        "percolation_mm": ctx["perc"], "percolation": ctx["perc_info"], "rain_mm": days[-1]["rain"], "effective_rain_mm": days[-1]["effective_rain"],
        "s_start_mm": round(res.s_t, 1), "s_provisional_mm": round(res.s_prov, 1),
        "s_trigger_mm": round(s_awd_trigger if phase(on) == "harvest_drain" else res.s_trigger, 1), "z_trigger_mm": None if phase(on) == "harvest_drain" else PONDED_TRIGGER_MM if phase(on) != "awd" else z_trig,
        "water_phase": phase(on), "farmer_rule": RULES[phase(on)],
        "trigger_hit": res.trigger_hit, "irrigate": res.trigger_hit,
        "irrigation_mm": round(res.irrigation, 1),
        "expected_tube_level_after_mm": round(res.z_next, 1),
        "protocol": {"id": proto["protocol_id"], "verified": proto["verified"], "source": proto["source"]},
        "soil": {"id": ctx["soil"]["soil_type_id"], "drainable_porosity": phi, "verified": None},
        "replayed_days": days[-14:], "warnings": warnings,
        "assumptions": ["Kc is the same for every variety (FAO-56 rice); stage lengths are a fixed share of total duration",
                        "drainable porosity is a modelling assumption (no publication found for 0.12/0.15/0.22)",
                        "percolation: see the 'percolation' block - its basis, status and citations; most soils have no Bangladesh measurement"],
        "engine_version": __version__,
    }
    if save:
        for sd, sv in saves:
            conn.execute("insert into field_water_state(land_id,state_date,s_mm,source,crop_cycle_id) values (%s,%s,%s,%s,%s) "
                         "on conflict (land_id,state_date) do update set s_mm=excluded.s_mm, source=excluded.source "
                         "where field_water_state.source <> 'farmer_observation'",
                         (land_id, sd, round(sv, 2), "engine" if prev or sd != d0 else "initial", cyc["id"]))
        conn.execute("insert into advice_records(land_id,kind,engine_version,input,output) values (%s,'irrigation',%s,%s,%s)",
                     (land_id, __version__, Jsonb({"date": on.isoformat(), "flowering": flowering, "cycle_id": str(cyc["id"]), "percolation_scenario": percolation_scenario}), Jsonb(out)))
    return out


def invalidate_states(conn, land_id: UUID, from_date: date) -> int:
    """Forget the engine's stored water states from `from_date` on (farmer tube readings are kept). Called when an
    irrigation or tube reading for that date is added or removed: the stored states were computed without it, and the
    next advice would otherwise start from them (dhan2, 2026-10-22: a log for the 18th never reached the 19th's advice)."""
    return conn.execute("delete from field_water_state where land_id=%s and state_date >= %s and source <> 'farmer_observation'",
                        (land_id, from_date)).rowcount


def record_observation(conn, land_id: UUID, on: date, z_obs_mm: float) -> dict:
    """Farmer's tube reading Z -> stored as equivalent storage S (end of that day) and used by the next replay."""
    ctx = load_context(conn, land_id, need_perc=False)
    phi = float(ctx["soil"]["drainable_porosity"])
    s = wb.z_to_s(z_obs_mm, phi)
    conn.execute("insert into field_water_state(land_id,state_date,s_mm,z_obs_mm,source,crop_cycle_id) values (%s,%s,%s,%s,'farmer_observation',%s) "
                 "on conflict (land_id,state_date) do update set s_mm=excluded.s_mm, z_obs_mm=excluded.z_obs_mm, source='farmer_observation'",
                 (land_id, on, round(s, 2), z_obs_mm, ctx["cycle"]["id"]))
    invalidate_states(conn, land_id, on + timedelta(days=1))  # later days were computed without this reading
    return {"date": on.isoformat(), "z_obs_mm": z_obs_mm, "s_mm": round(s, 2), "drainable_porosity": phi}
