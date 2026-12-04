
import csv
import math

from agri.domain.aez import lookup
from agri.paths import REFERENCE_DIR


def test_valid_location():
    result = lookup(24.58, 90.39)

    assert result["status"] in ("ok", "near_boundary")
    assert result["aez_no"] is not None
    assert result["aez_name"] is not None


def test_lat_lon_swapped():
    result = lookup(90.39, 24.58)

    assert result["status"] == "check_lat_lon"
    assert result["aez_no"] is None
    assert "swapped" in result["message"]


def test_outside_bangladesh():
    result = lookup(10.0, 80.0)

    assert result["status"] == "check_lat_lon"
    assert result["aez_no"] is None


def test_invalid_input():
    result = lookup("abc", 90.39)

    assert result["status"] == "check_lat_lon"
    assert result["aez_no"] is None


def test_nan_input():
    result = lookup(math.nan, 90.39)

    assert result["status"] == "check_lat_lon"
    assert result["aez_no"] is None


def test_near_boundary_has_neighbor():
    result = lookup(24.58, 90.39, boundary_km=1000)

    assert result["status"] == "near_boundary"
    assert result["aez_no"] is not None
    assert "neighbor" in result
    assert "neighbor_km" in result


def test_canonical_locations_file_matches_live_lookup():
    """data/reference/locations.csv must agree with the lookup (rebuild it with scripts/build_locations.py)."""
    with open(REFERENCE_DIR / "locations.csv", newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) >= 5
    for r in rows:
        res = lookup(float(r["latitude"]), float(r["longitude"]))
        assert str(res["aez_no"]) == r["aez_no"], r["location_id"]
        assert res["status"] == r["aez_status"], r["location_id"]
