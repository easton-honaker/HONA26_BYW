"""
Add the 7 new Publications references discovered while resolving the 51 'BYW'-category
objects from colors_for_dbIngest_090826.fits against the user's Google Sheet
(https://docs.google.com/spreadsheets/d/1UlVTzc08b6Radd_velEsWJkXuMdSo6gmhe-yk8MfGrM),
whose "Disc" column hyperlinks (extracted via xlsx export, since CSV strips them) resolve to
NASA ADS abstract pages.

JDK23 and AJB25 turned out to be duplicates of papers already covered (JDK23 = same arXiv ID as
Kirk24; AJB25 = the published version of burgasser25_sdT) -- reused their existing references
rather than creating new rows. AM20b and ACS23 could only be confirmed to the bibcode level (no
title/DOI found via Crossref after multiple query attempts) -- ingested with bibcode only.
"""

import logging

from astrodb_utils import build_db_from_json
from astrodb_utils.publications import ingest_publication, find_publication, check_ads_token

logging.basicConfig(format="%(levelname)s - %(message)s")
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

SAVE_DB = True  # set True only after a clean dry run, on explicit user confirmation

SETTINGS_FILE = "database.toml"

IGNORE_ADS = not check_ads_token()

PUBLICATIONS = [
    {"reference": "Sang23", "doi": "10.3847/1538-4357/acff66", "bibcode": "2023ApJ...959...63S",
     "description": "The Hawaii Infrared Parallax Program. VI. The Fundamental Properties of 1000+ Ultracool Dwarfs and Planetary-mass Objects Using Optical to Mid-infrared Spectral Energy Distributions and Comparison to BT-Settl and ATMO 2020 Model Atmospheres"},
    {"reference": "AM20b", "doi": None, "bibcode": "2020ApJ...899..123M",
     "description": None},
    {"reference": "ACS23", "doi": None, "bibcode": "2023ApJ...943L..16S",
     "description": None},
    {"reference": "GR23a", "doi": "10.3847/2515-5172/ace448", "bibcode": "2023RNAAS...7..144R",
     "description": "Scarlet Spectra: Two Red L Dwarfs Revealed by SOAR"},
    {"reference": "Burg25", "doi": "10.3847/1538-4357/adb39f", "bibcode": "2025ApJ...982...79B",
     "description": "New Cold Subdwarf Discoveries from Backyard Worlds and a Metallicity Classification System for T Subdwarfs"},
    {"reference": "Fahe20", "doi": "10.3847/1538-4357/ab5303", "bibcode": "2020ApJ...889..176F",
     "description": "WISE 2150-7520AB: A Very Low-mass, Wide Comoving Brown Dwarf System Discovered through the Citizen Science Project Backyard Worlds: Planet 9"},
    {"reference": "ES22", "doi": "10.3847/2041-8213/ac51d8", "bibcode": "2022ApJ...926L..12S",
     "description": "CWISE J014611.20-050850.0AB: The Widest Known Brown Dwarf Binary in the Field"},
]

db = build_db_from_json(settings_file=SETTINGS_FILE)

added = already_present = failed = 0
for pub in PUBLICATIONS:
    found, result = find_publication(db, reference=pub["reference"])
    if found:
        already_present += 1
        logger.info(f"Already present, skipping: {pub['reference']} ({result})")
        continue
    try:
        ingest_publication(db, doi=pub["doi"], bibcode=pub["bibcode"], reference=pub["reference"],
                            description=pub["description"], ignore_ads=IGNORE_ADS)
        added += 1
        logger.info(f"Ingested: {pub['reference']}")
    except Exception as e:
        failed += 1
        logger.warning(f"Failed to ingest {pub['reference']}: {e}")

logger.info(f"Summary: {added} added, {already_present} already present, {failed} failed")

if SAVE_DB:
    db.save_database("data/")
    logger.info("Database saved.")
else:
    logger.info("Dry run only — database NOT saved.")
