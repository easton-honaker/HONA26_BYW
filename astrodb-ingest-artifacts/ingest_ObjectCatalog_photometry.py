"""
Ingest W1/W2 (CatWISE2020) and Y/J/H/K (survey-dependent) photometry from
MRTs_for_bot/ObjectCatalog.mrt into the Photometry table.

Y/J/H/K bands are NOT a single filter system -- each row's *_source column says which survey
measured it (2MASS, VHS, UHS, UHS DR3, VIKING, UKIDSS (+LAS/GCS/GPS), VVV, VIRAC2, PS1), and
each survey uses a different instrument's filter curve for "the same" band letter:
  - 2MASS            -> 2MASS/2MASS   (facility=2MASS)
  - VHS/VIKING/VVV/VIRAC2 -> Paranal/VISTA  (VISTA/VIRCAM, per CLAUDE.md's SVO facility note)
  - UHS/UKIDSS(+variants) -> UKIRT/WFCAM
  - PS1              -> PAN-STARRS/PS1 (Y band only, lowercase "y", per CLAUDE.md's SVO facility note)
Source/reference resolution reuses the same map as ProperMotions/Parallaxes (directions.md).
No per-magnitude epoch exists in the MRT, so epoch is left unset for every row.
"""

import logging

from astropy.table import Table
from astrodb_utils import build_db_from_json, AstroDBError
from astrodb_utils.photometry import ingest_photometry, ingest_photometry_filter
from astrodb_utils.utils import get_db_regime
from astrodb_utils.instruments import ingest_instrument

logging.getLogger("astrodb_utils").setLevel(logging.INFO)
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)
logging.basicConfig(format="%(levelname)s - %(message)s")

SAVE_DB = True  # set True only after a clean dry run, on explicit user confirmation

SETTINGS_FILE = "database.toml"
DATA_FILE = "MRTs_for_bot/ObjectCatalog.mrt"

# Survey/source code -> Publications.reference (same map as ProperMotions/Parallaxes, plus 2MASS/PS1/UKIDSS/VVV/VIRAC2)
SOURCE_TO_REFERENCE = {
    "2MASS": "Skru06",
    "PS1": "Cham16",
    "UHS": "Dye_18",
    "UHS DR3": "Dye_18",
    "UKIDSS": "Lawr07",
    "UKIDSS LAS": "Lawr07",
    "UKIDSS GCS": "Lawr07",
    "UKIDSS GPS": "Lawr07",
    "VHS": "McMa13",
    "VIKING": "Edge13",
    "VVV": "Minn10",
    "VIRAC2": "Smit25",
    "CatWISE2020": "Maro21",
}

# Survey/source code -> (telescope, instrument) for band setup; filter_name is derived per band letter below.
SOURCE_TO_INSTRUMENT = {
    "2MASS": ("2MASS", "2MASS"),
    "PS1": ("PAN-STARRS", "PS1"),
    "UHS": ("UKIRT", "WFCAM"),
    "UHS DR3": ("UKIRT", "WFCAM"),
    "UKIDSS": ("UKIRT", "WFCAM"),
    "UKIDSS LAS": ("UKIRT", "WFCAM"),
    "UKIDSS GCS": ("UKIRT", "WFCAM"),
    "UKIDSS GPS": ("UKIRT", "WFCAM"),
    "VHS": ("Paranal", "VISTA"),
    "VIKING": ("Paranal", "VISTA"),
    "VVV": ("Paranal", "VISTA"),
    "VIRAC2": ("Paranal", "VISTA"),
}

# band letter (as in the MRT column) -> filter_name per instrument family
FILTER_NAME = {
    "2MASS": {"Y": None, "J": "J", "H": "H", "K": "Ks"},   # 2MASS has no Y band
    "PAN-STARRS": {"Y": "y", "J": None, "H": None, "K": None},  # PS1 only has Y in this dataset
    "UKIRT": {"Y": "Y", "J": "J", "H": "H", "K": "K"},
    "Paranal": {"Y": "Y", "J": "J", "H": "H", "K": "Ks"},
}


def regime_from_wavelength(wave_ang):
    if wave_ang < 3000:
        return "ultraviolet"
    if wave_ang < 10000:
        return "optical"
    if wave_ang < 30000:
        return "nir"
    return "infrared"  # RegimeList has no "mir" entry; WISE W1/W2 fall in here


data = Table.read(DATA_FILE, format="ascii.mrt")

db = build_db_from_json(settings_file=SETTINGS_FILE)

# --- Step 4: set up every needed filter first ---
# BAND_SETUP: {svo_id_placeholder_key: (telescope, instrument, filter_name)}
BAND_SETUP = {
    "W1": ("WISE", "WISE", "W1"),
    "W2": ("WISE", "WISE", "W2"),
}
for source_code, (telescope, instrument) in SOURCE_TO_INSTRUMENT.items():
    family = telescope  # keyed by telescope name in FILTER_NAME above
    for band_letter in ("Y", "J", "H", "K"):
        fname = FILTER_NAME[family][band_letter]
        if fname is None:
            continue
        key = f"{telescope}/{instrument}.{fname}"
        BAND_SETUP[key] = (telescope, instrument, fname)

band_regime = {}
band_telescope = {}
created = existing = failed_setup = 0
for key, (telescope, instrument, filter_name) in BAND_SETUP.items():
    # Ensure Telescopes/Instruments rows exist even if PhotometryFilters already has this band
    # (the template's own PhotometryFilters.json ships some bands, e.g. Paranal/VISTA.*, whose
    # Telescopes row was never actually created -- a broken FK in the pristine template data).
    ingest_instrument(db, telescope=telescope, instrument=instrument, mode="Imaging", raise_error=False)

    exists = db.query(db.PhotometryFilters).filter(
        db.PhotometryFilters.c.band.like(f"%.{filter_name}")
    ).filter(db.PhotometryFilters.c.band.like(f"{telescope}/{instrument}.%")).table()
    if len(exists):
        svo_id = exists["band"][0]
        eff = exists["effective_wavelength_angstroms"][0]
        existing += 1
    else:
        try:
            ingest_photometry_filter(db, telescope=telescope, instrument=instrument, filter_name=filter_name)
            row = db.query(db.PhotometryFilters).filter(
                db.PhotometryFilters.c.band.like(f"{telescope}/{instrument}.%")
            ).filter(db.PhotometryFilters.c.band.like(f"%.{filter_name}")).table()
            svo_id = row["band"][0]
            eff = row["effective_wavelength_angstroms"][0]
            created += 1
        except AstroDBError as e:
            logger.warning(f"Filter setup failed for {telescope}/{instrument}.{filter_name}: {e}")
            failed_setup += 1
            continue
    regime = get_db_regime(db, regime_from_wavelength(eff), raise_error=False)
    band_regime[key] = regime
    band_telescope[key] = telescope
    # remember the resolved SVO id for this (telescope, instrument, filter_name) combo
    BAND_SETUP[key] = (telescope, instrument, filter_name, svo_id)

logger.info(f"Filter setup: {created} created, {existing} already present, {failed_setup} failed")

# --- Ingest loop ---
ingested = 0
skipped = {"duplicate": 0, "band-missing": 0, "source-missing": 0, "reference-missing": 0,
           "telescope-missing": 0, "other": 0}


def band_key_for(band_letter, source_code):
    if source_code == "CatWISE2020":
        return None  # handled separately for W1/W2
    telescope, instrument = SOURCE_TO_INSTRUMENT[source_code]
    fname = FILTER_NAME[telescope][band_letter]
    if fname is None:
        return None
    return f"{telescope}/{instrument}.{fname}"


for row in data:
    source = f"CWISE_{str(row['CWISE_J']).strip()}"

    # W1, W2 -- always present, always CatWISE2020/Maro21
    for band_letter, key in (("W1", "W1"), ("W2", "W2")):
        mag = row[band_letter]
        if key not in BAND_SETUP or len(BAND_SETUP[key]) < 4:
            skipped["band-missing"] += 1
            continue
        _, _, _, svo_id = BAND_SETUP[key]
        try:
            flags = ingest_photometry(
                db, source=source, band=svo_id, magnitude=float(mag),
                magnitude_error=float(row[f"{band_letter}_err"]),
                reference="Maro21", telescope="WISE",
                regime=band_regime.get(key), raise_error=True,
            )
            if flags.get("added"):
                ingested += 1
        except AstroDBError as e:
            msg = str(e)
            if "may be a duplicate" in msg:
                skipped["duplicate"] += 1
            elif "not found in PhotometryFilters" in msg:
                skipped["band-missing"] += 1
            elif "No unique source match" in msg:
                skipped["source-missing"] += 1
            elif "not found in Publications" in msg:
                skipped["reference-missing"] += 1
            elif "not found in Telescopes" in msg:
                skipped["telescope-missing"] += 1
            else:
                skipped["other"] += 1
                logger.warning(f"{source} {band_letter}: {msg}")

    # Y, J, H, K -- survey-dependent
    for band_letter in ("Y", "J", "H", "K"):
        if data[band_letter].mask[data["CWISE_J"] == row["CWISE_J"]][0]:
            continue
        source_code = str(row[f"{band_letter}_source"]).strip()
        key = band_key_for(band_letter, source_code)
        if key is None or key not in BAND_SETUP or len(BAND_SETUP[key]) < 4:
            skipped["band-missing"] += 1
            logger.warning(f"{source} {band_letter}: no filter set up for source code {source_code!r}")
            continue
        telescope, instrument, filter_name, svo_id = BAND_SETUP[key]
        reference = SOURCE_TO_REFERENCE.get(source_code)
        if reference is None:
            skipped["reference-missing"] += 1
            logger.warning(f"{source} {band_letter}: no reference mapped for source code {source_code!r}")
            continue
        try:
            flags = ingest_photometry(
                db, source=source, band=svo_id, magnitude=float(row[band_letter]),
                magnitude_error=float(row[f"{band_letter}_err"]),
                reference=reference, telescope=telescope,
                regime=band_regime.get(key), raise_error=True,
            )
            if flags.get("added"):
                ingested += 1
        except AstroDBError as e:
            msg = str(e)
            if "may be a duplicate" in msg:
                skipped["duplicate"] += 1
            elif "not found in PhotometryFilters" in msg:
                skipped["band-missing"] += 1
            elif "No unique source match" in msg:
                skipped["source-missing"] += 1
            elif "not found in Publications" in msg:
                skipped["reference-missing"] += 1
            elif "not found in Telescopes" in msg:
                skipped["telescope-missing"] += 1
            else:
                skipped["other"] += 1
                logger.warning(f"{source} {band_letter}: {msg}")

total_skipped = sum(skipped.values())
logger.info(f"Summary: {ingested} ingested, {total_skipped} skipped -> {skipped}")

if SAVE_DB:
    db.save_database("data/")
    logger.info("Database saved.")
else:
    logger.info("Dry run complete — NOT saved. Set SAVE_DB = True to write the database to JSON files.")
