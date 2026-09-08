"""
Ingest Sources (+ Names) for the 51 'BYW'-category objects from colors_for_dbIngest_090826.fits
that are NOT among our own 200 discoveries, using RA/Dec/Jname from the user's Google Sheet
(https://docs.google.com/spreadsheets/d/1UlVTzc08b6Radd_velEsWJkXuMdSo6gmhe-yk8MfGrM), downloaded
as astrodb-ingest-artifacts/scratch/byw_sheet.csv (CSV export) with Disc-column hyperlinks
extracted separately from an xlsx export (CSV strips hyperlinks).

- source = "CWISE_" + Jname (same convention as our own 200: Jname already starts with "J").
- Shortname added as an alternate Names.other_name.
- Disc code resolved to a Publications reference: letters-only codes not handled here (only one
  case, "EastonH", held back per user instruction -- not this paper's own credit, needs a
  separate decision); digit-suffixed codes resolved via DISC_TO_REFERENCE (built from the same
  ObjectCatalog.mrt-derived resolutions plus 7 newly-added references -- see
  ingest_byw_sheet_publications.py). Comma-combos like "RG12, Azul" use the first (citable) code's
  reference and drop the bare extra name, per user instruction.
- Two shortnames (0643+1950A, 0146-0508B) have no separate row in the sheet for their lettered
  component -- the sheet's un-lettered "0643+1950"/"0146-0508" row's coordinates are reused, since
  that's the best available data. Flagged as a known limitation.
- epoch_year = 2015.4 (CatWISE2020 reference epoch), same as our own 200, since these are also
  CatWISE-based positions.
"""

import logging

import pandas as pd
from astrodb_utils import build_db_from_json
from astrodb_utils.sources import ingest_source, ingest_name

logging.basicConfig(format="%(levelname)s - %(message)s")
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

SAVE_DB = True  # set True only after a clean dry run, on explicit user confirmation

SETTINGS_FILE = "database.toml"
SHEET_CSV = "astrodb-ingest-artifacts/scratch/byw_sheet.csv"
EPOCH_YEAR = 2015.4

TARGET_SHORTNAMES = [
    "0022-0652", "0041-4019", "0115-4616", "0119-4937", "0119-4502", "0144+3802",
    "0146-0508B", "0205+5944", "0224+1526", "0227+0830", "0305-5826", "0345+5137",
    "0412-0734", "0453+2033", "0506+0738", "0554-0008", "0558-4502", "0558-2330",
    "0559-0120", "0609+0625", "0627-0028", "0635-1430", "0640-2352", "0643+1950A",
    "0657+1633", "0724+4307", "0734-4330", "0737-2526", "0738+5254", "0743+3146",
    "0749-6827", "0752+0538", "0756-0637", "0809-3720", "0917-6344", "0930-7431",
    "0943+3356", "1015-1115", "1315-4936", "1324-0526", "1417+0418", "1428-0644",
    "1659-3511", "1814-2025", "2012+7017", "2021+1524", "2138-3138", "2150-7520",
    "2218+1146", "2331+6443", "2338-3854", "2344-4755",
]

# HELD BACK per user instruction ("leave it blank for now and remind me about it later"):
# 2020-2447, Disc="EastonH" -- a bare person-name credit from this broader tracking sheet, not
# this paper's own "Hona26" discovery credit, and not yet identified to a specific paper.

DISC_TO_REFERENCE = {
    "WB20": "Best20", "RG12": "Grif12", "AR24": "Roth24", "JDK21": "Kirk21",
    "AM20a": "Meis20", "CR18": "CR18", "JDK23": "Kirk24", "AS23": "Sang23",
    "AM20b": "AM20b", "ACS23": "ACS23", "GR23a": "GR23a", "AJB25": "Burg25",
    "JF20": "Fahe20", "ES22": "ES22",
}


def resolve_disc(disc_raw: str) -> str:
    # Combos like "RG12, Azul" -> use the first (citable) code, drop the bare extra name.
    first_code = disc_raw.split(",")[0].strip()
    return DISC_TO_REFERENCE[first_code]


df = pd.read_csv(SHEET_CSV)
df.columns = [c.lstrip(";") for c in df.columns]

db = build_db_from_json(settings_file=SETTINGS_FILE)

ingested = skipped = 0
for shortname in TARGET_SHORTNAMES:
    base_shortname = shortname.rstrip("AB") if shortname not in df["shortname"].values else shortname
    row = df[df["shortname"] == base_shortname]
    if len(row) != 1:
        logger.warning(f"Skipping {shortname}: {len(row)} sheet rows found for {base_shortname!r}")
        skipped += 1
        continue
    row = row.iloc[0]

    jname = str(row["Jname"]).strip()
    source = f"CWISE_{jname}"
    ra = float(row["catWISE RA"])
    dec = float(row["catWISE Dec"])

    try:
        reference = resolve_disc(str(row["Disc"]))
    except KeyError as e:
        logger.warning(f"Skipping {shortname}: unresolved Disc code {e}")
        skipped += 1
        continue

    try:
        ingest_source(
            db, source, reference, ra=ra, dec=dec, epoch=EPOCH_YEAR,
            raise_error=False, search_db=False, use_simbad=False,
        )
        ingest_name(db, source=source, other_name=shortname, raise_error=False)
        ingested += 1
    except Exception as e:
        logger.warning(f"Failed to ingest {source} ({shortname}): {e}")
        skipped += 1

logger.info(f"Summary: {ingested} ingested, {skipped} skipped, {len(TARGET_SHORTNAMES)} total targets")

if SAVE_DB:
    db.save_database("data/")
    logger.info("Database saved.")
else:
    logger.info("Dry run complete — NOT saved. Set SAVE_DB = True to write the database to JSON files.")
