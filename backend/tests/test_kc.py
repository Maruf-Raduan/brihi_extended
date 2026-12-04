import pytest

from agri.domain.kc import KcStages, adjust, etc, kc_for_day

ST = KcStages(20, 30, 40, 25, 1.05, 1.20, 0.90)


def test_guide_worked_example_day35():
    r = kc_for_day(ST, 35)
    assert r.stage == "development"
    assert r.kc == pytest.approx(1.125)


def test_stage_boundaries():
    assert kc_for_day(ST, 1).kc == 1.05
    assert kc_for_day(ST, 20).stage == "initial"
    assert kc_for_day(ST, 50).kc == pytest.approx(1.20)
    assert kc_for_day(ST, 51).stage == "mid"
    assert kc_for_day(ST, 90).stage == "mid"
    assert kc_for_day(ST, 115).kc == pytest.approx(0.90)
    r = kc_for_day(ST, 130)
    assert r.past_maturity and r.kc == 0.90


def test_climate_adjustment():
    assert adjust(1.2, 2.0, 45.0, 1.0) == pytest.approx(1.2)
    assert adjust(1.2, 3.0, 45.0, 3.0) == pytest.approx(1.24)
    assert kc_for_day(ST, 60, u2=3.0, rh_min=45.0, h=3.0).kc == pytest.approx(1.24)


def test_bad_day():
    with pytest.raises(ValueError):
        kc_for_day(ST, 0)


def test_etc():
    assert etc(5.0, 1.125) == pytest.approx(5.625)
