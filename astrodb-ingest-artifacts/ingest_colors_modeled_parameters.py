"""
Ingest the 9 synthetic colors (6 Roman + 3 synth_2MASS) + shared syntherr into ModeledParameters
for every resolvable object in colors_for_dbIngest_090826.fits (701 rows).

- reference = "Hona26" for every row: these are synthetic colors computed by this paper's own
  pipeline for the whole sample, regardless of where each object's spectrum/discovery is from.
- model = "synthetic" for every row (uniform, since duplicate-object rows are now deduplicated
  rather than distinguished by model -- see below).
- unit = "mag" (colors are magnitude differences).
- syntherr = the fits 'err' column (uniform per-source value, shared across all 9 colors).
- NaN color values are skipped individually (not every object has all 9 colors); NaN never occurs
  in 'err' itself.

Deduplication (same physical object appearing under multiple fits rows), per user decisions:
- 'simple' + 'splat' both present for the same source -> keep only the 'splat' row (35 pairs);
  one triple case (2MASS J01033203+1935361: 1 simple + 2 different splat classifications) keeps
  only the *first* splat row (L6.0beta Std).
- 'simple' + 'BYW' both present for the same source -> keep only the 'BYW' row (2 cases:
  0227+0830/2003-1422, whose 'simple'-category counterparts are the space-separated
  "CWISE J022737.75+083008.8"/"CWISE J200304.70-142228.9" fits rows).
- General priority applied uniformly: BYW > splat > simple, first-occurrence tiebreak within a
  category.

Skipped entirely (no Source record): '2020-2447' (confirmed erroneous, permanently omitted),
'APMPM 0559-2903', '2MASS J2059203+175223' (reference codes SCW99A/BURGASSER-NP unresolved),
'LHS6176B' (no data found anywhere).
"""

import logging
import re
from collections import defaultdict

import numpy as np
from astropy.table import Table
from astrodb_utils import build_db_from_json

logging.basicConfig(format="%(levelname)s - %(message)s")
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

SAVE_DB = True  # set True only after a clean dry run, on explicit user confirmation

SETTINGS_FILE = "database.toml"
FITS_FILE = "/Users/eastonhonaker/Documents/GitHub/BYWsample/PAPER/simplespectra/colors_for_dbIngest_090826.fits"

REFERENCE = "Hona26"
MODEL = "synthetic"
UNIT = "mag"

COLOR_PARAMETERS = [
    "Roman_F106F129", "Roman_F106F158", "Roman_F106F213",
    "Roman_F129F158", "Roman_F129F213", "Roman_F158F213",
    "synth_2MASS_JH", "synth_2MASS_JK", "synth_2MASS_HK",
]

CATEGORY_PRIORITY = {"BYW": 0, "splat": 1, "simple": 2}


def strip_annotation(name: str) -> str:
    return re.sub(r"\s*\([^)]*\)\s*$", "", name).strip()


db = build_db_from_json(settings_file=SETTINGS_FILE)

names_to_source = {}
for row in db.query(db.Names).astropy():
    names_to_source[str(row["other_name"])] = str(row["source"])


def resolve_source(obj: str, category: str):
    if obj in names_to_source:
        return names_to_source[obj]
    if category == "splat":
        stripped = strip_annotation(obj)
        if stripped in names_to_source:
            return names_to_source[stripped]
    return None


t = Table.read(FITS_FILE)

# --- Resolve every row, group by resolved source, apply dedup priority ---
by_source = defaultdict(list)
unresolved = []
for i, row in enumerate(t):
    obj = str(row["object"]).strip()
    cat = str(row["source"])
    source = resolve_source(obj, cat)
    if source is None:
        unresolved.append(obj)
        continue
    by_source[source].append((i, obj, cat))

logger.info(f"{len(by_source)} unique sources resolved, {len(unresolved)} fits rows unresolved (skipped): {unresolved}")

selected_rows = []  # list of fits row indices to actually ingest
dedup_count = 0
for source, entries in by_source.items():
    if len(entries) == 1:
        selected_rows.append(entries[0][0])
        continue
    dedup_count += 1
    entries_sorted = sorted(entries, key=lambda e: (CATEGORY_PRIORITY.get(e[2], 99), e[0]))
    selected_rows.append(entries_sorted[0][0])
    logger.info(f"Dedup: {source} had {len(entries)} rows {[e[1] for e in entries]} -> kept {entries_sorted[0][1]!r}")

logger.info(f"{dedup_count} sources deduplicated; {len(selected_rows)} total rows to ingest ModeledParameters for")

# --- Build and insert ModeledParameters rows ---
mp_rows = []
skipped_nan = 0
for i in selected_rows:
    row = t[i]
    obj = str(row["object"]).strip()
    cat = str(row["source"])
    source = resolve_source(obj, cat)
    syntherr = float(row["err"])
    for param in COLOR_PARAMETERS:
        value = row[param]
        if value is None or value is np.ma.masked or np.ma.is_masked(value):
            skipped_nan += 1
            continue
        mp_rows.append({
            "source": source,
            "model": MODEL,
            "parameter": param,
            "value": float(value),
            "error": None,
            "error_upper": None,
            "error_lower": None,
            "syntherr": syntherr,
            "unit": UNIT,
            "comments": None,
            "reference": REFERENCE,
        })

logger.info(f"Prepared {len(mp_rows)} ModeledParameters rows ({skipped_nan} source-parameter pairs skipped as NaN)")

try:
    with db.engine.connect() as conn:
        conn.execute(db.ModeledParameters.insert().values(mp_rows))
        conn.commit()
    logger.info("Insert succeeded (in-memory).")
except Exception as e:
    logger.error(f"Insert failed: {e}")
    raise

logger.info(f"Actual ModeledParameters count in DB now: {db.query(db.ModeledParameters).count()}")
for r in db.query(db.ModeledParameters).limit(5).astropy():
    logger.info(f"  spot-check: {r['source']} {r['parameter']}={r['value']} syntherr={r['syntherr']} unit={r['unit']} ref={r['reference']}")

if SAVE_DB:
    db.save_database("data/")
    logger.info("Database saved.")
else:
    logger.info("Dry run complete — NOT saved. Set SAVE_DB = True to write the database to JSON files.")
