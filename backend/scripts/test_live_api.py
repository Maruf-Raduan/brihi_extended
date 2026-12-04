"""Quick end-to-end test against the running live Docker API container."""
import json
import urllib.request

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
        print(f"HTTP ERROR {e.code}: {e.read().decode('utf-8')}")
        raise


def run():
    print("=" * 60)
    print("1. Testing Health Endpoint (/health)...")
    h = req("/health")
    print(f"   Status: {h.get('status')} | Version: {h.get('version')}")

    print("\n2. Testing AEZ Point-in-Polygon Lookup (/reference/aez)...")
    aez = req("/reference/aez?lat=24.56&lon=90.42")
    print(f"   Coordinates (24.56, 90.42) -> AEZ {aez.get('aez_no')}: {aez.get('aez_name')} (Status: {aez.get('status')})")

    print("\n3. Testing Farmer Registration (/auth/register)...")
    user_payload = {
        "phone": f"01700{int(urllib.request.time.time()) % 1000000:06d}",
        "full_name": "Abdul Karim",
        "password": "farmerpassword123",
        "language": "bn",
    }
    auth = req("/auth/register", method="POST", body=user_payload)
    token = auth["access_token"]
    user_id = auth["user"]["id"]
    headers = {"Authorization": f"Bearer {token}"}
    print(f"   Created Farmer: {auth['user']['full_name']} (ID: {user_id})")

    print("\n4. Testing Land Creation with Auto-AEZ Tagging (POST /lands)...")
    land_payload = {
        "name": "North Field",
        "latitude": 24.56,
        "longitude": 90.42,
        "area_decimal": 33.0,
        "land_type": "MHL",
        "soil_type_id": "silt_loam",
        "bund_height_mm": 150,
    }
    land = req("/lands", method="POST", body=land_payload, headers=headers)
    land_id = land["id"]
    print(f"   Land '{land['name']}' saved! AEZ automatically set to: {land['aez_no']} ({land['aez_status']})")

    print("\n5. Testing Variety Advice Engine (POST /lands/{id}/advice/variety)...")
    var_payload = {"season": "Boro", "limit": 3}
    var_advice = req(f"/lands/{land_id}/advice/variety", method="POST", body=var_payload, headers=headers)
    print(f"   Recommended {len(var_advice['recommended'])} Boro varieties for Medium-High Land (MHL):")
    for v in var_advice["recommended"]:
        print(f"   - {v['name']}: {v['yield_t_ha']} t/ha, {v['maturity_days']} days maturity")

    print("\n6. Testing Fertilizer Recommendation (POST /lands/{id}/advice/fertilizer)...")
    fert_payload = {
        "season": "Boro",
        "yield_goal_t_ha": 7.5,
        "soil_test": {
            "N": 0.12,
            "P": 18.5,
            "K": 0.15,
            "S": 15.0,
            "Zn": 1.0,
        },
    }
    fert = req(f"/lands/{land_id}/advice/fertilizer", method="POST", body=fert_payload, headers=headers)
    opt = fert["options"][0]
    print(f"   Table: {opt['table_id']} (Method: {fert['method']})")
    print("   Nutrient requirements and recommended fertilizer products:")
    for d in opt["doses"]:
        sc = d.get('soil_class') or 'N/A'
        print(f"   - {d['nutrient']:<2} (Soil: {sc:<8}) -> {d['product']:<25}: {d['product_min_kg_ha']} - {d['product_max_kg_ha']} kg/ha (Page {d['page']})")

    print("\n" + "=" * 60)
    print("ALL API ENDPOINTS FUNCTIONING PERFECTLY!")
    print("=" * 60)


if __name__ == "__main__":
    run()
