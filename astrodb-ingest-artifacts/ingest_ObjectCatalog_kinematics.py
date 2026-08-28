"""
Ingest ProperMotions (all 200 rows) and Parallaxes (64 rows with a measured Plx) from
MRTs_for_bot/ObjectCatalog.mrt.

No dedicated astrodb_utils helper exists for these tables (checked: only sources, photometry,
publications, spectra, instruments have ingest_* helpers), so rows are inserted directly via
db.ProperMotions.insert() / db.Parallaxes.insert(), following the same pattern
ingest_publication/ingest_source use internally (db.engine.connect() + insert().values(...)).

PM_source/Plx_source survey codes map to Publications references per the map in
astrodb-build-artifacts/directions.md. A few PM_source values are two surveys combined
(e.g. "VIKING+UKIDSS LAS (Adam)") -- the first-named survey's reference is used, and the raw
original _source string is kept in `comments` for every row for full provenance.
"""

import logging

from astropy.table import Table
from astrodb_utils import build_db_from_json

logging.basicConfig(format="%(levelname)s - %(message)s")
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

SAVE_DB = True  # set True only after a clean dry run, on explicit user confirmation

SETTINGS_FILE = "database.toml"
DATA_FILE = "MRTs_for_bot/ObjectCatalog.mrt"

# Survey/source code (post "(Adam)"-stripping, first-named survey for combos) -> Publications.reference
SOURCE_TO_REFERENCE = {
    "Best20": "Best20",
    "CatWISE2020": "Maro21",
    "GaiaDR3": "Gaia23",
    "Kirk21": "Kirk21",
    "NSC": "Nide21",
    "NSC DR2": "Nide21",
    "PS1": "Cham16",
    "UHS": "Dye_18",
    "UHS DR3": "Dye_18",
    "UKIDSS GCS": "Lawr07",
    "UKIDSS GPS": "Lawr07",
    "UKIDSS LAS": "Lawr07",
    "VHS": "McMa13",
    "VIKING": "Edge13",
    "VIKING+UKIDSS LAS": "Edge13",
    "VIKING+VHS": "Edge13",
    "unTimely": "Meis23",
    "JDK21": "Kirk21",
    "WB20": "Best20",
}


def resolve_reference(raw_source: str) -> str:
    stripped = raw_source.replace(" (Adam)", "").strip()
    if stripped not in SOURCE_TO_REFERENCE:
        raise ValueError(f"Unrecognized source code: {raw_source!r} (stripped: {stripped!r})")
    return SOURCE_TO_REFERENCE[stripped]


data = Table.read(DATA_FILE, format="ascii.mrt")

db = build_db_from_json(settings_file=SETTINGS_FILE)

pm_rows = []
plx_rows = []
skipped = []

for i, row in enumerate(data):
    source = f"CWISE_{str(row['CWISE_J']).strip()}"

    # --- Proper motion (every row has one) ---
    try:
        pm_reference = resolve_reference(str(row["PM_source"]))
        pm_rows.append({
            "source": source,
            "pm_ra": float(row["PMRA"]),
            "pm_ra_error": float(row["PMRA_err"]),
            "pm_dec": float(row["PMDE"]),
            "pm_dec_error": float(row["PMDE_err"]),
            "adopted": True,
            "comments": str(row["PM_source"]).strip(),
            "reference": pm_reference,
        })
    except ValueError as e:
        logger.warning(f"Skipping ProperMotions for {source}: {e}")
        skipped.append((source, "ProperMotions", str(e)))

    # --- Parallax (only ~64 rows have one) ---
    if not data["Plx"].mask[i]:
        try:
            plx_reference = resolve_reference(str(row["Plx_source"]))
            plx_rows.append({
                "source": source,
                "parallax_mas": float(row["Plx"]),
                "parallax_error": float(row["Plx_err"]),
                "adopted": True,
                "comments": str(row["Plx_source"]).strip(),
                "reference": plx_reference,
            })
        except ValueError as e:
            logger.warning(f"Skipping Parallaxes for {source}: {e}")
            skipped.append((source, "Parallaxes", str(e)))

logger.info(f"Prepared {len(pm_rows)} ProperMotions rows, {len(plx_rows)} Parallaxes rows, {len(skipped)} skipped")

try:
    with db.engine.connect() as conn:
        if pm_rows:
            conn.execute(db.ProperMotions.insert().values(pm_rows))
        if plx_rows:
            conn.execute(db.Parallaxes.insert().values(plx_rows))
        conn.commit()
    logger.info("Insert succeeded (in-memory).")
except Exception as e:
    logger.error(f"Insert failed: {e}")
    raise

# Verify counts
n_pm = db.query(db.ProperMotions).count()
n_plx = db.query(db.Parallaxes).count()
logger.info(f"Summary: ProperMotions rows in DB: {n_pm}, Parallaxes rows in DB: {n_plx}")

if SAVE_DB:
    db.save_database("data/")
    logger.info("Database saved.")
else:
    logger.info("Dry run complete — NOT saved. Set SAVE_DB = True to write the database to JSON files.")
