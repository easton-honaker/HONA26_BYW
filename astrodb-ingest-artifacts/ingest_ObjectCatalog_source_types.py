"""
Ingest SourceTypeList (lookup) and SourceTypes for all 200 objects in ObjectCatalog.mrt.

Per astrodb-build-artifacts/directions.md, Spt/SptNum/Spt_err route to the (schema-modified)
SourceTypes table: source_type = normalized Spt string, spectral_type_number = SptNum,
spectral_type_uncertainty = Spt_err, reference = "Hona26" (the paper's own "Final Spectral Type
(This Work)"), adopted = True for every row.

Spt normalization (per user decision, 2026-09-08): every whole-number spectral type gets ".0"
inserted for consistency with half-types (T7 -> T7.0, L1beta -> L1.0beta, d/sdL0 -> d/sdL0.0);
already-decimal values (L0.5, M6.5, T4.5, ...) are unchanged. This merges "T7"/"T7.0" (same
SptNum=27.0, a formatting inconsistency in the MRT for one object) into a single SourceTypeList
entry: 63 raw strings -> 62 unique normalized types.

No dedicated astrodb_utils helper exists for SourceTypeList/SourceTypes (same situation as
ProperMotions/Parallaxes), so rows are inserted directly via db.<Table>.insert().
"""

import logging
import re

from astropy.table import Table
from astrodb_utils import build_db_from_json

logging.basicConfig(format="%(levelname)s - %(message)s")
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

SAVE_DB = True  # set True only after a clean dry run, on explicit user confirmation

SETTINGS_FILE = "database.toml"
DATA_FILE = "MRTs_for_bot/ObjectCatalog.mrt"

SPT_PATTERN = re.compile(r"^(?P<prefix>d/sd|esd|sd)?(?P<cls>[LMTY])(?P<num>\d+)(?P<dec>\.\d+)?(?P<suffix>[a-zA-Z]*)$")


def normalize_spt(raw: str) -> str:
    s = raw.strip()
    m = SPT_PATTERN.match(s)
    if not m:
        raise ValueError(f"Unrecognized spectral type format: {s!r}")
    prefix = m.group("prefix") or ""
    cls_ = m.group("cls")
    num = m.group("num")
    dec = m.group("dec") or ".0"
    suffix = m.group("suffix") or ""
    return f"{prefix}{cls_}{num}{dec}{suffix}"


data = Table.read(DATA_FILE, format="ascii.mrt")

db = build_db_from_json(settings_file=SETTINGS_FILE)

# --- Build SourceTypeList (unique normalized types) ---
# .astropy() on a zero-row query returns a Table with no columns at all (same empty-table quirk
# seen elsewhere in astrodbkit), so a plain count check avoids indexing into a missing column.
if db.query(db.SourceTypeList).count() == 0:
    existing_types = set()
else:
    existing_types = set(db.query(db.SourceTypeList.c.source_type).astropy()["source_type"])
new_types = sorted({normalize_spt(str(row["Spt"])) for row in data} - existing_types)

source_type_list_rows = [{"source_type": t, "comments": None} for t in new_types]

# --- Build SourceTypes rows ---
source_types_rows = []
for row in data:
    source = f"CWISE_{str(row['CWISE_J']).strip()}"
    source_types_rows.append({
        "source": source,
        "source_type": normalize_spt(str(row["Spt"])),
        "comments": None,
        "adopted": True,
        "spectral_type_number": float(row["SptNum"]),
        "spectral_type_uncertainty": float(row["Spt_err"]),
        "reference": "Hona26",
    })

logger.info(f"Prepared {len(source_type_list_rows)} new SourceTypeList rows, {len(source_types_rows)} SourceTypes rows")

try:
    with db.engine.connect() as conn:
        if source_type_list_rows:
            conn.execute(db.SourceTypeList.insert().values(source_type_list_rows))
        conn.execute(db.SourceTypes.insert().values(source_types_rows))
        conn.commit()
    logger.info("Insert succeeded (in-memory).")
except Exception as e:
    logger.error(f"Insert failed: {e}")
    raise

n_stl = db.query(db.SourceTypeList).count()
n_st = db.query(db.SourceTypes).count()
logger.info(f"Summary: SourceTypeList rows in DB: {n_stl}, SourceTypes rows in DB: {n_st}")

if SAVE_DB:
    db.save_database("data/")
    logger.info("Database saved.")
else:
    logger.info("Dry run complete — NOT saved. Set SAVE_DB = True to write the database to JSON files.")
