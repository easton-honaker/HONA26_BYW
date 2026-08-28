"""
Ingest publications resolved from the user-provided bibs.bib: survey/instrument reference
papers plus the digit-suffixed Discovery/Observer credit codes that resolve to real papers
(per astrodb-build-artifacts/directions.md's letters-only vs. contains-digits rule).

No ADS token is configured, so ignore_ads=True; DOI/bibcode were verified by hand against
bibs.bib (cross-checked with Crossref where the user hadn't yet supplied the file) and are
passed through directly rather than looked up.
"""

import logging

from astrodb_utils import build_db_from_json
from astrodb_utils.publications import (
    ingest_publication,
    find_publication,
    check_ads_token,
)

logging.getLogger("astrodb_utils").setLevel(logging.INFO)
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)
logging.basicConfig(format="%(levelname)s - %(message)s")

SAVE_DB = True  # set True only after a clean dry run, on explicit user confirmation

SETTINGS_FILE = "database.toml"

IGNORE_ADS = not check_ads_token()
if IGNORE_ADS:
    logger.warning(
        "No ADS token found — ingesting with ignore_ads=True. "
        "DOI/bibcode were resolved by hand from bibs.bib / Crossref."
    )

# Each entry: reference shortname (first-4-letters-of-surname + 2-digit-year), doi, bibcode,
# description (title). Verified against the user-supplied bibs.bib except where noted.
PUBLICATIONS = [
    # --- Survey / instrument reference papers ---
    {"reference": "Skru06", "doi": "10.1086/498708", "bibcode": "2006AJ....131.1163S",
     "description": "The Two Micron All Sky Survey (2MASS)"},
    {"reference": "Maro21", "doi": "10.3847/1538-4365/abd805", "bibcode": "2021ApJS..253....8M",
     "description": "The CatWISE2020 Catalog"},
    {"reference": "McMa13", "doi": None, "bibcode": "2013Msngr.154...35M",
     "description": "First Scientific Results from the VISTA Hemisphere Survey (VHS)"},
    {"reference": "Dye_18", "doi": "10.1093/mnras/stx2622", "bibcode": "2018MNRAS.473.5113D",
     "description": "The UKIRT Hemisphere Survey: definition and J-band data release"},
    {"reference": "Edge13", "doi": None, "bibcode": "2013Msngr.154...32E",
     "description": "The VISTA Kilo-degree Infrared Galaxy (VIKING) Survey: Bridging the Gap between Low and High Redshift"},
    {"reference": "Lawr07", "doi": "10.1111/j.1365-2966.2007.12040.x", "bibcode": "2007MNRAS.379.1599L",
     "description": "The UKIRT Infrared Deep Sky Survey (UKIDSS)"},
    {"reference": "Minn10", "doi": "10.1016/j.newast.2009.12.002", "bibcode": "2010NewA...15..433M",
     "description": "VISTA Variables in the Via Lactea (VVV): The public ESO near-IR variability survey of the Milky Way"},
    {"reference": "Meis23", "doi": "10.3847/1538-3881/aca2ab", "bibcode": "2023AJ....165...36M",
     "description": "unTimely: a Full-sky, Time-domain unWISE Catalog"},
    {"reference": "Nide21", "doi": "10.3847/1538-3881/abd6e1", "bibcode": "2021AJ....161..192N",
     "description": "Second Data Release of the All-sky NOIRLab Source Catalog"},
    {"reference": "Cham16", "doi": "10.48550/arXiv.1612.05560", "bibcode": "2016arXiv161205560C",
     "description": "The Pan-STARRS1 Surveys"},
    {"reference": "Best20", "doi": "10.3847/1538-3881/ab84f4", "bibcode": "2020AJ....159..257B",
     "description": "The Hawaii Infrared Parallax Program. IV. A Comprehensive Parallax Survey of L0-T8 Dwarfs with UKIRT"},
    {"reference": "Kirk21", "doi": "10.3847/1538-4365/abd107", "bibcode": "2021ApJS..253....7K",
     "description": "The Field Substellar Mass Function Based on the Full-sky 20 pc Census of 525 L, T, and Y Dwarfs"},

    # --- Digit-suffixed Discovery/Observer credit codes resolved to real papers ---
    {"reference": "Schn16", "doi": "10.3847/0004-637X/817/2/112", "bibcode": "2016ApJ...817..112S",
     "description": "A Proper Motion Survey Using the First Sky Pass of NEOWISE-reactivation Data"},
    {"reference": "Schn17", "doi": "10.3847/1538-3881/aa6624", "bibcode": "2017AJ....153..196S",
     "description": "A 2MASS/AllWISE Search for Extremely Red L Dwarfs: The Discovery of Several Likely L Type Members of beta Pic, AB Dor, Tuc-Hor, Argus, and the Hyades"},
    {"reference": "Schn26", "doi": "10.3847/1538-3881/ae5b60", "bibcode": "2026AJ....171..341S",
     "description": "Three Thousand Motion-confirmed L and T Dwarf Candidates from the Backyard Worlds: Planet 9 Citizen Science Project"},
    {"reference": "Meis20", "doi": "10.3847/1538-4357/ab6215", "bibcode": "2020ApJ...889...74M",
     "description": "Expanding the Y Dwarf Census with Spitzer Follow-up of the Coldest CatWISE Solar Neighborhood Discoveries"},
    {"reference": "Roth24", "doi": "10.3847/1538-3881/ad324e", "bibcode": "2024AJ....167..253R",
     "description": "89 New Ultracool Dwarf Comoving Companions Identified with the Backyard Worlds: Planet 9 Citizen Science Project"},
    {"reference": "Kirk24", "doi": "10.3847/1538-4365/ad24e2", "bibcode": "2024ApJS..271...55K",
     "description": "The Initial Mass Function Based on the Full-sky 20 pc Census of ~3600 Stars and Brown Dwarfs"},
    {"reference": "Grif12", "doi": "10.1088/0004-6256/144/5/148", "bibcode": "2012AJ....144..148G",
     "description": "Spitzer Photometry of WISE-selected Brown Dwarf and Hyper-luminous Infrared Galaxy Candidates"},

    # --- This paper itself (in prep — no DOI/bibcode yet). Used as the fallback reference for
    # every letters-only Discovery/Observer credit code, and as the SourceTypes reference. ---
    {"reference": "Hona26", "doi": None, "bibcode": None,
     "description": "New Discoveries, Spectroscopic Follow-up From The Backyard Worlds: Planet 9 Citizen Science Project and Synthetic Roman Space Telescope Substellar Color-Spectral Type Relations"},
]

db = build_db_from_json(settings_file=SETTINGS_FILE)

added = already_present = failed = 0
for pub in PUBLICATIONS:
    doi = pub.get("doi")
    bibcode = pub.get("bibcode")
    reference = pub.get("reference")
    label = reference or doi or bibcode

    found, result = find_publication(db, reference=reference, doi=doi, bibcode=bibcode)
    if found:
        already_present += 1
        logger.info(f"Already present, skipping: {label} ({result})")
        continue

    try:
        ingest_publication(
            db,
            doi=doi,
            bibcode=bibcode,
            reference=reference,
            description=pub.get("description"),
            ignore_ads=IGNORE_ADS,
        )
        added += 1
        logger.info(f"Ingested: {label}")
    except Exception as e:
        failed += 1
        logger.warning(f"Failed to ingest {label}: {e}")

logger.info(f"Summary: {added} added, {already_present} already present, {failed} failed")

if SAVE_DB:
    db.save_database("data/")
    logger.info("Database saved.")
else:
    logger.info("Dry run only — database NOT saved.")
