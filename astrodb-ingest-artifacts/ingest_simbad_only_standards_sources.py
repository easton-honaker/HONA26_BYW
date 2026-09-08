"""
Ingest Sources (+ Names) for the 13 splat standard-star names confirmed via SIMBAD but genuinely
absent from SIMPLE-db (Gl424, Gl752A, Gliese 213/270/91, LHS 1375/3181/375/407, LP 589-7,
LSPM J0713+2151/J0949+1746, Wolf 47). Per user instruction: don't require a SIMPLE-db match for
these, just ingest using SIMBAD's coordinates. All 13 share the same SIMBAD coo_bibcode (Gaia
EDR3, VizieR entry 2020yCat.1350....0G) -- added as Publications reference "Gaia21" and used here.

source = SIMBAD main_id (with spaces normalized to a single space; ingest_source's own
strip_unicode_dashes handles dash normalization). Original fits object name (before the
" (<Spt> Std)" annotation was stripped) kept as an alternate Names.other_name.
"""

import logging

from astrodb_utils import build_db_from_json
from astrodb_utils.sources import ingest_source, ingest_name
from astroquery.simbad import Simbad

logging.basicConfig(format="%(levelname)s - %(message)s")
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

SAVE_DB = True  # set True only after a clean dry run, on explicit user confirmation

SETTINGS_FILE = "database.toml"
REFERENCE = "Gaia21"

# fits object name (with " (<Spt> Std)" annotation) -> query name (stripped)
TARGETS = {
    "Gl424 (M1.0 Std)": "Gl424",
    "Gl752A (M3.0 Std)": "Gl752A",
    "Gliese 213 (M4.0 Std)": "Gliese 213",
    "Gliese 270 (M0.0 Std)": "Gliese 270",
    "Gliese 91 (M2.0 Std)": "Gliese 91",
    "LHS 1375 (M6.0 Std)": "LHS 1375",
    "LHS 3181 (sdM2.0 Std)": "LHS 3181",
    "LHS 375 (esdM4.0 Std)": "LHS 375",
    "LHS 407 (sdM5.0 Std)": "LHS 407",
    "LP 589-7 (esdM5.0 Std)": "LP 589-7",
    "LSPM J0713+2151 (d/sdM4.0 Std)": "LSPM J0713+2151",
    "LSPM J0949+1746 (sdM4.0 Std)": "LSPM J0949+1746",
    "Wolf 47 (M5.0 Std)": "Wolf 47",
}

db = build_db_from_json(settings_file=SETTINGS_FILE)

ingested = skipped = 0
for fits_object, query_name in TARGETS.items():
    result = Simbad.query_object(query_name)
    if result is None or len(result) == 0:
        logger.warning(f"No SIMBAD match for {query_name!r}")
        skipped += 1
        continue
    source = " ".join(str(result["main_id"][0]).split())  # normalize internal whitespace
    ra = float(result["ra"][0])
    dec = float(result["dec"][0])

    try:
        ingest_source(
            db, source, REFERENCE, ra=ra, dec=dec,
            raise_error=False, search_db=False, use_simbad=False,
        )
        ingest_name(db, source=source, other_name=fits_object, raise_error=False)
        if query_name != fits_object:
            ingest_name(db, source=source, other_name=query_name, raise_error=False)
        ingested += 1
    except Exception as e:
        logger.warning(f"Failed to ingest {source} ({fits_object}): {e}")
        skipped += 1

logger.info(f"Summary: {ingested} ingested, {skipped} skipped, {len(TARGETS)} total targets")
logger.info(f"Actual Sources count in DB now: {db.query(db.Sources).count()}")

if SAVE_DB:
    db.save_database("data/")
    logger.info("Database saved.")
else:
    logger.info("Dry run complete — NOT saved. Set SAVE_DB = True to write the database to JSON files.")
