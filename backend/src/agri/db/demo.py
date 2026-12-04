"""Demo farmer for local development (agri-db seed --demo). Never run in production."""
from datetime import date, timedelta

from agri.domain import aez
from agri.security import hash_password

DEMO_PHONE = "+8801700000000"
DEMO_PASSWORD = "demo-pass-123"


def seed_demo(conn) -> str:
    if conn.execute("select 1 from users where phone=%s", (DEMO_PHONE,)).fetchone():
        return "demo farmer already exists"
    uid = conn.execute("insert into users(phone, full_name, password_hash, language) values (%s,'Demo Farmer',%s,'bn') returning id",
                       (DEMO_PHONE, hash_password(DEMO_PASSWORD))).fetchone()["id"]
    lat, lon = 24.6, 90.4          # Trishal (BD-MYM-01)
    a = aez.lookup(lat, lon)
    land = conn.execute(
        "insert into lands(user_id,name,latitude,longitude,area_decimal,land_type,soil_type_id,bund_height_mm,elevation_m,aez_no,aez_status,aez_checked_at) "
        "values (%s,'Demo plot',%s,%s,33,'MHL','clay_loam',100,14,%s,%s,now()) returning id",
        (uid, lat, lon, a["aez_no"], a["status"])).fetchone()["id"]
    # clay_loam has no percolation rate in the guide: the demo sets one explicitly
    conn.execute("update lands set percolation_mm_day=2.5 where id=%s", (land,))
    start = date.today() - timedelta(days=30)
    cyc = conn.execute("insert into crop_cycles(land_id,variety_id,season,establishment,transplanting_date,sowing_date,yield_goal_t_ha,status) "
                       "values (%s,'BRRI_028','Boro','transplanted',%s,%s,6.0,'active') returning id",
                       (land, start, start - timedelta(days=35))).fetchone()["id"]
    conn.execute("insert into irrigation_logs(land_id,crop_cycle_id,irrigated_on,amount_mm,method) values (%s,%s,%s,60,'AWD')",
                 (land, cyc, start + timedelta(days=10)))
    conn.execute("insert into fertilizer_logs(land_id,crop_cycle_id,applied_on,material_kind,material_name,amount_kg,purpose,n_kg,nutrient_basis) "
                 "values (%s,%s,%s,'chemical','Urea',6,'basal',2.76,'FRG-2024 composition table, book p.212')", (land, cyc, start))
    return f"demo farmer {DEMO_PHONE} / {DEMO_PASSWORD}"
