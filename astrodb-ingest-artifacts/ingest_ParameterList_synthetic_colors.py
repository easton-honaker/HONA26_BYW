"""
Register the 9 synthetic-color parameter names in ParameterList, per
astrodb-build-artifacts/directions.md.

This only adds the lookup-table entries (valid target parameter names for ModeledParameters).
No ModeledParameters rows are inserted here -- ModeledParameters.value is non-nullable and the
actual color values haven't been computed yet (user is assembling them separately).
"""

import logging

from astrodb_utils import build_db_from_json

logging.basicConfig(format="%(levelname)s - %(message)s")
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

SAVE_DB = True  # set True only after a clean dry run, on explicit user confirmation

SETTINGS_FILE = "database.toml"

PARAMETERS = [
    {"parameter": "Roman_F106F129", "description": "Synthetic Roman Space Telescope F106-F129 color"},
    {"parameter": "Roman_F106F158", "description": "Synthetic Roman Space Telescope F106-F158 color"},
    {"parameter": "Roman_F106F213", "description": "Synthetic Roman Space Telescope F106-F213 color"},
    {"parameter": "Roman_F129F158", "description": "Synthetic Roman Space Telescope F129-F158 color"},
    {"parameter": "Roman_F129F213", "description": "Synthetic Roman Space Telescope F129-F213 color"},
    {"parameter": "Roman_F158F213", "description": "Synthetic Roman Space Telescope F158-F213 color"},
    {"parameter": "synth_2MASS_JH", "description": "Synthetic 2MASS J-H color"},
    {"parameter": "synth_2MASS_JK", "description": "Synthetic 2MASS J-K color"},
    {"parameter": "synth_2MASS_HK", "description": "Synthetic 2MASS H-K color"},
]

db = build_db_from_json(settings_file=SETTINGS_FILE)

if db.query(db.ParameterList).count() == 0:
    existing = set()
else:
    existing = set(db.query(db.ParameterList.c.parameter).astropy()["parameter"])

new_rows = [p for p in PARAMETERS if p["parameter"] not in existing]
already_present = len(PARAMETERS) - len(new_rows)

logger.info(f"Prepared {len(new_rows)} new ParameterList rows, {already_present} already present")

if new_rows:
    with db.engine.connect() as conn:
        conn.execute(db.ParameterList.insert().values(new_rows))
        conn.commit()

n_total = db.query(db.ParameterList).count()
logger.info(f"Summary: ParameterList rows in DB: {n_total}")

if SAVE_DB:
    db.save_database("data/")
    logger.info("Database saved.")
else:
    logger.info("Dry run complete — NOT saved. Set SAVE_DB = True to write the database to JSON files.")
