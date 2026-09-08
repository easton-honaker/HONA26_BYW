"""
Add the 119 Publications rows needed for the 407 'simple'/'splat'-category objects from
colors_for_dbIngest_090826.fits that were matched to SIMPLE-db source records. Metadata (bibcode,
doi, description) is copied directly from SIMPLE-db's own Publications table (extracted via a
fresh SIMPLE-db clone + build_db_from_json) rather than re-resolved via ADS/Crossref -- SIMPLE-db
is itself a mature, curated database, so its own Publications rows are the authoritative source
for these already-published objects' discovery/measurement references.

No reference-name collisions were found with our existing Publications table.
"""

import json
import logging

from astrodb_utils import build_db_from_json
from astrodb_utils.publications import ingest_publication, find_publication, check_ads_token

logging.basicConfig(format="%(levelname)s - %(message)s")
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

SAVE_DB = True  # set True only after a clean dry run, on explicit user confirmation

SETTINGS_FILE = "database.toml"

IGNORE_ADS = not check_ads_token()

with open("astrodb-ingest-artifacts/simple_splat_publications.json") as f:
    PUBLICATIONS = json.load(f)

db = build_db_from_json(settings_file=SETTINGS_FILE)

added = already_present = failed = 0
for pub in PUBLICATIONS:
    found, result = find_publication(db, reference=pub["reference"])
    if found:
        already_present += 1
        continue
    try:
        ingest_publication(
            db, doi=pub["doi"] or None, bibcode=pub["bibcode"] or None,
            reference=pub["reference"], description=pub["description"] or None,
            ignore_ads=IGNORE_ADS,
        )
        added += 1
    except Exception as e:
        failed += 1
        logger.warning(f"Failed to ingest {pub['reference']}: {e}")

logger.info(f"Summary: {added} added, {already_present} already present, {failed} failed")

if SAVE_DB:
    db.save_database("data/")
    logger.info("Database saved.")
else:
    logger.info("Dry run only — database NOT saved.")
