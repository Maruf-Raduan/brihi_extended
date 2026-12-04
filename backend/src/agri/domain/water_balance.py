"""Daily field water balance and the AWD irrigation decision (Field_Water_Balance guide).

S = equivalent water depth in mm (above ground = tube depth; below ground = tube depth x drainable porosity).
Z = what the farmer reads on the perforated tube, mm relative to the soil surface.
"""
from __future__ import annotations

from dataclasses import dataclass


def z_to_s(z_mm: float, phi_d: float) -> float:
    return z_mm if z_mm >= 0 else z_mm * phi_d


def s_to_z(s_mm: float, phi_d: float) -> float:
    return s_mm if s_mm >= 0 else s_mm / phi_d


def effective_rain(s_t: float, rain_mm: float, h_bund_mm: float) -> float:
    """Rain the field can hold: everything up to the bund height, the rest runs off."""
    if s_t + rain_mm <= h_bund_mm:
        return rain_mm
    return max(h_bund_mm - s_t, 0.0)


@dataclass(frozen=True)
class DayResult:
    s_t: float
    pe: float
    etc: float
    percolation: float
    s_prov: float
    s_trigger: float
    irrigation: float        # recommended I (mm); 0 if none needed
    s_next: float            # S_{t+1} = S_prov + I
    trigger_hit: bool
    z_next: float            # simulated tube reading after the day


def daily_step(s_t: float, rain_mm: float, etc_mm: float, percolation_mm: float, h_bund_mm: float,
               z_trigger_mm: float, s_target_mm: float, phi_d: float, actual_irrigation_mm: float | None = None) -> DayResult:
    """One day. If `actual_irrigation_mm` is given (a past day with a logged irrigation) it is applied instead of
    the recommendation, so the state follows what the farmer really did."""
    pe = effective_rain(s_t, rain_mm, h_bund_mm)
    s_prov = s_t + pe - etc_mm - percolation_mm
    s_trigger = z_trigger_mm * phi_d if z_trigger_mm < 0 else z_trigger_mm
    hit = s_prov <= s_trigger
    rec = (s_target_mm - s_prov) if hit else 0.0
    applied = rec if actual_irrigation_mm is None else actual_irrigation_mm
    s_next = s_prov + applied
    return DayResult(s_t, pe, etc_mm, percolation_mm, s_prov, s_trigger, rec, s_next, hit, s_to_z(s_next, phi_d))
