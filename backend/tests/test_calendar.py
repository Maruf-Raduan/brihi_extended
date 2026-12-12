from datetime import date

import pytest

from agri.domain import calendar as C

SOWN, PLANTED, HARVEST = date(2026, 1, 1), date(2026, 2, 10), date(2026, 5, 21)


def events(season="Boro", est="transplanted", sowing=SOWN, planted=PLANTED, harvest=HARVEST, estimated=True):
    return {e.key: e for e in C.build_events(season, est, sowing, planted, harvest, estimated)}


def test_transplanted_boro_dates():
    e = events()
    assert (e["basal"].date_from, e["basal"].estimated, e["basal"].source_page) == (PLANTED, False, "72")
    assert (e["urea_3"].date_from, e["urea_3"].date_to) == (date(2026, 3, 10), date(2026, 3, 12))
    assert e["urea_2"].date_from == date(2026, 2, 24)
    assert e["urea_2"].estimated and e["urea_3"].estimated
    assert e["stop_irrigation"].date_from == date(2026, 5, 6)
    assert e["harvest"].date_from == HARVEST and e["harvest"].estimated


def test_other_seasons_stop_irrigation_14_days_before():
    assert events(season="Aus")["stop_irrigation"].date_from == date(2026, 5, 7)


def test_entered_harvest_is_not_estimated():
    e = events(estimated=False)
    assert not e["harvest"].estimated and not e["stop_irrigation"].estimated
    assert e["urea_3"].estimated


def test_direct_seeded_boro_has_two_splits():
    e = events(est="direct_seeded", planted=None)
    assert "urea_3" not in e
    assert e["basal"].date_from == SOWN
    assert e["urea_2"].date_from == date(2026, 2, 7)  # midpoint of sowing 01-01 and PI 03-17


def test_direct_seeded_aman_has_two_splits_and_no_date_for_the_second():
    e = events(season="Aman", est="direct_seeded", planted=None)
    assert "urea_3" not in e
    assert e["basal"].splits_n and e["urea_2"].splits_n
    assert e["urea_2"].date_from is None and "baman_max_tillering" in e["urea_2"].notes


@pytest.mark.parametrize("kw", [
    dict(planted=date(2025, 12, 1)),                       # transplanted before it was sown
    dict(harvest=date(2026, 2, 20)),                       # irrigation would stop before transplanting
    dict(sowing=date(1, 1, 1), planted=date(1, 1, 2), harvest=date(1, 2, 1)),  # date arithmetic underflows
])
def test_impossible_date_orders_are_refused(kw):
    with pytest.raises(ValueError, match="bad_dates"):
        events(**kw)


def test_short_variety_second_urea_has_no_date():
    e = events(harvest=date(2026, 4, 30))  # PI 02-24, 3rd split 02-17, midpoint 3 days after planting
    assert e["urea_2"].date_from is None and e["urea_2"].date_to is None


@pytest.mark.parametrize("kw,code", [
    (dict(planted=None), "no_transplanting_date"),
    (dict(est="direct_seeded", sowing=None, planted=None), "no_sowing_date"),
    (dict(harvest=None), "no_harvest"),
    (dict(harvest=date(2026, 2, 1)), "harvest_before_start"),
])
def test_missing_or_impossible_data(kw, code):
    with pytest.raises(ValueError, match=code):
        events(**kw)


def test_harvest_date():
    assert C.harvest_date(date(2026, 5, 1), SOWN, 140) == date(2026, 5, 1)
    assert C.harvest_date(None, SOWN, 140) == date(2026, 5, 21)
    assert C.harvest_date(None, None, 140) is None
    assert C.harvest_date(None, SOWN, None) is None


@pytest.mark.parametrize("season,establishment,printed,expected", [
    ("Aman", "transplanted", ["B. Aman"], None),        # only the broadcast pattern is printed: not this crop's dose
    ("Aus", "transplanted", ["D. Aus"], None),
    ("Aus", "transplanted", ["T. Aus", "D. Aus"], "T. Aus"),
    ("Aman", "direct_seeded", ["T. Aman", "B. Aman"], "B. Aman"),
    ("Boro", "direct_seeded", ["Boro"], "Boro"),
])
def test_zone_pattern_must_match_how_the_crop_was_planted(monkeypatch, season, establishment, printed, expected):
    from agri.services import calendar as S

    class NoSavedAdvice:
        def execute(self, *a):
            return self

        def fetchone(self):
            return None

    monkeypatch.setattr(S, "fertilizer_advice", lambda *a, **k: {"method": "zone_pattern", "options": [{"season": p} for p in printed]})
    cyc = {"season": season, "establishment": establishment, "created_at": None, "yield_goal_t_ha": None}
    got, _ = S._fertilizer_option(NoSavedAdvice(), "land", cyc)
    assert (got and got["season"]) == expected
