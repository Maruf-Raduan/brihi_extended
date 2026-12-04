"""Crop coefficient (Kc) curve and ETc, as in the project's Kc_ETc_Implementation guide.

Anchors: Kc_ini = Kc of the 'initial' row, Kc_mid = 'mid', Kc_end = 'late'. The stored 'development'
Kc (1.15 in the BRRI table) is NOT used: the guide interpolates the development stage between
Kc_ini and Kc_mid, and the late stage between Kc_mid and Kc_end.
"""
from __future__ import annotations

from dataclasses import dataclass

STAGES = ("initial", "development", "mid", "late")


@dataclass(frozen=True)
class KcStages:
    l_ini: int
    l_dev: int
    l_mid: int
    l_late: int
    kc_ini: float
    kc_mid: float
    kc_end: float

    @property
    def total_days(self) -> int:
        return self.l_ini + self.l_dev + self.l_mid + self.l_late

    @classmethod
    def from_rows(cls, rows: list[dict]) -> "KcStages":
        by = {r["stage"]: r for r in rows}
        missing = [s for s in STAGES if s not in by]
        if missing:
            raise ValueError(f"Kc rows missing stages: {missing}")
        return cls(int(by["initial"]["stage_length_days"]), int(by["development"]["stage_length_days"]),
                   int(by["mid"]["stage_length_days"]), int(by["late"]["stage_length_days"]),
                   float(by["initial"]["kc_value"]), float(by["mid"]["kc_value"]), float(by["late"]["kc_value"]))


@dataclass(frozen=True)
class KcResult:
    kc: float
    stage: str
    day: int
    kc_mid_adjusted: float
    kc_end_adjusted: float
    past_maturity: bool = False


def adjust(kc_tab: float, u2: float, rh_min: float, h: float) -> float:
    """Kc,mid / Kc,end climate adjustment: Kc_tab + [0.04(u2-2) - 0.004(RHmin-45)] (h/3)^0.3."""
    return kc_tab + (0.04 * (u2 - 2.0) - 0.004 * (rh_min - 45.0)) * (h / 3.0) ** 0.3


def kc_for_day(st: KcStages, day: int, u2: float | None = None, rh_min: float | None = None,
               h: float = 1.0) -> KcResult:
    """day is 1-based on the stage clock. With u2 and rh_min the mid and end values are climate-adjusted
    (FAO-56 applies the end adjustment only when Kc_end >= 0.45)."""
    if day < 1:
        raise ValueError("day must be >= 1")
    mid, end = st.kc_mid, st.kc_end
    if u2 is not None and rh_min is not None:
        mid = adjust(st.kc_mid, u2, rh_min, h)
        if st.kc_end >= 0.45:
            end = adjust(st.kc_end, u2, rh_min, h)
    b1 = st.l_ini
    b2 = b1 + st.l_dev
    b3 = b2 + st.l_mid
    b4 = b3 + st.l_late
    if day <= b1:
        return KcResult(st.kc_ini, "initial", day, mid, end)
    if day <= b2:
        kc = st.kc_ini + (day - b1) / st.l_dev * (mid - st.kc_ini)
        return KcResult(kc, "development", day, mid, end)
    if day <= b3:
        return KcResult(mid, "mid", day, mid, end)
    if day <= b4:
        kc = mid + (day - b3) / st.l_late * (end - mid)
        return KcResult(kc, "late", day, mid, end)
    return KcResult(end, "late", day, mid, end, past_maturity=True)


def etc(et0_mm: float, kc: float) -> float:
    return et0_mm * kc
