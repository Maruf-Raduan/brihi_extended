import pytest

from agri.db.pool import connect
from agri.domain import fertilizer as F


@pytest.fixture(scope="module")
def ref():
    import os

    from psycopg.rows import dict_row
    url = os.environ.get("DATABASE_URL", "postgresql://agri:agri@127.0.0.1:5433/agri")
    try:
        conn = connect(url)
    except Exception:
        pytest.skip("postgres not available")
    conn.row_factory = dict_row
    q = lambda sql: conn.execute(sql).fetchall()
    d = dict(dose=q("select * from rice_dose_table"), interp=q("select * from soil_test_interpretation"),
             conv=q("select * from conversion_factors"), comp=q("select * from fertilizer_composition"),
             pat=q("select * from ch8_rice_patterns"))
    conn.close()
    return d


def test_classify(ref):
    assert F.classify("N", 0.05, ref["interp"]).soil_class == "Very low"
    assert F.classify("N", 0.15, ref["interp"]).soil_class == "Low"
    assert F.classify("P", 20, ref["interp"]).soil_class == "Medium"
    assert F.classify("Zn", 3.0, ref["interp"]).soil_class == "Very high"


def test_soil_test_boro(ref):
    a = F.advice_from_soil_test("Boro", 7.5, {"N": 0.05, "P": 5, "K": 0.05, "S": 5, "Zn": 0.3},
                                ref["dose"], ref["interp"], ref["conv"])
    assert a.table_id == "boro-7.5"
    n = next(d for d in a.doses if d.nutrient == "N")
    assert n.soil_class == "Very low" and n.page == "72" and n.max_kg_ha >= n.min_kg_ha
    assert n.product == "Urea" and n.product_max_kg_ha == pytest.approx(n.max_kg_ha * 2.17, abs=0.1)


def test_high_class_gives_no_dose(ref):
    a = F.advice_from_soil_test("Boro", 7.5, {"N": 0.4}, ref["dose"], ref["interp"], ref["conv"])
    d = a.doses[0]
    assert d.soil_class == "High" and d.min_kg_ha is None


def test_bad_goal(ref):
    with pytest.raises(ValueError):
        F.advice_from_soil_test("Boro", 9.9, {}, ref["dose"], ref["interp"], ref["conv"])


def test_zone_pattern(ref):
    advs = F.advice_from_zone_pattern(9, "Boro", ref["pat"], ref["conv"])
    assert advs and advs[0].doses[0].page == "172"


def test_per_area_and_nutrient_kg(ref):
    assert F.per_area(247.105, 100) == pytest.approx(100.0)
    assert F.nutrient_kg_from_product("Urea", 10, ref["comp"])["N"] == pytest.approx(4.6)


def test_zone_pattern_merges_identical_doses_and_names_the_patterns(ref):
    """AEZ 22 p.190 prints the same Boro 7.5 t/ha dose for three cropping patterns: one option naming all three,
    not three identical unexplained options."""
    advs = F.advice_from_zone_pattern(22, "Boro", ref["pat"], ref["conv"])
    b75 = [a for a in advs if a.yield_goal_t_ha == 7.5]
    assert len(b75) == 1
    assert {"Boro - Fallow - T. Aman", "Boro - Fallow - Fallow", "Boro - T. Aus - T. Aman"} <= set(b75[0].patterns)
    keys = [(a.yield_goal_t_ha, a.organic_t_ha_as_printed, tuple(d.min_kg_ha for d in a.doses)) for a in advs]
    assert len(keys) == len(set(keys)) and all(a.patterns for a in advs)
