"""
RESEARCH SCRIPT (no writes to our database) -- resolve every object in
colors_for_dbIngest_090826.fits against either our existing 200 Sources, or SIMPLE-db (for the
other ~501 objects), per the user's instructions:
  - 'simple'/'splat' rows: full 2MASS/2MASP designation (splat rows have a trailing
    " (<Spt> Std)" annotation to strip first) -- match by exact name against SIMPLE-db.
  - 'BYW' rows not already in our 200: shortname implies an approximate CWISE J-designation
    coordinate (hhmm+-ddmm, minute-truncated) -- match by coordinate cone search against SIMPLE-db.

Outputs a summary + a resolved/unresolved table for user review before any ingestion.
"""

import json
import re
from collections import Counter

from astropy.table import Table
from astropy.coordinates import Angle
import astropy.units as u
from astrodb_utils import build_db_from_json
from astrodb_utils.sources import find_source_in_db

FITS_FILE = "/Users/eastonhonaker/Documents/GitHub/BYWsample/PAPER/simplespectra/colors_for_dbIngest_090826.fits"
SIMPLE_DB_DIR = "/private/tmp/claude-501/-Users-eastonhonaker-Documents-UD-Research-HONA26-BYW/423d761d-b102-4d5f-b253-a6ab19f1b789/scratchpad/SIMPLE-db"

# --- Load our own 200-object database's known shortnames -> source names ---
import glob
our_shortname_to_source = {}
for fp in glob.glob("data/source/*.json"):
    d = json.load(open(fp))
    src = d["Sources"][0]["source"]
    for n in d.get("Names", []):
        our_shortname_to_source[n["other_name"]] = src

# --- Load SIMPLE-db ---
import os
os.chdir(SIMPLE_DB_DIR)
simple_db = build_db_from_json(settings_file="database.toml")
os.chdir("/Users/eastonhonaker/Documents/UD/Research/HONA26_BYW")

t = Table.read(FITS_FILE)


def parse_byw_shortname_to_radec(shortname: str):
    # e.g. "0559-0120" or "0643+1950A" -> approx RA/Dec in degrees (arcmin precision)
    m = re.match(r"^(\d{2})(\d{2})([+-])(\d{2})(\d{2})", shortname)
    if not m:
        return None
    hh, mm, sign, dd, dmm = m.groups()
    ra_deg = 15 * (int(hh) + int(mm) / 60)
    dec_deg = (1 if sign == "+" else -1) * (int(dd) + int(dmm) / 60)
    return ra_deg, dec_deg


def strip_splat_annotation(name: str) -> str:
    return re.sub(r"\s*\([^)]*\)\s*$", "", name).strip()


resolved = []   # dicts: object, our_source(existing) OR simple_match(name,ra,dec,reference), status
unresolved = []

for row in t:
    obj = str(row["object"]).strip()
    src_cat = str(row["source"]).strip()

    # Already in our 200?
    if obj in our_shortname_to_source:
        resolved.append({"object": obj, "category": src_cat, "status": "existing_200",
                          "matched_source": our_shortname_to_source[obj]})
        continue

    if src_cat in ("simple", "splat"):
        query_name = strip_splat_annotation(obj) if src_cat == "splat" else obj
        matches = find_source_in_db(simple_db, query_name, use_simbad=False,
                                     ra_col_name="ra", dec_col_name="dec")
        if len(matches) == 1:
            row_simple = simple_db.query(simple_db.Sources).filter(
                simple_db.Sources.c.source == matches[0]).table()
            resolved.append({
                "object": obj, "category": src_cat, "status": "simple_name_match",
                "matched_source": matches[0],
                "ra": float(row_simple["ra"][0]), "dec": float(row_simple["dec"][0]),
                "reference": row_simple["reference"][0],
            })
        else:
            unresolved.append({"object": obj, "category": src_cat, "query_name": query_name,
                                "n_matches": len(matches)})

    elif src_cat == "BYW":
        radec = parse_byw_shortname_to_radec(obj)
        if radec is None:
            unresolved.append({"object": obj, "category": src_cat, "reason": "unparseable shortname"})
            continue
        ra_deg, dec_deg = radec
        matches = find_source_in_db(simple_db, obj, ra=ra_deg, dec=dec_deg,
                                     search_radius=90 * u.arcsec, use_simbad=False,
                                     ra_col_name="ra", dec_col_name="dec")
        if len(matches) == 1:
            row_simple = simple_db.query(simple_db.Sources).filter(
                simple_db.Sources.c.source == matches[0]).table()
            resolved.append({
                "object": obj, "category": src_cat, "status": "byw_coord_match",
                "matched_source": matches[0],
                "ra": float(row_simple["ra"][0]), "dec": float(row_simple["dec"][0]),
                "reference": row_simple["reference"][0],
            })
        else:
            unresolved.append({"object": obj, "category": src_cat,
                                "approx_ra": ra_deg, "approx_dec": dec_deg, "n_matches": len(matches)})
    else:
        unresolved.append({"object": obj, "category": src_cat, "reason": "unknown category"})

print("=== Summary ===")
print("Total rows in fits:", len(t))
print("Resolved:", len(resolved))
print("  by status:", Counter(r["status"] for r in resolved))
print("Unresolved:", len(unresolved))
print()
print("=== Unresolved sample (first 30) ===")
for u_ in unresolved[:30]:
    print(u_)

with open("astrodb-ingest-artifacts/colors_fits_resolution.json", "w") as f:
    json.dump({"resolved": resolved, "unresolved": unresolved}, f, indent=2, default=str)
print()
print("Full results written to astrodb-ingest-artifacts/colors_fits_resolution.json")
