"""
Ingest Sources (+ Names) for the 407 'simple'/'splat'-category objects from
colors_for_dbIngest_090826.fits that were matched to SIMPLE-db source records (name match, fuzzy
match, or SIMBAD-resolved coordinate match -- see astrodb-ingest-artifacts/ingest-workflow.md).

Per the same convention as our other objects, source is prefixed "CWISE_" only when the matched
name is itself a CWISE-style J-designation; here we instead adopt the SIMPLE-db source name
directly as-is (these are pre-existing catalog objects, not new CWISE discoveries -- there's no
"CWISE_" designation to build). The original fits 'object' string (e.g. the 2MASS designation, or
the splat "(<Spt> Std)"-suffixed standard-star name) is added as an alternate Names.other_name so
the fits file's own object column can still be used to look these up.
"""

import json
import logging

from astrodb_utils import build_db_from_json
from astrodb_utils.sources import ingest_source, ingest_name

logging.basicConfig(format="%(levelname)s - %(message)s")
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

SAVE_DB = True  # set True only after a clean dry run, on explicit user confirmation

SETTINGS_FILE = "database.toml"

with open("astrodb-ingest-artifacts/simple_splat_sources_resolved.json") as f:
    RESOLVED = json.load(f)

db = build_db_from_json(settings_file=SETTINGS_FILE)

# Multiple fits rows (a 'simple' entry and a 'splat' standard-star entry, or two 'splat' entries)
# can resolve to the same underlying SIMPLE-db source -- dedupe by matched_source first so each
# Source is only inserted once, then attach every distinct fits 'object' string as an alternate name.
by_source = {}
for r in RESOLVED:
    by_source.setdefault(r["matched_source"], {"ra": r["ra"], "dec": r["dec"],
                                                 "reference": r["reference"], "objects": []})
    by_source[r["matched_source"]]["objects"].append(r["object"])

dupes = {k: v["objects"] for k, v in by_source.items() if len(v["objects"]) > 1}
if dupes:
    logger.info(f"{len(dupes)} SIMPLE-db sources matched by multiple fits rows (same star, different fits entries): {dupes}")

ingested = skipped = 0
for source, info in by_source.items():
    try:
        ingest_source(
            db, source, info["reference"], ra=info["ra"], dec=info["dec"],
            raise_error=False, search_db=False, use_simbad=False,
        )
        for fits_object in set(info["objects"]):
            if fits_object != source:
                ingest_name(db, source=source, other_name=fits_object, raise_error=False)
        ingested += 1
    except Exception as e:
        logger.warning(f"Failed to ingest {source}: {e}")
        skipped += 1

logger.info(f"Summary: {ingested} unique sources ingested, {skipped} skipped, "
            f"{len(by_source)} unique sources from {len(RESOLVED)} fits rows")
logger.info(f"Actual Sources count in DB now: {db.query(db.Sources).count()}")

if SAVE_DB:
    db.save_database("data/")
    logger.info("Database saved.")
else:
    logger.info("Dry run complete — NOT saved. Set SAVE_DB = True to write the database to JSON files.")
