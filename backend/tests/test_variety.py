import csv
from datetime import date

import pytest

from agri.domain import variety as V
from agri.paths import REFERENCE_DIR

SEASONS = list(csv.DictReader(open(REFERENCE_DIR / "brri" / "variety_seasons.csv", encoding="utf-8-sig")))


def test_every_land_type_text_is_understood():
    for t in {r["land_type"] for r in SEASONS if r["land_type"]}:
        assert V.parse_land_types(t), t


def test_every_transplanting_window_is_understood():
    for t in {r["transplanting_window"] for r in SEASONS if r["transplanting_window"]}:
        assert V.parse_windows(t), t


def test_land_type_literal_and_range_readings():
    assert V.parse_land_types("উঁচু, মধ্যম উঁচু ও নিচু জমি") == {"HL", "MHL", "LL"}  # MLL not named -> not assumed
    assert V.parse_land_types("মাঝারি উঁচু থেকে মাঝারি নিচু") == {"MHL", "MLL"}
    assert V.parse_land_types("সেচ নির্ভর উঁচু ও মাঝারি উঁচু, এবং মাঝারি নিচু ও নিচু জমি") == {"HL", "MHL", "MLL", "LL"}
    assert V.parse_land_types("") is None


def test_windows_cross_year_and_typos():
    w = V.parse_windows("২০ ডিসেম্বর- ১০ জানুয়ারি")
    assert V.in_window(w, date(2025, 12, 20)) and V.in_window(w, date(2026, 1, 10)) and V.in_window(w, date(2025, 12, 31))
    assert not V.in_window(w, date(2025, 12, 19)) and not V.in_window(w, date(2026, 1, 11))
    assert V.parse_windows("১০ ডিসেম্বর- ২ ৫ ডিসেম্বর") == [((12, 10), (12, 25))]
    assert len(V.parse_windows("২৪ মার্চ- ২৩ এপ্রিল / ১৮ এপ্রিল-১০ মে")) == 2
    assert V.parse_windows("") is None


def row(i, season="Boro", y=6.0, d=140, lt="উঁচু ও মধ্যম উঁচু জমি", win="২০ ডিসেম্বর- ১০ জানুয়ারি", **tags):
    base = dict(variety_id=i, variety_name=i, variety_name_bn=None, season=season, maturity_days=d, yield_t_ha=y, source_url=None,
                land_type=lt, transplanting_window=win, seedling_age_text="35", frg_dose_tier=None, salinity_tolerant=False,
                drought_tolerant=False, flood_tolerant=False, cold_tolerant=False, tidal_suitable=False, haor_suitable=False,
                char_suitable=False)
    return {**base, **tags}


def test_filter_rank_and_reasons():
    rows = [row("A", y=7.0), row("B", y=8.0, d=150), row("C", y=9.0, lt="মধ্যম উঁচু ও মধ্যম নিচু জমি"),  # land mismatch (HL)
            row("D", y=9.5, win="১৫ আগস্ট-২৫ আগস্ট"), row("E", season="Aman", y=9.9), row("F", season=None, y=9.9),
            row("G", y=6.5, salinity_tolerant=True), row("H", y=8.0, d=145)]
    r = V.recommend(rows, season="Boro", land_type="HL", on=date(2026, 1, 5))
    assert [v["variety_id"] for v in r["recommended"]] == ["H", "B", "A", "G"]  # tie 8.0 -> shorter duration first
    assert r["excluded_counts"] == {"other_season": 1, "no_season_in_brri_data": 1, "land_type_mismatch": 1, "outside_window": 1,
                                    "missing_stress_tag": 0, "too_long": 0}
    assert all(v["reasons"] for v in r["recommended"])
    s = V.recommend(rows, season="Boro", land_type="HL", on=date(2026, 1, 5), needs=["salinity"])
    assert [v["variety_id"] for v in s["recommended"]] == ["G"]
    m = V.recommend(rows, season="Boro", land_type="HL", on=date(2026, 1, 5), max_duration_days=140)
    assert [v["variety_id"] for v in m["recommended"]] == ["A", "G"]


def test_unknown_data_is_not_a_reason_to_exclude():
    r = V.recommend([row("A", lt=None, win=None)], season="Boro", land_type="HL", on=date(2026, 1, 5))
    assert r["recommended"][0]["window_status"] == "no_window_data"
    with pytest.raises(ValueError):
        V.recommend([], season="Boro", land_type="HL", on=date(2026, 1, 5), needs=["nonsense"])
