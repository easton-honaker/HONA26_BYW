"""
Placeholder-metadata ingest for the 7 digit-suffixed Discovery/Observer codes not yet
identified against a real paper: JDK16, CR18, CC15, DS21, JG23, NS16, SK24.

Per the user's instruction, these are ingested now using the MRT's own credit code as the
`reference` shortname (ignore_ads=True, no bibcode/doi/description) so that Sources.reference
has a valid target and ingestion isn't blocked. The user will identify the actual papers later
and backfill bibcode/doi/description via astrodb-ingest-publications' backfill path
(direct UPDATE, since these rows will already exist).
"""

import logging

from astrodb_utils import build_db_from_json
from astrodb_utils.publications import (
    ingest_publication,
    find_publication,
    check_ads_token,
)

logging.getLogger("astrodb_utils").setLevel(logging.INFO)
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)
logging.basicConfig(format="%(levelname)s - %(message)s")

SAVE_DB = True  # set True only after a clean dry run, on explicit user confirmation

SETTINGS_FILE = "database.toml"

IGNORE_ADS = not check_ads_token()

# Reference shortname = the MRT credit code itself (consistent with WB20/JDK21/Best20/Kirk21,
# which already coincide with the real papers' conventional shortnames). No bibcode/doi/
# description yet — to be backfilled once the user identifies each paper.
PENDING_REFERENCES = ["JDK16", "CR18", "CC15", "DS21", "JG23", "NS16", "SK24"]

db = build_db_from_json(settings_file=SETTINGS_FILE)

added = already_present = failed = 0
for reference in PENDING_REFERENCES:
    found, result = find_publication(db, reference=reference)
    if found:
        already_present += 1
        logger.info(f"Already present, skipping: {reference} ({result})")
        continue

    try:
        ingest_publication(db, reference=reference, ignore_ads=IGNORE_ADS)
        added += 1
        logger.info(f"Ingested (pending metadata): {reference}")
    except Exception as e:
        failed += 1
        logger.warning(f"Failed to ingest {reference}: {e}")

logger.info(f"Summary: {added} added, {already_present} already present, {failed} failed")

if SAVE_DB:
    db.save_database("data/")
    logger.info("Database saved.")
else:
    logger.info("Dry run only — database NOT saved.")
