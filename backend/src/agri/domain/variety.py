"""Rice variety recommendation: rule-based filter + rank over the BRRI variety data. Pure functions, no DB.

What it does (and does not do)
  * FILTERS by facts BRRI prints per variety: season, land-type text (Bangla), transplanting window, optional
    stress tolerance tags and maximum field duration.
  * RANKS the survivors (varieties whose window was checked come before those with no window data) by BRRI's printed average yield (t/ha), shorter duration breaking ties.
  * Every returned variety carries the reasons it passed, so the answer can be explained and audited.
  * It does NOT use `variety_location_suitability` (YES/NO/CONDITIONAL): no script in the repo generates it (CONTEXT O8).
  * The BRRI yield is a variety average from BRRI trials, not a prediction for the farmer's field.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import date

LAND_ORDER = ["HL", "MHL", "MLL", "LL"]  # high, medium-high, medium-low, low (VLL is not named by any BRRI text)

_BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_MONTHS = {
    "জানুয়ারি": 1, "জানুয়ারী": 1, "ফেব্রুয়ারি": 2, "ফেব্রুয়ারী": 2, "মার্চ": 3, "এপ্রিল": 4, "মে": 5, "জুন": 6,
    "জুলাই": 7, "আগস্ট": 8, "অগাস্ট": 8, "সেপ্টেম্বর": 9, "অক্টোবর": 10, "নভেম্বর": 11, "ডিসেম্বর": 12,
}
_MONTH_RE = "|".join(sorted((unicodedata.normalize("NFC", m) for m in _MONTHS), key=len, reverse=True))
_TOKEN = re.compile(rf"\d+|{_MONTH_RE}")
_LAND_TOKEN = re.compile(r"(?:মধ্যম|মাঝারি)\s*উঁচু|(?:মধ্যম|মাঝারি)\s*নিচু|উঁচু|নিচু|থেকে")


def _norm(text: str) -> str:
    return unicodedata.normalize("NFC", text or "").translate(_BN_DIGITS)


# ---------------------------------------------------------------- land type
def parse_land_types(text: str | None) -> set[str] | None:
    """BRRI land-type phrase -> set of codes in {HL, MHL, MLL, LL}. None when there is no text or nothing recognised.

    'A থেকে B' (from A to B) is a range over HL<MHL<MLL<LL; otherwise every named class is taken literally,
    e.g. 'উঁচু, মধ্যম উঁচু ও নিচু' = HL, MHL, LL (MLL is not named, so it is not assumed)."""
    t = _norm(text)
    found: list[str] = []
    for m in _LAND_TOKEN.finditer(t):
        tok = re.sub(r"\s+", " ", m.group(0))
        if tok == "থেকে":
            found.append("..")
        elif tok.endswith("উঁচু"):
            found.append("MHL" if tok != "উঁচু" else "HL")
        else:
            found.append("MLL" if tok != "নিচু" else "LL")
    if not [f for f in found if f != ".."]:
        return None
    out: set[str] = set()
    for idx, f in enumerate(found):
        if f == "..":
            continue
        out.add(f)
        if idx >= 2 and found[idx - 1] == ".." and found[idx - 2] != "..":
            a, b = LAND_ORDER.index(found[idx - 2]), LAND_ORDER.index(f)
            out.update(LAND_ORDER[min(a, b): max(a, b) + 1])
    return out


# ---------------------------------------------------------------- date windows
def parse_windows(text: str | None) -> list[tuple[tuple[int, int], tuple[int, int]]] | None:
    """Bangla date range(s), e.g. '২০ ডিসেম্বর- ১০ জানুয়ারি' -> [((12,20),(1,10))]; '/' separates alternatives.
    None when empty or not understood."""
    t = _norm(text)
    if not t.strip():
        return None
    windows = []
    for part in t.split("/"):
        part = re.sub(r"(?<=\d)\s+(?=\d)", "", part)  # '2 5' typo for 25
        pending: list[int] = []
        points: list[tuple[int, int]] = []
        for tok in _TOKEN.findall(part):
            if tok.isdigit():
                pending.append(int(tok))
            else:
                points += [(_MONTHS[tok], d) for d in pending]
                pending = []
        if pending or len(points) != 2 or any(not (1 <= d <= 31) for _, d in points):
            return None
        windows.append((points[0], points[1]))
    return windows


def _doy(m: int, d: int) -> int:
    return date(2001, m, d).timetuple().tm_yday  # non-leap reference year


def in_window(windows, on: date) -> bool:
    x = _doy(on.month, min(on.day, 28) if (on.month, on.day) == (2, 29) else on.day)
    for (m1, d1), (m2, d2) in windows:
        a, b = _doy(m1, d1), _doy(m2, d2)
        if (a <= x <= b) if a <= b else (x >= a or x <= b):
            return True
    return False


# ---------------------------------------------------------------- recommend
STRESS_TAGS = {"salinity": "salinity_tolerant", "drought": "drought_tolerant", "flood": "flood_tolerant",
               "cold": "cold_tolerant", "tidal": "tidal_suitable", "haor": "haor_suitable", "char": "char_suitable"}


def recommend(rows: list[dict], *, season: str, land_type: str | None, on: date, needs: list[str] | None = None,
              max_duration_days: int | None = None, limit: int = 5) -> dict:
    """rows: one dict per variety (varieties + variety_seasons + variety_stress_tags columns joined)."""
    needs = needs or []
    bad = [n for n in needs if n not in STRESS_TAGS]
    if bad:
        raise ValueError(f"unknown need(s) {bad}; choose from {sorted(STRESS_TAGS)}")
    excluded = {"other_season": 0, "no_season_in_brri_data": 0, "land_type_mismatch": 0, "outside_window": 0,
                "missing_stress_tag": 0, "too_long": 0}
    ok = []
    for r in rows:
        if r["season"] is None:
            excluded["no_season_in_brri_data"] += 1
            continue
        if r["season"] != season:
            excluded["other_season"] += 1
            continue
        why = [f"BRRI lists it for {season}"]
        if land_type == "VLL":
            lt_note = "land type VLL is not named in any BRRI land-type text; not filtered"
            why.append(lt_note)
        elif land_type:
            lts = parse_land_types(r.get("land_type"))
            if lts is None:
                why.append("BRRI gives no readable land-type text; land type not checked")
            elif land_type not in lts:
                excluded["land_type_mismatch"] += 1
                continue
            else:
                why.append(f"BRRI land type '{r['land_type']}' includes {land_type}")
        wins = parse_windows(r.get("transplanting_window"))
        if wins is None:
            window_status = "no_window_data"
            why.append("no transplanting window in BRRI data; date not checked")
        elif in_window(wins, on):
            window_status = "in_window"
            why.append(f"{on:%d %b} is inside BRRI transplanting window '{r['transplanting_window'].strip()}'")
        else:
            excluded["outside_window"] += 1
            continue
        if any(not r.get(STRESS_TAGS[n]) for n in needs):
            excluded["missing_stress_tag"] += 1
            continue
        if needs:
            why.append("tagged tolerant/suitable for: " + ", ".join(needs))
        dur = r.get("maturity_days")
        if max_duration_days is not None and dur is not None and dur > max_duration_days:
            excluded["too_long"] += 1
            continue
        ok.append({"variety_id": r["variety_id"], "name": r["variety_name"], "name_bn": r.get("variety_name_bn"),
                   "yield_t_ha": None if r["yield_t_ha"] is None else float(r["yield_t_ha"]),
                   "maturity_days": dur, "window_status": window_status,
                   "seedling_age": r.get("seedling_age_text"), "transplanting_window": r.get("transplanting_window"),
                   "frg_dose_tier": r.get("frg_dose_tier"), "reasons": why, "source_url": r.get("source_url")})
    ok.sort(key=lambda v: (v["window_status"] != "in_window", -(v["yield_t_ha"] or -1), v["maturity_days"] or 9999, v["variety_id"]))
    for rank, v in enumerate(ok, 1):
        v["rank"] = rank
    return {"candidates": len(ok), "recommended": ok[:limit], "excluded_counts": excluded}
