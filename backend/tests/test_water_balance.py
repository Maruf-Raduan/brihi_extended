import pytest

from agri.domain.water_balance import daily_step, effective_rain, s_to_z, z_to_s


def test_conversions():
    assert z_to_s(30, 0.15) == 30
    assert z_to_s(-150, 0.15) == pytest.approx(-22.5)
    assert s_to_z(-22.5, 0.15) == pytest.approx(-150)
    assert s_to_z(20, 0.15) == 20


def test_effective_rain_bund():
    assert effective_rain(10, 20, 100) == 20
    assert effective_rain(90, 30, 100) == pytest.approx(10)
    assert effective_rain(120, 30, 100) == 0


def test_guide_example_irrigation_72_5():
    r = daily_step(s_t=-20.0, rain_mm=0, etc_mm=5.0, percolation_mm=2.5, h_bund_mm=100,
                   z_trigger_mm=-150, s_target_mm=50, phi_d=0.15)
    assert r.s_prov == pytest.approx(-27.5)
    assert r.s_trigger == pytest.approx(-22.5)
    assert r.trigger_hit and r.irrigation == pytest.approx(77.5)
    assert r.s_next == pytest.approx(50)
    r2 = daily_step(-15.0, 0, 5.0, 2.5, 100, -150, 50, 0.15)
    assert r2.s_prov == pytest.approx(-22.5) and r2.irrigation == pytest.approx(72.5)


def test_no_irrigation_when_wet():
    r = daily_step(50, 0, 5, 2, 100, -150, 50, 0.15)
    assert not r.trigger_hit and r.irrigation == 0 and r.s_next == pytest.approx(43)


def test_flowering_trigger_zero():
    r = daily_step(5, 0, 5, 2, 100, 0, 50, 0.15)
    assert r.trigger_hit and r.irrigation == pytest.approx(52)


def test_actual_irrigation_overrides():
    r = daily_step(-15, 0, 5, 2.5, 100, -150, 50, 0.15, actual_irrigation_mm=0)
    assert r.s_next == pytest.approx(-22.5)
