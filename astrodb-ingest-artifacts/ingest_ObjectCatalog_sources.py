"""
Ingest the 200 objects in MRTs_for_bot/ObjectCatalog.mrt into the Sources and Names tables.

Per astrodb-build-artifacts/directions.md:
- Sources.source = "CWISE_" + CWISE_J (CWISE_J already starts with "J", so no extra "J" is added).
- Shortname is added as an alternate Names.other_name.
- Discovery credit codes are classified: letters-only -> reference="Hona26" (initials kept in
  comments); contains digits -> that code's own Publications reference (from the resolved map).
- No SESAME/SIMBAD validation: these are new discoveries identified deterministically by
  CWISE_J, not existing catalog cross-matches, and coordinates are already provided.
- epoch_year = 2015.4 for every source (CatWISE2020 reference epoch), per user confirmation.
  equinox left unset (coordinates are already ICRS).
- search_db=False: astrodbkit's find_source_in_db crashes ("None of [Index(['ra_deg',
  'dec_deg'])] are in the [columns]") when it falls back to a spatial query_region search on a
  completely empty Sources table. Since this is the very first ingest into a fresh Sources
  table, there is nothing to dedupe against, so the dedup search is skipped entirely rather
  than worked around. Logged as a gotcha.
"""

import logging
import re

from astropy.table import Table
from astrodb_utils import build_db_from_json
from astrodb_utils.sources import ingest_source, ingest_name

logging.getLogger("astrodb_utils").setLevel(logging.INFO)
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)
logging.basicConfig(format="%(levelname)s - %(message)s")

SAVE_DB = True  # set True only after a clean dry run, on explicit user confirmation

SETTINGS_FILE = "database.toml"
DATA_FILE = "MRTs_for_bot/ObjectCatalog.mrt"

EPOCH_YEAR = 2015.4  # CatWISE2020 reference epoch (Marocco et al. 2021)

# Digit-suffixed Discovery codes -> their resolved Publications reference (from directions.md's
# Publications reference map). Codes not in this dict are letters-only -> "Hona26".
DIGIT_CODE_TO_REFERENCE = {
    "ACS16": "Schn16",
    "ACS17": "Schn17",
    "ACS26": "Schn26",
    "AM20a": "Meis20",
    "AR24": "Roth24",
    "CC15": "CC15",
    "CR18": "CR18",
    "DS21": "DS21",
    "JDK16": "JDK16",
    "JDK21": "Kirk21",
    "JDK24": "Kirk24",
    "JG23": "JG23",
    "NS16": "NS16",
    "RG12": "Grif12",
    "SK24": "SK24",
    "WB20": "Best20",
}


def resolve_discovery(discovery_raw: str):
    """Return (reference, comment) for a Discovery credit code string."""
    discovery = discovery_raw.strip()
    if discovery in DIGIT_CODE_TO_REFERENCE:
        return DIGIT_CODE_TO_REFERENCE[discovery], None
    if any(ch.isdigit() for ch in discovery):
        raise ValueError(f"Unrecognized digit-containing Discovery code: {discovery!r}")
    # Letters-only (possibly comma-separated initials) -> this paper
    return "Hona26", discovery


data = Table.read(DATA_FILE, format="ascii.mrt")

db = build_db_from_json(settings_file=SETTINGS_FILE)

ingested = skipped = 0
for row in data:
    shortname = str(row["Shortname"]).strip()
    cwise_j = str(row["CWISE_J"]).strip()
    source = f"CWISE_{cwise_j}"
    ra = float(row["RA"])
    dec = float(row["DEC"])

    try:
        reference, comment = resolve_discovery(str(row["Discovery"]))
    except ValueError as e:
        logger.warning(f"Skipping {source} ({shortname}): {e}")
        skipped += 1
        continue

    try:
        ingest_source(
            db,
            source,
            reference,
            ra=ra,
            dec=dec,
            epoch=EPOCH_YEAR,
            comment=comment,
            raise_error=False,
            search_db=False,
            use_simbad=False,
        )
        ingest_name(db, source=source, other_name=shortname, raise_error=False)
        ingested += 1
    except Exception as e:
        logger.warning(f"Failed to ingest {source} ({shortname}): {e}")
        skipped += 1

logger.info(f"Summary: {ingested} ingested, {skipped} skipped, {len(data)} total rows")

if SAVE_DB:
    db.save_database("data/")
    logger.info("Database saved.")
else:
    logger.info("Dry run complete — NOT saved. Set SAVE_DB = True to write the database to JSON files.")
