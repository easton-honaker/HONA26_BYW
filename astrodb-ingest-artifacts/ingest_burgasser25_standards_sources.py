"""
Ingest Sources (+ Names) for 19 of the 22 bare-'J'-designation splat standards confirmed to be
subdwarf spectral standards from Burgasser et al. 2025 (reference "Burg25", already in
Publications), per user instruction. Full designations + coordinates were extracted directly from
the paper's text (ar5iv HTML rendering of arXiv:2411.01378) -- parsed directly, no further lookup
needed. Survey prefix (2MASS/CWISE/WISEA) taken from each object's own full designation, matching
our established "<SURVEY>_<Jname>" source-naming convention.

3 objects mentioned as targets (J2013-0326, J2021+1524, J2112+3030) were not found in the fetched
portion of the paper text -- still unresolved, left for a later pass.
"""

import logging

from astrodb_utils import build_db_from_json
from astrodb_utils.sources import ingest_source, ingest_name

logging.basicConfig(format="%(levelname)s - %(message)s")
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

SAVE_DB = True  # set True only after a clean dry run, on explicit user confirmation

SETTINGS_FILE = "database.toml"
REFERENCE = "Burg25"

# shortname (fits 'object', stripped of parenthetical) -> (survey_prefix, full Jname)
STANDARDS = {
    "J0532+8246": ("2MASS", "J053310.53+824620.5"),
    "J0623+0715": ("CWISE", "J062316.20+071506.3"),
    "J0645-6646": ("2MASS", "J064529.11-664550.7"),
    "J0937+2931": ("2MASS", "J093735.65+293127.2"),
    "J0939-2448": ("2MASS", "J093936.13-244844.0"),
    "J1130-1158": ("CWISE", "J113019.20-115811.5"),
    "J1338-0229": ("2MASS", "J133836.94-022912.2"),
    "J1416+1348B": ("2MASS", "J141623.96+134837.3"),
    "J1524-2620": ("WISEA", "J152443.15-262001.8"),
    "J1553+6934": ("CWISE", "J155347.98+693400.5"),  # paper text rounds to J1553+6933; fits shortname is +6934
    "J1810-1010": ("WISEA", "J181006.18-101000.5"),
    "J2112-0529": ("CWISE", "J211250.14-052924.7"),
    "J0004-1336": ("2MASS", "J000458.59-133655.2"),
    "J0013+0634": ("2MASS", "J001354.85+063445.4"),
    "J0021+1552": ("2MASS", "J002135.97+155226.8"),
    "J0301-2319": ("2MASS", "J030119.47-231921.8"),
    "J0414-5854": ("WISEA", "J041451.86-585455.3"),
    "J0616-6407": ("2MASS", "J061643.51-640719.8"),
    "J0833+0052": ("2MASS", "J083338.11+005206.2"),
}


def parse_hms_dms(jname: str):
    # e.g. "J053310.53+824620.5" -> RA/Dec in decimal degrees
    from astropy.coordinates import SkyCoord
    import astropy.units as u
    body = jname[1:]  # strip leading "J"
    sign_idx = max(body.find("+"), body.find("-"))
    ra_str, dec_str = body[:sign_idx], body[sign_idx:]
    ra_hms = f"{ra_str[0:2]}h{ra_str[2:4]}m{ra_str[4:]}s"
    dec_dms = f"{dec_str[0]}{dec_str[1:3]}d{dec_str[3:5]}m{dec_str[5:]}s"
    c = SkyCoord(ra_hms, dec_dms, frame="icrs")
    return c.ra.degree, c.dec.degree


db = build_db_from_json(settings_file=SETTINGS_FILE)

ingested = skipped = 0
for shortname, (survey, jname) in STANDARDS.items():
    source = f"{survey}_{jname}"
    ra, dec = parse_hms_dms(jname)
    try:
        ingest_source(
            db, source, REFERENCE, ra=ra, dec=dec,
            raise_error=False, search_db=False, use_simbad=False,
        )
        ingest_name(db, source=source, other_name=shortname, raise_error=False)
        ingested += 1
    except Exception as e:
        logger.warning(f"Failed to ingest {source} ({shortname}): {e}")
        skipped += 1

logger.info(f"Summary: {ingested} ingested, {skipped} skipped, {len(STANDARDS)} total targets")
logger.info(f"Actual Sources count in DB now: {db.query(db.Sources).count()}")

if SAVE_DB:
    db.save_database("data/")
    logger.info("Database saved.")
else:
    logger.info("Dry run complete — NOT saved. Set SAVE_DB = True to write the database to JSON files.")
