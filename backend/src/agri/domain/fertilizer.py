"""Fertilizer advice from BARC FRG-2024: soil-test classification (Ch.7 tables) and zone patterns (Ch.8).

Pure functions over rows read from the reference tables; nothing here invents a number. Every returned dose
carries the book page it came from. Appendix 9 organic-manure adjustment is NOT applied (open item, see CONTEXT.md).
"""
from __future__ import annotations

from dataclasses import dataclass, field

DOSE_NUTRIENTS = ("N", "P", "K", "S", "Zn")
CLASS_ORDER = ("Very low", "Low", "Medium", "Optimum", "High", "Very high")
RESPONSE_CLASSES = CLASS_ORDER[:4]          # dose tables exist only for these four
SQM_PER_DECIMAL = 40.46856                   # 1 decimal (shatak) = 40.46856 m2 ; 1 ha = 247.105 decimal
HA_TO_DECIMAL = 247.105

# which interpretation row set applies to rice for each nutrient
INTERP_APPLIES_TO = {"N": "all crops", "P": "wetland rice", "K": "all crops", "S": "all crops", "Zn": "all crops"}

# product used for the farmer-facing quantity; conversion factor comes from Appendix 10 (book p.220)
PRODUCT_FOR = {"N": "Urea", "P": "TSP or DAP", "K": "MOP", "S": "Gypsum", "Zn": "ZnSO4.H2O"}


@dataclass(frozen=True)
class Classified:
    nutrient: str
    value: float
    unit: str
    soil_class: str
    page: str | None


def classify(nutrient: str, value: float, interp_rows: list[dict]) -> Classified:
    """Map a soil-test value to a class using the printed ranges (book p.215-216)."""
    applies = INTERP_APPLIES_TO.get(nutrient)
    if applies is None:
        raise ValueError(f"no soil-test interpretation for nutrient {nutrient!r}")
    rows = [r for r in interp_rows if r["nutrient"] == nutrient and r["applies_to"] == applies]
    if not rows:
        raise ValueError(f"no interpretation rows for {nutrient}/{applies}")
    rows.sort(key=lambda r: CLASS_ORDER.index(r["soil_class"]))
    chosen = rows[-1]
    for r in rows:
        up = r["upper_value"]
        if up is not None and value <= float(up):
            chosen = r
            break
    return Classified(nutrient, value, chosen["unit"], chosen["soil_class"], chosen.get("source_book_page"))


@dataclass
class NutrientDose:
    nutrient: str
    soil_class: str | None
    min_kg_ha: float | None
    max_kg_ha: float | None
    as_printed: str | None
    page: str | None
    note: str | None = None
    product: str | None = None
    product_min_kg_ha: float | None = None
    product_max_kg_ha: float | None = None
    product_factor: float | None = None


@dataclass
class Advice:
    method: str                      # 'soil_test' | 'zone_pattern'
    table_id: str | None
    season: str
    yield_goal_t_ha: float | None
    doses: list[NutrientDose] = field(default_factory=list)
    organic_t_ha_as_printed: str | None = None
    warnings: list[str] = field(default_factory=list)
    pages: list[str] = field(default_factory=list)
    patterns: list[str] = field(default_factory=list)  # Ch.8 cropping patterns this dose is printed for


def _factor(conv_rows: list[dict], nutrient: str, product: str) -> float | None:
    for r in conv_rows:
        if r["nutrient"] == nutrient and r["fertilizer"] == product:
            return float(r["multiply_by"])
    return None


def _with_products(d: NutrientDose, conv_rows: list[dict]) -> NutrientDose:
    prod = PRODUCT_FOR.get(d.nutrient)
    f = _factor(conv_rows, d.nutrient, prod) if prod else None
    if f is not None:
        d.product, d.product_factor = prod, f
        d.product_min_kg_ha = None if d.min_kg_ha is None else round(d.min_kg_ha * f, 1)
        d.product_max_kg_ha = None if d.max_kg_ha is None else round(d.max_kg_ha * f, 1)
    return d


def pick_dose_table(tables: list[dict], season: str, yield_goal: float | None) -> tuple[str, float, list[str]]:
    """Return (table_id, goal, warnings) for a season; exact goal if given, else raise with the choices."""
    goals = sorted({(r["table_id"], float(r["yield_goal_t_ha"])) for r in tables if r["season"] == season},
                   key=lambda x: x[1])
    if not goals:
        raise ValueError(f"no FRG dose table for season {season!r}")
    if yield_goal is None:
        raise ValueError(f"yield_goal_t_ha required for {season}; available: {[g for _, g in goals]}")
    for tid, g in goals:
        if abs(g - yield_goal) < 1e-9:
            return tid, g, []
    raise ValueError(f"no {season} table for yield goal {yield_goal}; available: {[g for _, g in goals]}")


def advice_from_soil_test(season: str, yield_goal: float | None, soil: dict[str, float], dose_rows: list[dict],
                          interp_rows: list[dict], conv_rows: list[dict]) -> Advice:
    """Ch.7: soil-test values (N %, P ug/g Olsen, K meq/100g, S ug/g, Zn ug/g) -> class -> dose range."""
    tid, goal, warns = pick_dose_table(dose_rows, season, yield_goal)
    adv = Advice("soil_test", tid, season, goal, warnings=warns)
    pages: set[str] = set()
    for nut in DOSE_NUTRIENTS:
        if nut not in soil or soil[nut] is None:
            adv.warnings.append(f"{nut}: no soil-test value given, no dose computed")
            continue
        c = classify(nut, float(soil[nut]), interp_rows)
        if c.page:
            pages.add(str(c.page))
        if c.soil_class not in RESPONSE_CLASSES:
            adv.doses.append(NutrientDose(nut, c.soil_class, None, None, None, c.page,
                                          note="FRG p.11: crop response to fertilization not expected for this class; no dose table row"))
            continue
        row = next((r for r in dose_rows if r["table_id"] == tid and r["nutrient"] == nut and r["soil_class"] == c.soil_class), None)
        if row is None:
            adv.warnings.append(f"{nut}: no dose row for {tid}/{c.soil_class}")
            continue
        pages.add(str(row["source_book_page"]))
        adv.doses.append(_with_products(NutrientDose(
            nut, c.soil_class, _f(row["dose_min_kg_ha"]), _f(row["dose_max_kg_ha"]), row["dose_as_printed"],
            str(row["source_book_page"]), row.get("note")), conv_rows))
        if nut == "N" and row.get("organic_fertilizer_t_ha_as_printed"):
            adv.organic_t_ha_as_printed = row["organic_fertilizer_t_ha_as_printed"]
    adv.pages = sorted(pages, key=lambda p: (len(p), p))
    adv.warnings.append("Appendix 9 organic-manure adjustment not applied")
    return adv


# FRG Ch.8 uses crop labels like 'Boro', 'T. Aus'; farmers choose Aus/Aman/Boro.
CH8_CROPS = {"Aus": ("T. Aus", "D. Aus"), "Aman": ("T. Aman", "B. Aman"), "Boro": ("Boro",)}
DOSE_TABLE_SEASONS = {"Aus": ("Aus",), "Aman": ("T.Aman", "B.Aman"), "Boro": ("Boro",)}


def advice_from_zone_pattern(aez_no: int, season: str, patterns: list[dict], conv_rows: list[dict]) -> list[Advice]:
    """Ch.8: no soil test -> the zone's printed rice patterns (several alternatives per zone)."""
    crops = CH8_CROPS[season]
    rows = [r for r in patterns if int(r["aez_no"]) == aez_no and r["crop"] in crops]
    # Several patterns of a zone print the same rice dose (e.g. AEZ 22 p.190: Boro 7.5 t/ha in "Boro - Fallow - Fallow"
    # and "Boro - T. Aus - T. Aman"). Identical doses with the same organic manure are one option, listing every pattern.
    seen: dict[tuple, Advice] = {}
    for r in rows:
        key = (r["crop"], _f(r["yield_goal_t_ha"]), (r.get("of_t_ha_pattern") or "").strip(),
               tuple(_f(r[c]) for c in ("n_kg_ha", "p_kg_ha", "k_kg_ha", "s_kg_ha", "zn_kg_ha", "mg_kg_ha", "b_kg_ha")))
        page, name = (str(r["book_page"]) if r["book_page"] else None), r.get("pattern")
        if key in seen:
            adv = seen[key]
            if name and name not in adv.patterns:
                adv.patterns.append(name)
            if page and page not in adv.pages:
                adv.pages.append(page)
            continue
        adv = Advice("zone_pattern", r["pattern_id"], r["crop"], _f(r["yield_goal_t_ha"]),
                     organic_t_ha_as_printed=r.get("of_t_ha_pattern"), pages=[page] if page else [],
                     patterns=[name] if name else [])
        for nut, col in (("N", "n_kg_ha"), ("P", "p_kg_ha"), ("K", "k_kg_ha"), ("S", "s_kg_ha"), ("Zn", "zn_kg_ha")):
            v = _f(r[col])
            adv.doses.append(_with_products(NutrientDose(nut, None, v, v, None if v is None else f"{v:g}",
                                                         str(r["book_page"]) if r["book_page"] else None), conv_rows))
        for nut, col in (("Mg", "mg_kg_ha"), ("B", "b_kg_ha")):
            v = _f(r[col])
            if v:
                adv.doses.append(NutrientDose(nut, None, v, v, f"{v:g}", str(r["book_page"]) if r["book_page"] else None))
        adv.warnings.append("Appendix 9 organic-manure adjustment not applied")
        seen[key] = adv
    return list(seen.values())


def per_area(kg_ha: float | None, area_decimal: float) -> float | None:
    """Scale a per-hectare quantity to the farmer's land (decimal)."""
    return None if kg_ha is None else round(kg_ha * area_decimal / HA_TO_DECIMAL, 2)


def nutrient_kg_from_product(material: str, amount_kg: float, comp_rows: list[dict]) -> dict[str, float]:
    """Nutrient kg delivered by `amount_kg` of a fertilizer (composition table, book p.212)."""
    row = next((r for r in comp_rows if r["fertilizer"].lower() == material.lower()), None)
    if row is None:
        raise KeyError(material)
    out = {}
    for nut, col in (("N", "n_pct"), ("P", "p_pct"), ("K", "k_pct"), ("S", "s_pct"), ("Zn", "zn_pct")):
        pct = row.get(col)
        out[nut] = round(amount_kg * float(pct) / 100.0, 4) if pct is not None else 0.0
    return out


def _f(v):
    return None if v is None else float(v)
