"""Demo farmer for local development (agri-db seed --demo). Never run in production."""
from datetime import date, timedelta

from agri.domain import aez
from agri.security import hash_password

DEMO_PHONE = "+8801700000000"
DEMO_PASSWORD = "demo-pass-123"


# More fields in rice-growing areas, so the demo shows several regions.
# (name, lat, lon, area decimal, land type, soil, bund mm, crop: (season, variety, sown days ago, transplanted days ago) or None)
FIELDS = [
    ("হাওরের বোরো জমি (মিঠামইন, কিশোরগঞ্জ)", 24.418, 91.035, 99, "LL", "heavy_clay", 120, ("Boro", "BRRI_029", 17, None)),
    ("বরেন্দ্র জমি (মান্দা, নওগাঁ)", 24.776, 88.684, 50, "HL", "silty_clay", 100, ("Boro", "BRRI_089", 11, None)),
    ("উত্তরের জমি (বিরল, দিনাজপুর)", 25.633, 88.537, 40, "MHL", "sandy_loam", 100, ("Boro", "BRRI_028", 7, None)),
    ("শেরপুরের জমি (বগুড়া)", 24.640, 89.455, 66, "MHL", "silt_loam", 100, ("Boro", "BRRI_092", 14, None)),
    ("আমন জমি (বাকেরগঞ্জ, বরিশাল)", 22.553, 90.336, 80, "MLL", "silty_clay", 150, ("Aman", "BRRI_052", 155, 129)),
    ("চৌগাছার জমি (যশোর)", 23.262, 89.028, 33, "MHL", "clay_loam", 100, None),
]


def _add_fields(conn, uid) -> int:
    """Adds the extra fields the demo farmer does not have yet; returns how many were added."""
    added = 0
    for name, lat, lon, area, land_type, soil, bund, crop in FIELDS:
        if conn.execute("select 1 from lands where user_id=%s and name=%s", (uid, name)).fetchone():
            continue
        a = aez.lookup(lat, lon)
        land = conn.execute(
            "insert into lands(user_id,name,latitude,longitude,area_decimal,land_type,soil_type_id,bund_height_mm,aez_no,aez_status,aez_checked_at) "
            "values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,now()) returning id",
            (uid, name, lat, lon, area, land_type, soil, bund, a["aez_no"], a["status"])).fetchone()["id"]
        if soil == "clay_loam":  # no percolation rate in the guide for this soil
            conn.execute("update lands set percolation_mm_day=2.5 where id=%s", (land,))
        if crop:
            season, variety, sown, planted = crop
            conn.execute("insert into crop_cycles(land_id,variety_id,season,establishment,sowing_date,transplanting_date,status) "
                         "values (%s,%s,%s,'transplanted',%s,%s,'active')",
                         (land, variety, season, date.today() - timedelta(days=sown),
                          date.today() - timedelta(days=planted) if planted else None))
        added += 1
    return added


def seed_demo(conn) -> str:
    old = conn.execute("select id from users where phone=%s", (DEMO_PHONE,)).fetchone()
    if old:
        return f"demo farmer already exists, {_add_fields(conn, old['id'])} fields added"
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
    _add_fields(conn, uid)
    return f"demo farmer {DEMO_PHONE} / {DEMO_PASSWORD}"
