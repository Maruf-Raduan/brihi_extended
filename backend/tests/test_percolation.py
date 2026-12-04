import pytest

from agri.services.errors import Unprocessable
from agri.services.irrigation import resolve_percolation


@pytest.fixture()
def conn(db_ready):
    from agri.db.pool import connect
    with connect(db_ready) as c:
        yield c


def soil(conn, sid):
    return conn.execute("select * from soil_types where soil_type_id=%s", (sid,)).fetchone()


def land(v=None):
    return {"percolation_mm_day": v}


def test_land_value_wins(conn):
    v, info = resolve_percolation(conn, land(3.3), soil(conn, "heavy_clay"))
    assert v == 3.3 and info["basis"] == "land_override"


def test_silt_loam_typical_has_citation_and_status(conn):
    v, info = resolve_percolation(conn, land(), soil(conn, "silt_loam"))
    assert v == 4.18 and info["basis"] == "soil_typical" and info["soil_status"].startswith("abstract_only")
    assert any("Singha" in e["citation"] and e["in_bangladesh"] for e in info["evidence"])
    assert resolve_percolation(conn, land(), soil(conn, "silt_loam"), "low")[0] == 1
    assert resolve_percolation(conn, land(), soil(conn, "silt_loam"), "high")[0] == 8.5


def test_disagreeing_sources_are_never_averaged(conn):
    with pytest.raises(Unprocessable) as e:
        resolve_percolation(conn, land(), soil(conn, "heavy_clay"))
    assert "low, typical or high" in str(e.value)
    assert resolve_percolation(conn, land(), soil(conn, "heavy_clay"), "low")[0] == 2
    assert resolve_percolation(conn, land(), soil(conn, "heavy_clay"), "high")[0] == 4
    with pytest.raises(Unprocessable):
        resolve_percolation(conn, land(), soil(conn, "clay_loam"))


def test_no_data_soil_is_refused_not_guessed(conn):
    with pytest.raises(Unprocessable) as e:
        resolve_percolation(conn, land(), soil(conn, "silty_clay"))
    assert "no sourced percolation" in str(e.value)
    assert resolve_percolation(conn, land(), soil(conn, "silty_clay"), required=False)[0] is None


def test_every_evidence_row_has_citation_and_status(conn):
    rows = conn.execute("select * from percolation_evidence").fetchall()
    assert len(rows) >= 9
    assert all(r["citation"] and r["status"] and (r["low_mm_day"] or r["typical_mm_day"] or r["high_mm_day"]) for r in rows)
    # stored soil values are exactly the sourced ones: low/high/typical each appear in evidence for that soil
    for s in conn.execute("select * from soil_types").fetchall():
        ev = conn.execute("select * from percolation_evidence where soil_type_id=%s", (s["soil_type_id"],)).fetchall()
        vals = {x for r in ev for x in (r["low_mm_day"], r["typical_mm_day"], r["high_mm_day"]) if x is not None}
        for col in ("percolation_min_mm_day", "percolation_max_mm_day", "percolation_typical_mm_day"):
            assert s[col] is None or s[col] in vals, (s["soil_type_id"], col)
