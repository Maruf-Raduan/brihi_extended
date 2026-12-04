"""Test live Open-Meteo weather integration and irrigation calculation."""
import json
import urllib.request
from datetime import date, timedelta

BASE = "http://localhost:8000"


def req(path, method="GET", body=None, headers=None):
    url = f"{BASE}{path}"
    data = json.dumps(body).encode("utf-8") if body else None
    h = {"Content-Type": "application/json", **(headers or {})}
    request = urllib.request.Request(url, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(request) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        print(f"Error {e.code} on {path}: {e.read().decode('utf-8')}")
        raise


def test_weather_and_irrigation():
    # 1. Register/Login
    phone = f"0171{int(urllib.request.time.time()) % 10000000:07d}"
    auth = req("/auth/register", method="POST", body={"phone": phone, "full_name": "Weather Tester", "password": "password123", "language": "en"})
    token = auth["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Create Land at Mymensingh (24.56 N, 90.42 E)
    land = req("/lands", method="POST", headers=headers, body={
        "name": f"Weather Field {date.today()}",
        "latitude": 24.56,
        "longitude": 90.42,
        "area_decimal": 33.0,
        "land_type": "MHL",
        "soil_type_id": "silt_loam",
        "bund_height_mm": 150,
    })
    land_id = land["id"]

    # 3. Create active crop cycle (Boro transplanted 20 days ago)
    t_date = (date.today() - timedelta(days=20)).isoformat()
    req(f"/lands/{land_id}/cycles", method="POST", headers=headers, body={
        "season": "Boro",
        "variety_id": "BRRI_029",
        "status": "active",
        "transplanting_date": t_date,
        "establishment": "transplanted",
    })

    # 4. Request Irrigation Advice (Queries Open-Meteo live)
    print("Calling live Open-Meteo weather API through backend...")
    res = req(f"/lands/{land_id}/advice/irrigation", method="POST", headers=headers, body={"flowering": False})

    print("=" * 60)
    print("LIVE OPEN-METEO WEATHER & IRRIGATION ADVICE:")
    print(f"Date:                       {res.get('date')}")
    print(f"ET0 (Evapotranspiration):   {res.get('et0_mm')} mm/day (Calculated from live weather)")
    print(f"Crop Kc Coefficient:        {res.get('kc')}")
    print(f"Crop ETc (Water Used):      {res.get('etc_mm')} mm/day")
    print(f"Effective Rain Today:       {res.get('effective_rain_mm')} mm")
    print(f"Water Table Level (Z):      {res.get('water_depth_mm')} mm")
    print(f"IRRIGATE TODAY?             {'YES' if res.get('irrigate_today') else 'NO'}")
    if res.get('irrigate_today'):
        print(f"Water to Apply:             {res.get('irrigation_recommended_mm')} mm")
    print(f"Percolation Basis:          {res.get('percolation', {}).get('status')}")
    print("=" * 60)


if __name__ == "__main__":
    test_weather_and_irrigation()
