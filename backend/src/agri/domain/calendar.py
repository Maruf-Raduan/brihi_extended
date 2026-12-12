"""Date rules of the crop calendar. Pure functions; nothing here reads the database.

Fertilizer splits follow FRG-2024 p.72, but the guide gives growth stages, not days: panicle initiation (PI) is
estimated as harvest - 65 days (about 35 days reproductive + 30 days ripening). That figure has no source in this
project (CONTEXT.md A11), so every date derived from it is marked `estimated`.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

PI_BEFORE_HARVEST_DAYS = 65
MIN_DAYS_TO_SECOND_UREA = 10
# BRRI AWD factsheet p.7.6: stop irrigation 2 weeks before harvest (Boro: 15 days)
STOP_BEFORE_HARVEST_DAYS = {"Boro": 15}
STOP_BEFORE_HARVEST_DEFAULT = 14
FRG_PAGE = "72"
AWD_PAGE = "7.6"


@dataclass(frozen=True)
class Event:
    key: str
    date_from: date | None
    date_to: date | None
    estimated: bool
    source_page: str | None = None
    splits_n: bool = False  # takes one share of the season's nitrogen
    notes: tuple[str, ...] = ()


def harvest_date(expected: date | None, sowing: date | None, maturity_days: int | None) -> date | None:
    """The crop's own expected date, else seeding + BRRI duration (BRRI durations count from seeding)."""
    if expected is not None:
        return expected
    if sowing and maturity_days:
        return sowing + timedelta(days=int(maturity_days))
    return None


def build_events(season: str, establishment: str, sowing: date | None, transplanting: date | None,
                 harvest: date | None, harvest_estimated: bool) -> list[Event]:
    """Raises ValueError with a code naming what is missing or impossible."""
    direct = establishment == "direct_seeded"
    start = sowing if direct else transplanting
    if start is None:
        raise ValueError("no_sowing_date" if direct else "no_transplanting_date")
    if harvest is None:
        raise ValueError("no_harvest")
    if harvest <= start:
        raise ValueError("harvest_before_start")
    stop_days = STOP_BEFORE_HARVEST_DAYS.get(season, STOP_BEFORE_HARVEST_DEFAULT)
    if (not direct and sowing and sowing > start) or (harvest - start).days <= stop_days \
            or (harvest - date.min).days < PI_BEFORE_HARVEST_DAYS + 7:
        raise ValueError("bad_dates")

    pi = harvest - timedelta(days=PI_BEFORE_HARVEST_DAYS)
    out = [Event("basal", start, start, False, FRG_PAGE, True, ("light_soil_k",))]

    if direct and season == "Aman":
        # B. Aman: FRG p.48 excludes it from the three splits; p.72 gives broadcast rice two, at basal and maximum
        # tillering, which has no date here
        out.append(Event("urea_2", None, None, True, FRG_PAGE, True, ("baman_max_tillering",)))
    else:
        third = None if direct else pi - timedelta(days=7)
        end = pi if direct else third
        second = start + timedelta(days=(end - start).days // 2)
        if (second - start).days < MIN_DAYS_TO_SECOND_UREA:
            out.append(Event("urea_2", None, None, True, FRG_PAGE, True, ("short_duration",)))
        else:
            out.append(Event("urea_2", second, second, True, FRG_PAGE, True))
        if third is not None:
            if third > start:
                out.append(Event("urea_3", third, pi - timedelta(days=5), True, FRG_PAGE, True))
            else:
                out.append(Event("urea_3", None, None, True, FRG_PAGE, True, ("short_duration",)))

    stop = harvest - timedelta(days=stop_days)
    out.append(Event("stop_irrigation", stop, stop, harvest_estimated, AWD_PAGE))
    out.append(Event("harvest", harvest, harvest, harvest_estimated))
    return out
