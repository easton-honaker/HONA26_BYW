"""
Functions to test the database contents
As users add their own data, these tests should be modified to reflect the new data.
"""

from sqlalchemy import or_


def test_table_presence(db):
    # Confirm the tables that should be present
    assert len(db.metadata.tables.keys()) == 16
    assert "Sources" in db.metadata.tables.keys()
    assert "Publications" in db.metadata.tables.keys()
    assert "Names" in db.metadata.tables.keys()
    assert "Telescopes" in db.metadata.tables.keys()
    assert "Instruments" in db.metadata.tables.keys()
    assert "Versions" in db.metadata.tables.keys()
    # Kinematic and Astrometric data
    assert "ProperMotions" in db.metadata.tables.keys()
    assert "Parallaxes" in db.metadata.tables.keys()
    # Photometric data
    assert "Photometry" in db.metadata.tables.keys()
    assert "RegimeList" in db.metadata.tables.keys()
    assert "PhotometryFilters" in db.metadata.tables.keys()
    # Source Types
    assert "SourceTypeList" in db.metadata.tables.keys()
    assert "SourceTypes" in db.metadata.tables.keys()
    # Various Parameters
    assert "ModeledParameters" in db.metadata.tables.keys()
    assert "ParameterList" in db.metadata.tables.keys()
    assert "Spectra" in db.metadata.tables.keys()


def test_magnitudes(db):
    # Check that magnitudes make sense.
    t = (
        db.query(db.Photometry.c.magnitude)
        .filter(
            or_(
                db.Photometry.c.magnitude.is_(None),
                db.Photometry.c.magnitude > 100,
                db.Photometry.c.magnitude < -1,
            )
        )
        .astropy()
    )

    if len(t) > 0:
        print(f"\n{len(t)} Photometry failed magnitude checks")
        print(t)

    assert len(t) == 0, f"{len(t)} Photometry failed magnitude checks"
