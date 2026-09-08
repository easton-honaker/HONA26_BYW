"""
Ingest all 200 rows of MRTs_for_bot/SpecObs.mrt into the Spectra table.

Per astrodb-build-artifacts/directions.md:
- Shortname is the join key to Sources (built from ObjectCatalog.mrt: source = "CWISE_" + CWISE_J).
- Instrument column is "Telescope/Instrument" (e.g. "IRTF/SPEX") -> split into telescope/instrument.
- regime = "nir" and mode = "spectroscopy" for every row (constants).
- Observer credit codes classified: letters-only -> reference="Hona26" (initials kept in comments);
  digit-containing -> resolved Publications reference. (In practice all 200 Observer values in this
  file are letters-only, confirmed during the publications-ingest step.)
- access_url / original_spectrum / local_spectrum are left NULL -- the future spectrapath permalink,
  per explicit user instruction: ingest obs_date/instrument/etc. now, spectrum path later.

astrodb_utils.spectra.ingest_spectrum is NOT used directly: it unconditionally calls
check_spectrum_accessible(spectrum) (an HTTP HEAD request) and os.path.splitext(spectrum), both of
which crash on spectrum=None. Since a blank access_url is exactly what's wanted here (per the
"Ingesting asymmetric errors"-style pattern in the photometry skill: write a custom insert modeled
on the helper when the helper's assumptions don't fit), this script performs the same
source/reference/regime/instrument validation ingest_spectrum does, then inserts directly with
access_url=None.
"""

import datetime
import logging

from astropy.table import Table
from astrodb_utils import build_db_from_json, AstroDBError
from astrodb_utils.instruments import ingest_instrument
from astrodb_utils.publications import find_publication
from astrodb_utils.sources import find_source_in_db
from astrodb_utils.utils import get_db_regime

logging.basicConfig(format="%(levelname)s - %(message)s")
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

SAVE_DB = True  # set True only after a clean dry run, on explicit user confirmation

SETTINGS_FILE = "database.toml"
SPECOBS_FILE = "MRTs_for_bot/SpecObs.mrt"
OBJECTCATALOG_FILE = "MRTs_for_bot/ObjectCatalog.mrt"

REGIME = "nir"
MODE = "spectroscopy"

MONTHS = {m: i for i, m in enumerate(
    ["January", "February", "March", "April", "May", "June", "July",
     "August", "September", "October", "November", "December"], start=1)}


def parse_obs_date(raw: str) -> datetime.date:
    # e.g. "2023 June 29" -> date(2023, 6, 29)
    year_str, month_str, day_str = raw.strip().split()
    return datetime.date(int(year_str), MONTHS[month_str], int(day_str))


def resolve_observer(observer_raw: str):
    """Return (reference, comment). All 200 Observer values here are letters-only -> Hona26."""
    observer = observer_raw.strip()
    if any(ch.isdigit() for ch in observer):
        raise ValueError(f"Unrecognized digit-containing Observer code: {observer!r}")
    return "Hona26", observer


# Build Shortname -> Sources.source map from ObjectCatalog.mrt (the join key, per directions.md)
catalog = Table.read(OBJECTCATALOG_FILE, format="ascii.mrt")
shortname_to_source = {
    str(row["Shortname"]).strip(): f"CWISE_{str(row['CWISE_J']).strip()}" for row in catalog
}

specobs = Table.read(SPECOBS_FILE, format="ascii.mrt")

db = build_db_from_json(settings_file=SETTINGS_FILE)

# --- Ensure Instruments/Telescopes rows exist for every (telescope, instrument) pair, mode="spectroscopy" ---
telescope_instrument_pairs = sorted({str(row["Instrument"]).strip() for row in specobs})
for pair in telescope_instrument_pairs:
    telescope, instrument = pair.split("/", 1)
    ingest_instrument(db, telescope=telescope, instrument=instrument, mode=MODE, raise_error=False)
logger.info(f"Ensured Instruments rows for: {telescope_instrument_pairs}")

regime_canonical = get_db_regime(db, REGIME, raise_error=False)
if regime_canonical is None:
    raise SystemExit(f"Regime {REGIME!r} not found in RegimeList — resolve before proceeding.")

ingested = 0
skipped = {"duplicate": 0, "source-missing": 0, "reference-missing": 0, "instrument-missing": 0, "other": 0}

for row in specobs:
    shortname = str(row["Shortname"]).strip()
    source = shortname_to_source.get(shortname)
    if source is None:
        logger.warning(f"Shortname {shortname!r} not found in ObjectCatalog.mrt")
        skipped["source-missing"] += 1
        continue

    db_name_matches = find_source_in_db(db, source, use_simbad=False)
    if len(db_name_matches) != 1:
        logger.warning(f"{source}: no unique source match ({db_name_matches})")
        skipped["source-missing"] += 1
        continue
    db_name = db_name_matches[0]

    telescope, instrument = str(row["Instrument"]).strip().split("/", 1)

    try:
        reference, comment = resolve_observer(str(row["Observer"]))
    except ValueError as e:
        logger.warning(f"Skipping {source}: {e}")
        skipped["other"] += 1
        continue

    found, _ = find_publication(db, reference=reference)
    if not found:
        skipped["reference-missing"] += 1
        logger.warning(f"{source}: reference {reference} not found in Publications")
        continue

    obs_date = parse_obs_date(str(row["ObsDate"]))

    row_data = {
        "source": db_name,
        "access_url": None,
        "original_spectrum": None,
        "local_spectrum": None,
        "regime": regime_canonical,
        "telescope": telescope,
        "instrument": instrument,
        "mode": MODE,
        "observation_date": obs_date,
        "reference": reference,
        "comments": comment,
        "other_references": None,
    }

    try:
        with db.engine.connect() as conn:
            conn.execute(db.Spectra.insert().values(row_data))
            conn.commit()
        ingested += 1
    except Exception as e:
        msg = str(e)
        if "UNIQUE constraint failed" in msg or "IntegrityError" in type(e).__name__:
            skipped["duplicate"] += 1
        else:
            skipped["other"] += 1
            logger.warning(f"{source}: insert failed: {e}")

total_skipped = sum(skipped.values())
logger.info(f"Summary: {ingested} ingested, {total_skipped} skipped -> {skipped}")

if SAVE_DB:
    db.save_database("data/")
    logger.info("Database saved.")
else:
    logger.info("Dry run complete — NOT saved. Set SAVE_DB = True to write the database to JSON files.")
