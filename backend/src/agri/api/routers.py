"""All REST endpoints (plain SQL via psycopg)."""
import base64
import logging
from datetime import date
from uuid import UUID

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query, Response

from agri.api import schemas as S
from agri.api.deps import current_user, get_agent, get_conn, get_weather, owned_land
from agri.clock import bd_today
from agri.domain import aez as aezmod
from agri.domain import fertilizer as F
from agri.security import create_token, hash_password, verify_password
from agri.services import calendar as cal_svc
from agri.services import disease as disease_svc
from agri.services import farm as farm_svc
from agri.services import fertilizer as fert_svc
from agri.services import irrigation as irr_svc
from agri.services import market as market_svc
from agri.services import outlook as outlook_svc
from agri.services import satellite as sat_svc
from agri.services import speech
from agri.services import variety as var_svc
from agri.services.errors import NotFound, Unprocessable

log = logging.getLogger(__name__)
router = APIRouter()


def _wrap(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except NotFound as e:
        raise HTTPException(404, str(e))
    except Unprocessable as e:
        raise HTTPException(422, str(e))


# ---- auth -------------------------------------------------------------------------------------------------
@router.post("/auth/register", status_code=201, tags=["auth"])
def register(body: S.RegisterIn, conn=Depends(get_conn)):
    try:
        u = conn.execute("insert into users(phone, full_name, password_hash, language) values (%s,%s,%s,%s) "
                         "returning id, phone, full_name, language", (body.phone, body.full_name, hash_password(body.password), body.language)).fetchone()
    except psycopg.errors.UniqueViolation:
        raise HTTPException(409, "phone already registered")
    return {"user": u, "access_token": create_token(str(u["id"])), "token_type": "bearer"}


@router.post("/auth/login", tags=["auth"])
def login(body: S.LoginIn, conn=Depends(get_conn)):
    u = conn.execute("select * from users where phone=%s", (body.phone,)).fetchone()
    if not u or not u["is_active"] or not verify_password(body.password, u["password_hash"]):
        raise HTTPException(401, "wrong phone or password")
    return {"access_token": create_token(str(u["id"])), "token_type": "bearer"}


@router.get("/auth/me", tags=["auth"])
def me(user=Depends(current_user)):
    return user


# ---- reference --------------------------------------------------------------------------------------------
@router.get("/reference/aez", tags=["reference"])
def aez_lookup(lat: float, lon: float):
    return aezmod.lookup(lat, lon)


@router.get("/reference/varieties", tags=["reference"])
def varieties(season: S.Season | None = None, conn=Depends(get_conn)):
    return conn.execute("select variety_id, variety_name, variety_name_bn, season, maturity_days, yield_t_ha, plant_height_cm "
                        "from varieties where (%s::text is null or season=%s) order by variety_name", (season, season)).fetchall()


@router.get("/reference/soil-types", tags=["reference"])
def soil_types(conn=Depends(get_conn)):
    return conn.execute("select * from soil_types order by soil_type_id").fetchall()


@router.get("/reference/percolation-evidence", tags=["reference"])
def percolation_evidence(conn=Depends(get_conn), soil_type_id: str | None = None):
    """Every sourced percolation number with citation, method, location and verification status."""
    return conn.execute("select * from percolation_evidence where (%s::text is null or soil_type_id=%s) order by soil_type_id, evidence_id",
                        (soil_type_id, soil_type_id)).fetchall()


# ---- lands ------------------------------------------------------------------------------------------------
def _aez_fields(lat, lon) -> dict:
    r = aezmod.lookup(lat, lon)
    nb = r.get("neighbor")
    return {"aez_no": r.get("aez_no"), "aez_status": r.get("status"),
            "aez_neighbor_no": int(nb.split()[0]) if nb else None}


@router.post("/lands", status_code=201, tags=["lands"])
def create_land(body: S.LandIn, user=Depends(current_user), conn=Depends(get_conn)):
    a = _aez_fields(body.latitude, body.longitude)
    try:
        land = conn.execute(
            "insert into lands(user_id,name,latitude,longitude,area_decimal,land_type,soil_type_id,percolation_mm_day,bund_height_mm,elevation_m,"
            "aez_no,aez_status,aez_neighbor_no,aez_checked_at) values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,now()) returning *",
            (user["id"], body.name, body.latitude, body.longitude, body.area_decimal, body.land_type, body.soil_type_id,
             body.percolation_mm_day, body.bund_height_mm, body.elevation_m, a["aez_no"], a["aez_status"], a["aez_neighbor_no"])).fetchone()
    except psycopg.errors.UniqueViolation:
        raise HTTPException(409, "you already have a land with this name")
    except psycopg.errors.ForeignKeyViolation:
        raise HTTPException(422, "unknown soil_type_id")
    return land


@router.get("/lands", tags=["lands"])
def list_lands(user=Depends(current_user), conn=Depends(get_conn)):
    return conn.execute("select * from lands where user_id=%s order by created_at", (user["id"],)).fetchall()


@router.get("/lands/{land_id}", tags=["lands"])
def get_land(land=Depends(owned_land)):
    return land


@router.patch("/lands/{land_id}", tags=["lands"])
def patch_land(body: S.LandPatch, land=Depends(owned_land), conn=Depends(get_conn)):
    data = body.model_dump(exclude_unset=True)
    if not data:
        return land
    if "latitude" in data or "longitude" in data:
        data.update(_aez_fields(data.get("latitude", land["latitude"]), data.get("longitude", land["longitude"])))
        data["aez_checked_at"] = "now"
    sets = ", ".join(f"{k} = %s" if k != "aez_checked_at" else "aez_checked_at = now()" for k in data)
    vals = [v for k, v in data.items() if k != "aez_checked_at"]
    try:
        return conn.execute(f"update lands set {sets} where id=%s returning *", (*vals, land["id"])).fetchone()
    except psycopg.errors.ForeignKeyViolation:
        raise HTTPException(422, "unknown soil_type_id")
    except psycopg.errors.UniqueViolation:
        raise HTTPException(409, "you already have a land with this name")


@router.delete("/lands/{land_id}", status_code=204, tags=["lands"])
def delete_land(land=Depends(owned_land), conn=Depends(get_conn)):
    conn.execute("delete from lands where id=%s", (land["id"],))


# ---- crop cycles ------------------------------------------------------------------------------------------
@router.post("/lands/{land_id}/cycles", status_code=201, tags=["crop cycles"])
def create_cycle(body: S.CycleIn, land=Depends(owned_land), conn=Depends(get_conn)):
    if body.variety_id:
        v = conn.execute("select season from varieties where variety_id=%s", (body.variety_id,)).fetchone()
        if not v:
            raise HTTPException(422, "unknown variety_id")
        if v["season"] and v["season"] != body.season:
            raise HTTPException(422, f"variety is a {v['season']} variety, not {body.season}")
    if body.status == "active" and not (body.sowing_date or body.transplanting_date):
        raise HTTPException(422, "an active cycle needs sowing_date or transplanting_date")
    try:
        return conn.execute(
            "insert into crop_cycles(land_id,variety_id,season,establishment,sowing_date,transplanting_date,expected_harvest_date,yield_goal_t_ha,status,notes) "
            "values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) returning *",
            (land["id"], body.variety_id, body.season, body.establishment, body.sowing_date, body.transplanting_date,
             body.expected_harvest_date, body.yield_goal_t_ha, body.status, body.notes)).fetchone()
    except psycopg.errors.UniqueViolation:
        raise HTTPException(409, "this land already has an active crop cycle; harvest it first")


@router.get("/lands/{land_id}/cycles", tags=["crop cycles"])
def list_cycles(land=Depends(owned_land), conn=Depends(get_conn)):
    return conn.execute("select * from crop_cycles where land_id=%s order by created_at desc", (land["id"],)).fetchall()


@router.post("/lands/{land_id}/cycles/{cycle_id}/harvest", tags=["crop cycles"])
def harvest_cycle(cycle_id: UUID, body: S.CycleHarvest, land=Depends(owned_land), conn=Depends(get_conn)):
    row = conn.execute("update crop_cycles set status=%s, harvested_on=%s where id=%s and land_id=%s returning *",
                       (body.status, body.harvested_on, cycle_id, land["id"])).fetchone()
    if not row:
        raise HTTPException(404, "crop cycle not found")
    return row


def _check_cycle(conn, land_id, cycle_id):
    if cycle_id and not conn.execute("select 1 from crop_cycles where id=%s and land_id=%s", (cycle_id, land_id)).fetchone():
        raise HTTPException(422, "crop_cycle_id does not belong to this land")


def _active_cycle_id(conn, land_id):
    r = conn.execute("select id from crop_cycles where land_id=%s and status='active'", (land_id,)).fetchone()
    return r["id"] if r else None


@router.get("/lands/{land_id}/calendar", tags=["crop cycles"])
def crop_calendar(on: date | None = None, land=Depends(owned_land), conn=Depends(get_conn)):
    return _wrap(cal_svc.crop_calendar, conn, land["id"], on or bd_today())


# ---- irrigation history -------------------------------------------------------------------------------------
@router.post("/lands/{land_id}/irrigation-logs", status_code=201, tags=["history"])
def add_irrigation(body: S.IrrigationLogIn, land=Depends(owned_land), conn=Depends(get_conn)):
    # an irrigation can only be logged once it has happened: a future date would enter the water balance as fact
    if body.irrigated_on > bd_today():
        raise HTTPException(422, "irrigation date is in the future; log an irrigation on or after the day it was applied")
    _check_cycle(conn, land["id"], body.crop_cycle_id)
    cid = body.crop_cycle_id or _active_cycle_id(conn, land["id"])
    if body.source == "advice_followed":
        # "I followed the advice" pressed twice for the same day is one irrigation, not two
        dup = conn.execute("select * from irrigation_logs where land_id=%s and irrigated_on=%s and source='advice_followed'",
                           (land["id"], body.irrigated_on)).fetchone()
        if dup:
            return dup
    row = conn.execute("insert into irrigation_logs(land_id,crop_cycle_id,irrigated_on,amount_mm,method,tube_level_before_mm,source,notes) "
                       "values (%s,%s,%s,%s,%s,%s,%s,%s) returning *",
                       (land["id"], cid, body.irrigated_on, body.amount_mm, body.method, body.tube_level_before_mm, body.source, body.notes)).fetchone()
    irr_svc.invalidate_states(conn, land["id"], body.irrigated_on)  # stored states from that day on did not include it
    return row


@router.get("/lands/{land_id}/irrigation-logs", tags=["history"])
def list_irrigation(land=Depends(owned_land), conn=Depends(get_conn), since: date | None = None, limit: int = 200):
    return conn.execute("select * from irrigation_logs where land_id=%s and (%s::date is null or irrigated_on >= %s) "
                        "order by irrigated_on desc, created_at desc limit %s", (land["id"], since, since, min(limit, 1000))).fetchall()


@router.delete("/lands/{land_id}/irrigation-logs/{log_id}", status_code=204, tags=["history"])
def delete_irrigation(log_id: UUID, land=Depends(owned_land), conn=Depends(get_conn)):
    gone = conn.execute("delete from irrigation_logs where id=%s and land_id=%s returning irrigated_on", (log_id, land["id"])).fetchone()
    if not gone:
        raise HTTPException(404, "log not found")
    irr_svc.invalidate_states(conn, land["id"], gone["irrigated_on"])


@router.post("/lands/{land_id}/water-observations", status_code=201, tags=["history"])
def add_water_observation(body: S.WaterObservationIn, land=Depends(owned_land), conn=Depends(get_conn)):
    return _wrap(irr_svc.record_observation, conn, land["id"], body.observed_on, body.z_obs_mm)


@router.get("/lands/{land_id}/water-state", tags=["history"])
def water_state(land=Depends(owned_land), conn=Depends(get_conn), limit: int = 60):
    return conn.execute("select * from field_water_state where land_id=%s order by state_date desc limit %s",
                        (land["id"], min(limit, 400))).fetchall()


# ---- fertilizer history ---------------------------------------------------------------------------------------
@router.post("/lands/{land_id}/fertilizer-logs", status_code=201, tags=["history"])
def add_fertilizer(body: S.FertilizerLogIn, land=Depends(owned_land), conn=Depends(get_conn)):
    _check_cycle(conn, land["id"], body.crop_cycle_id)
    cid = body.crop_cycle_id or _active_cycle_id(conn, land["id"])
    n = {"N": body.n_kg, "P": body.p_kg, "K": body.k_kg, "S": body.s_kg, "Zn": body.zn_kg}
    basis = "supplied by user"
    if all(v is None for v in n.values()):
        comp = conn.execute("select * from fertilizer_composition where lower(fertilizer)=lower(%s)", (body.material_name,)).fetchone()
        org = conn.execute("select * from organic_nutrient_supply where lower(material)=lower(%s)",
                           (body.material_name.strip(),)).fetchone() if body.material_kind == "organic" else None
        if comp:
            n = F.nutrient_kg_from_product(body.material_name, body.amount_kg, [comp])
            basis = f"FRG-2024 composition table, book p.{comp['source_book_page']}"
        elif org:
            # Appendix 6: kg of N, P, K one tonne of the manure supplies to the crop (after mineralization)
            t = float(body.amount_kg) / 1000
            per_t = lambda v: None if v is None else round(float(v) * t, 3)
            n = {"N": per_t(org["n_kg_per_t"]), "P": per_t(org["p_kg_per_t"]), "K": per_t(org["k_kg_per_t"]), "S": None, "Zn": None}
            basis = f"FRG-2024 Appendix 6 (nutrient supplied per tonne, after mineralization), book p.{org['source_book_page']}"
        else:
            n = {k: None for k in n}
            basis = "unknown material: nutrient kg not computed (supply n_kg/p_kg/...)"
    return conn.execute(
        "insert into fertilizer_logs(land_id,crop_cycle_id,applied_on,material_kind,material_name,amount_kg,purpose,n_kg,p_kg,k_kg,s_kg,zn_kg,nutrient_basis,notes) "
        "values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) returning *",
        (land["id"], cid, body.applied_on, body.material_kind, body.material_name, body.amount_kg, body.purpose,
         n["N"], n["P"], n["K"], n["S"], n["Zn"], basis, body.notes)).fetchone()


@router.get("/lands/{land_id}/fertilizer-logs", tags=["history"])
def list_fertilizer(land=Depends(owned_land), conn=Depends(get_conn), limit: int = 200):
    return conn.execute("select * from fertilizer_logs where land_id=%s order by applied_on desc, created_at desc limit %s",
                        (land["id"], min(limit, 1000))).fetchall()


@router.delete("/lands/{land_id}/fertilizer-logs/{log_id}", status_code=204, tags=["history"])
def delete_fertilizer(log_id: UUID, land=Depends(owned_land), conn=Depends(get_conn)):
    if not conn.execute("delete from fertilizer_logs where id=%s and land_id=%s returning id", (log_id, land["id"])).fetchone():
        raise HTTPException(404, "log not found")


# ---- advice ---------------------------------------------------------------------------------------------------
@router.post("/lands/{land_id}/advice/irrigation", tags=["advice"])
def irrigation_advice(body: S.IrrigationAdviceIn, land=Depends(owned_land), conn=Depends(get_conn), weather=Depends(get_weather)):
    return _wrap(irr_svc.irrigation_advice, conn, land["id"], body.on or date.today(), weather, flowering=body.flowering,
                 percolation_scenario=body.percolation_scenario)


@router.post("/lands/{land_id}/advice/fertilizer", tags=["advice"])
def fertilizer_advice(body: S.FertilizerAdviceIn, land=Depends(owned_land), conn=Depends(get_conn)):
    soil = body.soil_test.model_dump(exclude_none=True) if body.soil_test else None
    return _wrap(fert_svc.fertilizer_advice, conn, land["id"], body.season, body.yield_goal_t_ha, soil, aman_type=body.aman_type)


@router.post("/lands/{land_id}/advice/variety", tags=["advice"])
def variety_advice(body: S.VarietyAdviceIn, land=Depends(owned_land), conn=Depends(get_conn)):
    return _wrap(var_svc.variety_advice, conn, land["id"], body.season, body.on or date.today(), body.needs or None,
                 body.max_duration_days, body.limit)


@router.get("/lands/{land_id}/advice", tags=["advice"])
def advice_history(land=Depends(owned_land), conn=Depends(get_conn), kind: str | None = None, limit: int = 20):
    return conn.execute("select id, kind, engine_version, input, output, created_at from advice_records "
                        "where land_id=%s and (%s::text is null or kind=%s) order by created_at desc limit %s",
                        (land["id"], kind, kind, min(limit, 100))).fetchall()


# ---- chat (LangGraph agent) -------------------------------------------------------------------------------------
@router.post("/chat", tags=["chat"])
def chat(body: S.ChatIn, user=Depends(current_user), conn=Depends(get_conn), agent=Depends(get_agent), weather=Depends(get_weather)):
    from agri.agent.chat import run_chat
    try:
        return _wrap(run_chat, conn, user, body.message, body.session_id, body.land_id, agent, weather)
    except HTTPException:
        raise
    except Exception as e:  # model/provider failure: answer with a clean 502 (a bare 500 carries no CORS headers)
        log.exception("chat agent failed")
        raise HTTPException(502, f"chat model unreachable: {type(e).__name__}")


@router.get("/lands/{land_id}/satellite", tags=["satellite"])
def satellite(land=Depends(owned_land), conn=Depends(get_conn)):
    try:
        return sat_svc.land_observation(conn, land, bd_today())
    except Exception as e:  # the public service is outside our control
        log.exception("satellite fetch failed")
        raise HTTPException(502, f"satellite service unreachable: {type(e).__name__}")


@router.post("/lands/{land_id}/disease", status_code=201, tags=["disease"])
def diagnose_disease(body: S.DiseaseIn, land=Depends(owned_land), conn=Depends(get_conn)):
    try:
        return _wrap(disease_svc.diagnose, conn, land["id"], body.spots, body.sign, body.image, body.parent_id, bd_today())
    except HTTPException:
        raise
    except Exception as e:  # no key, quota used up or provider failure
        log.exception("leaf diagnosis failed")
        raise HTTPException(502, f"image model unreachable: {type(e).__name__}")


@router.get("/lands/{land_id}/disease", tags=["disease"])
def disease_reports(land=Depends(owned_land), conn=Depends(get_conn)):
    return disease_svc.reports(conn, land["id"])


@router.get("/disease/follow-ups", tags=["disease"])
def disease_follow_ups(user=Depends(current_user), conn=Depends(get_conn)):
    return disease_svc.due_follow_ups(conn, user["id"], bd_today())


@router.post("/chat/speech", tags=["chat"])
def chat_speech(body: S.SpeechIn, user=Depends(current_user)):
    try:
        audio = speech.synthesize(body.text)
    except Exception as e:  # no key, quota used up or provider failure
        log.exception("speech synthesis failed")
        raise HTTPException(502, f"speech model unreachable: {type(e).__name__}")
    return Response(audio, media_type="audio/wav")


@router.get("/chat/sessions", tags=["chat"])
def chat_sessions(user=Depends(current_user), conn=Depends(get_conn)):
    return conn.execute("select * from chat_sessions where user_id=%s order by created_at desc limit 50", (user["id"],)).fetchall()


@router.get("/chat/sessions/{session_id}/messages", tags=["chat"])
def chat_messages(session_id: UUID, user=Depends(current_user), conn=Depends(get_conn)):
    if not conn.execute("select 1 from chat_sessions where id=%s and user_id=%s", (session_id, user["id"])).fetchone():
        raise HTTPException(404, "chat session not found")
    return conn.execute("select id, role, content, tool_calls, created_at from chat_messages where session_id=%s order by id", (session_id,)).fetchall()


# ---- farm money records ------------------------------------------------------------------------------------
@router.get("/lands/{land_id}/farm", tags=["farm"])
def farm_records(land=Depends(owned_land), conn=Depends(get_conn)):
    rows = farm_svc.entries(conn, land["id"])
    return {"entries": rows, "seasons": farm_svc.seasons(rows, float(land["area_decimal"]))}


@router.post("/lands/{land_id}/farm/entries", status_code=201, tags=["farm"])
def add_farm_entries(body: S.FarmEntriesIn, land=Depends(owned_land), conn=Depends(get_conn)):
    return farm_svc.add(conn, land["id"], body.season, body.year, body.source, body.entries)


@router.delete("/lands/{land_id}/farm/entries/{entry_id}", status_code=204, tags=["farm"])
def delete_farm_entry(entry_id: UUID, land=Depends(owned_land), conn=Depends(get_conn)):
    _wrap(farm_svc.delete, conn, land["id"], entry_id)


@router.post("/lands/{land_id}/farm/extract", tags=["farm"])
def extract_memo(body: S.MemoIn, land=Depends(owned_land)):
    try:
        data = base64.b64decode(body.file, validate=True) if body.file else None
    except ValueError:
        raise HTTPException(422, "bad_file")
    try:
        return {"rows": farm_svc.read_memo(data, body.mime.split(";")[0] if data else None, body.text.strip(), body.year)}
    except Exception as e:  # no key, quota used up, unreadable file or provider failure
        log.exception("memo reading failed")
        raise HTTPException(502, f"memo reading unavailable: {type(e).__name__}")


@router.get("/lands/{land_id}/farm/forecast", tags=["farm"])
def farm_forecast(season: S.Season, year: int, land=Depends(owned_land), conn=Depends(get_conn)):
    out = farm_svc.forecast(farm_svc.entries(conn, land["id"]), float(land["area_decimal"]), season, year)
    if out is None:
        raise HTTPException(503, "cost model not trained")
    return out


# ---- selling paddy -------------------------------------------------------------------------------------------
@router.get("/market/rice", tags=["market"])
def rice_prices():
    return market_svc.overview()


@router.get("/lands/{land_id}/farm/sell", tags=["market"])
def sell_or_keep(price: float = Query(gt=0, le=100_000, description="today's paddy price, taka per maund"),
                 months: int = Query(2, ge=1, le=3), storage: float = Query(0, ge=0, le=10_000),
                 loss: float = Query(1, ge=0, le=20), interest: float = Query(0, ge=0, le=20),
                 land=Depends(owned_land), conn=Depends(get_conn)):
    seasons = farm_svc.seasons(farm_svc.entries(conn, land["id"]), float(land["area_decimal"]))
    cost = next((s["cost_per_kg"] * market_svc.MAUND_KG for s in seasons if s["cost_per_kg"]), None)
    return _wrap(market_svc.decide, price, cost, months, storage, loss, interest, bd_today().month)


@router.get("/lands/{land_id}/weather", tags=["weather"])
def land_weather(land=Depends(owned_land)):
    try:
        return outlook_svc.outlook(float(land["latitude"]), float(land["longitude"]))
    except Exception as e:  # the public service is outside our control
        log.exception("weather fetch failed")
        raise HTTPException(502, f"weather service unreachable: {type(e).__name__}")
