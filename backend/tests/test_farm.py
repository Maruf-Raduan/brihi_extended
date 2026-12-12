from fastapi.testclient import TestClient

from agri.services import cost_model as cm
from agri.services import farm


def row(year, kind, category=None, amount=None, kg=None, season="Boro"):
    return {"year": year, "season": season, "kind": kind, "category": category, "amount_bdt": amount, "qty_kg": kg}


def test_seasons_are_added_up_and_unknowns_stay_unknown():
    rows = [row(2025, "expense", "labor", 1200), row(2025, "expense", "labor", 800), row(2025, "harvest", kg=400),
            row(2025, "income", amount=5000), row(2026, "expense", "seed", 500)]
    new, old = farm.seasons(rows, 50)
    assert old["cost"] == 2000 and old["profit"] == 3000 and old["cost_per_kg"] == 5 and old["cost_per_decimal"] == 40
    assert new["cost"] == 500 and new["profit"] is None and new["cost_per_kg"] is None


def test_the_forecast_follows_the_farmers_own_history():
    cheap = [row(y, "expense", "labor", 3000) for y in (2024, 2025)]
    dear = [row(y, "expense", "labor", 30000) for y in (2024, 2025)]
    low, high = (farm.forecast(r, 50, "Boro", 2026) for r in (cheap, dear))
    assert low["total"]["low"] <= low["total"]["expected"] <= low["total"]["high"]
    assert high["total"]["expected"] > low["total"]["expected"] and low["seasons_used"] == 2
    assert abs(sum(low["by_category"].values()) - low["total"]["expected"]) <= len(cm.CATEGORIES)
    empty = farm.forecast([], 50, "Boro", 2026)
    assert empty["confidence"] == "low" and empty["own_average"] is None and empty["synthetic"]


def test_a_memo_row_keeps_doubt_visible():
    out = farm.clean(farm.Row(kind="expense", entry_date="12 Jan", amount_bdt=-5))
    assert out["category"] == "other" and out["entry_date"] is None and out["amount_bdt"] is None and out["uncertain"]


def test_save_list_forecast_and_delete(db_ready, monkeypatch):
    from agri.api.app import create_app

    monkeypatch.setattr(farm, "read_memo", lambda data, mime, text, year: [{"kind": "expense"}])
    with TestClient(create_app()) as client:
        def signup(phone):
            token = client.post("/auth/register", json={"phone": phone, "full_name": "Money Farmer",
                                                        "password": "password123"}).json()["access_token"]
            return {"Authorization": f"Bearer {token}"}

        me, other = signup("+8801733333601"), signup("+8801733333602")
        land = client.post("/lands", headers=me, json={"name": "Money plot", "latitude": 24.6, "longitude": 90.4,
                                                       "area_decimal": 33}).json()["id"]
        url = f"/lands/{land}/farm"
        good = {"season": "Boro", "year": 2025, "source": "memo",
                "entries": [{"kind": "expense", "category": "fertilizer", "item": "ইউরিয়া", "amount_bdt": 2800},
                            {"kind": "harvest", "qty_kg": 700}]}
        assert client.post(f"{url}/entries", headers=other, json=good).status_code == 404
        bad = {**good, "entries": [{"kind": "expense", "category": "labor"}]}
        assert client.post(f"{url}/entries", headers=me, json=bad).status_code == 422

        saved = client.post(f"{url}/entries", headers=me, json=good)
        assert saved.status_code == 201, saved.text
        data = client.get(url, headers=me).json()
        assert data["seasons"][0]["cost"] == 2800 and data["seasons"][0]["cost_per_kg"] == 4
        assert client.get(f"{url}/forecast?season=Boro&year=2026", headers=me).json()["seasons_used"] == 1
        assert client.post(f"{url}/extract", headers=me, json={"year": 2026, "text": "সেচ ৮০০"}).status_code == 200
        assert client.post(f"{url}/extract", headers=me, json={"year": 2026}).status_code == 422
        assert client.delete(f"{url}/entries/{saved.json()[0]['id']}", headers=me).status_code == 204
        assert len(client.get(url, headers=me).json()["entries"]) == 1


def test_the_shap_effects_multiply_back_to_the_model_estimate():
    history = [300.0, 340.0]
    out = cm.explain("Boro", "total", 50, history)
    value = out["start"]
    for effect in out["effects"]:
        value *= 1 + effect["pct"] / 100
    row, anchor = cm.features("Boro", "total", 50, history)
    middle = anchor * __import__("math").exp(cm._models()["expected"].predict([row])[0])
    assert abs(value / middle - 1) < 0.002
