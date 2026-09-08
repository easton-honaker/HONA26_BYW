# Directions

Notes, decisions, and known issues for this database. Subsequent skills read this file
automatically — keep it up to date as new decisions are made.

## Database

- **Name**: `HONA26_BYW` — matches the repo directory name, becomes `db_name` in `database.toml`
  and names the SQLite file (`HONA26_BYW.sqlite`).
- **Description**: A database of new brown dwarf and substellar discoveries from the Backyard
  Worlds: Planet 9 citizen science project, with spectroscopic follow-up and synthetic Roman Space
  Telescope colors for color–spectral type relations (Honaker et al. 2026). Used as the README and
  CLAUDE.md description.

## License

- **License**: BSD 3-Clause (keep the template's)
- **Copyright holder(s)**: Easton Honaker, added alongside the existing template authors
  (AstroDBToolKit, Kelle Cruz, David Rodriguez, Arjun Savel) — applied in `LICENSE`.

## Environment

- Use the **`astrodb` conda environment** (`/Users/eastonhonaker/anaconda3/envs/astrodb`) for all
  build/test commands in this repo. The system `python3`'s `astrodb_utils` is an outdated editable
  install (v0.8) pointing at a local dev clone (`/Users/eastonhonaker/astrodb_utils`) that is
  missing `build_db_from_json` and other functions these skills depend on. This is also noted in
  `CLAUDE.md`.

## Data Overview

- Two MRT source files in `MRTs_for_bot/`: `ObjectCatalog.mrt` and `SpecObs.mrt`, **each exactly
  200 rows, one row per Source**. Joined 1:1 on `Shortname`.
- `ObjectCatalog.mrt`: shortname, CWISE_J designation, RA/Dec, WISE W1/W2, Y/J/H/K photometry (each
  with a `_source` survey code), proper motion (+ source), parallax (+ source), a `Discovery` credit
  code, and the final spectral type (`Spt`, `SptNum`, `Spt_err`).
- `SpecObs.mrt`: shortname, spectral type (`Spt`, duplicated from ObjectCatalog), instrument
  (`Telescope/Instrument`, e.g. `IRTF/SPEX`, `Magellan/FIRE`, `Keck/NIRES`, `APO/TripleSpec`,
  `CTIO/ARCoIRIS`), observation date, and an `Observer` credit code.
- A/B components (`0011-0521B`, `0809+7417B`, `1810-0657A`/`B`, `2053+3319B`) are ingested as fully
  independent `Sources` rows, not linked as companions — the `CWISE_J` value already carries the
  `A`/`B` suffix, so the derived source name is unique per component.

## Column Handling

- **Sources.source**: `"CWISE_" + <CWISE_J value>` — the `CWISE_J` column already starts with `J`,
  so do **not** insert an extra `J` (e.g. `CWISE_J000016.28-461456.4`, not
  `CWISE_JJ000016.28...`). This is the primary identifier everywhere in the database.
- **Shortname** (e.g. `0000-4614`): stored as an alternate `Names.other_name` for each source. Also
  the join key used internally to link `ObjectCatalog.mrt` rows to `SpecObs.mrt` rows during
  ingestion — not itself a standalone database column beyond the `Names` entry.
- **Spt / SptNum / Spt_err**: go in the (retained, schema-modified) `SourceTypes` table — see
  Schema Notes below — not in `Spectra`, and not in `ModeledParameters`.
- **Discovery** (ObjectCatalog) and **Observer** (SpecObs) credit codes: classify each code first.
  - **Letters only** (e.g. `MK`, `AS,TB`) → a person's initials, i.e. a new discovery/observation
    from *this* paper. Row's reference = **Honaker et al. 2026**; the initials are preserved in the
    row's `comments` field (`Sources.comments` for Discovery, `Spectra.comments` for Observer).
  - **Contains digits** (e.g. `JDK21`, `CR18`, `AR24`, `GaiaDR3`, `NSC DR2`, `WB20`) → an existing
    publication. That code's own reference becomes the row's `Sources.reference` /
    `Spectra.reference`, resolved to a real `Publications` entry (author+year lookup via
    `astrodb-ingest-publications`, with the user's help identifying the actual paper where the code
    isn't self-evident).
- **Photometry `_source` codes** (`VHS`, `PS1`, `UHS`, `2MASS`, `VIKING`, `NSC DR2`/`NSC`,
  `GaiaDR3`, `unTimely`, `CatWISE2020`, ...): each is a survey — one `Publications` entry per unique
  survey code, used as that row's `Photometry`/`ProperMotions`/`Parallaxes` reference.
- **spectrapath**: no new column. Reuse the existing `Spectra.access_url` field (nullable) — left
  blank for now, to be populated later with a permalink to each object's spectrum file.
- **9 synthetic colors** (6 Roman: `Roman_F106F129`, `Roman_F106F158`, `Roman_F106F213`
  [typo-corrected from the originally given `RomanF106F213`], `Roman_F129F158`, `Roman_F129F213`,
  `Roman_F158F213`; 3 2MASS: `synth_2MASS_JH`, `synth_2MASS_JK`, `synth_2MASS_HK`): registered as 9
  `ParameterList` rows (2026-09-08). Values arrived via
  `colors_for_dbIngest_090826.fits` (701 objects; see `astrodb-ingest-artifacts/ingest-workflow.md`
  for the full source-resolution process against SIMPLE-db and the user's tracking Google Sheet).
- **`syntherr`**: new `ModeledParameters` column added (2026-09-08, double, nullable) to hold the
  fits file's `err` column — a single uniform uncertainty value shared across all 9 synthetic
  colors for a given source (not per-color). Kept as a dedicated column rather than reusing the
  existing `ModeledParameters.error` field, per explicit user instruction.

## Source Matching

- No external Gaia/SIMBAD cross-match needed for source identity — `Sources.source` is
  deterministically derived from `CWISE_J`, and RA/Dec come directly from the MRT (CatWISE2020
  coordinates). `use_simbad=False` when ingesting sources, since coordinates are already provided.
- **RA/Dec live only on `Sources`** (`ra_deg`/`dec_deg`) — do not also write a `Positions` row.
  The `Positions` table was removed from the schema (see Schema Notes) because it duplicated
  `Sources.ra_deg`/`dec_deg` with no distinct information for this dataset (single CatWISE2020
  astrometric epoch per object, no repeat-epoch position measurements to track separately).

## Schema Notes

Schema **is** modified for this dataset — several template tables are irrelevant here and were
removed, and `SourceTypes` gained two new columns to hold numeric spectral-type data.

- **`ProperMotions` upper/lower error columns removed**: `pm_ra_error_upper`, `pm_ra_error_lower`,
  `pm_dec_error_upper`, `pm_dec_error_lower` dropped from `schema.yaml` — no data source in this
  dataset ever populates asymmetric PM errors (only a single symmetric `pm_ra_error`/`pm_dec_error`
  per MRT). Removing them after ingestion required stripping the now-orphaned keys from the
  already-saved `data/source/*.json` ProperMotions rows (they'd been written as explicit `null`s).
- **Removed tables** (no data in this dataset): `RadialVelocities`, `RotationalParameters`,
  `Morphology`, `Associations`, `AssociationList`, `CompanionList`, `CompanionRelationships`,
  `CompanionParameters`, and **`Positions`** (redundant with `Sources.ra_deg`/`dec_deg` — see
  Source Matching above). A/B components are independent Sources, not linked companions, so the
  Companion tables are not needed. `database.toml`'s `lookup_tables` list was updated to match
  (dropped `AssociationList`/`CompanionList`).
- **Kept and repurposed**: `SourceTypes` / `SourceTypeList`. `SourceTypeList` gets one row per
  unique **normalized** `Spt` string value (e.g. `T7.0`, `L2.0`, `sdL3.0`, `d/sdM8.0`, `L2.0beta`,
  `L6.0gamma`) — every whole-number spectral type has `.0` inserted for consistency with
  half-types (`T4.5`, `L0.5`, …), per user decision 2026-09-08. This merged one formatting
  inconsistency in the MRT (`T7` vs `T7.0` for objects with identical `SptNum=27.0`) into a single
  entry: 63 raw strings → 62 unique `SourceTypeList` rows. `SourceTypes` gets two new
  (nullable, double) columns added to hold the numeric companions of `Spt`:
  - `spectral_type_number` — from `SptNum`
  - `spectral_type_uncertainty` — from `Spt_err`
  - `SourceTypes.source_type` = `Spt`; `SourceTypes.reference` = Honaker et al. 2026 (the "Final
    Spectral Type (This Work)" per the MRT header); `SourceTypes.adopted` = `true` for every row,
    since it's the paper's adopted final type.
- **Regime is constant**: `Spectra.regime = "nir"` for every row (all listed instruments
  — SPEX, FIRE, NIRES, TripleSpec, ARCoIRIS — are NIR spectrographs).
- **Mode is constant**: `Spectra.mode = "spectroscopy"` for every row. `Instruments.mode` is a
  free-text field (not a fixed enum), so this is a valid, uniform value; one `Instruments` row per
  `(instrument, telescope)` pair gets `mode="spectroscopy"`.
- **Template example data removed**: `data/source/*.json` (6 fake template objects) and
  `data/reference/AssociationList.json`/`CompanionList.json` were deleted (inconsistent with the
  trimmed schema; our real 200 objects will populate `data/source/` instead). Stale placeholder
  rows in `Publications.json`, `SourceTypeList.json`, `ParameterList.json` were also cleared, but
  the 4 real Publications entries the WISeREP-derived `Telescopes`/`Instruments`/`PhotometryFilters`
  lookup data still depends on (`Cohe03`, `Cutr03`, `Wrig10`, `Gaia23`) were kept.
- **Empty-array JSON gotcha**: never represent "no data yet" for a `data/reference/*.json` lookup
  table by writing `[]` — `astrodbkit.load_table()` mishandles an empty array as "insert one
  default row," which fails with a confusing `NOT NULL` `IntegrityError`. Delete the file instead;
  a missing file is skipped cleanly. (Logged in `gotchas.md`.)

## Publications reference map (resolved during `astrodb-ingest-publications`)

All 31 references now exist in `Publications` (`data/reference/Publications.json`). Use this table
directly when constructing `Sources.reference` / `Photometry.reference` / `ProperMotions.reference`
/ `Parallaxes.reference` / `Spectra.reference` — no further lookup needed except for the 7 pending
rows.

| MRT code (Discovery / `_source` / `PM_source` / `Plx_source`) | Publications.reference |
|---|---|
| Letters-only Discovery/Observer credit (any combination of pure-letter initials) | `Hona26` |
| `2MASS` | `Skru06` |
| `CatWISE2020` | `Maro21` |
| `GaiaDR3` | `Gaia23` (existing) |
| `VHS` (incl. `VHS (Adam)`) | `McMa13` |
| `UHS`, `UHS DR3`, `UHS (Adam)` | `Dye_18` |
| `VIKING` (incl. `(Adam)`/`+UKIDSS`/`+VHS` combos) | `Edge13` |
| `UKIDSS`, `UKIDSS LAS`, `UKIDSS GCS`, `UKIDSS GPS` | `Lawr07` |
| `PS1`, `PS1 (Adam)` | `Cham16` |
| `VVV` | `Minn10` |
| `VIRAC2` | `Smit25` (Smith et al. 2025, `smith25_virac2` in the user's bib) |
| `unTimely`, `unTimely (Adam)` | `Meis23` |
| `NSC`, `NSC DR2`, `NSC (Adam)` | `Nide21` |
| `Best20` | `Best20` |
| `Kirk21` | `Kirk21` |
| `ACS16` | `Schn16` |
| `ACS17` | `Schn17` |
| `ACS26` | `Schn26` |
| `AM20a` | `Meis20` |
| `AR24` | `Roth24` |
| `JDK21` | `Kirk21` (same paper as PM_source `Kirk21`) |
| `JDK24` | `Kirk24` |
| `RG12` | `Grif12` |
| `WB20` | `Best20` (same paper as PM_source `Best20`) |

## Known Issues / Open Questions

- ~~7 digit-suffixed codes ingested with placeholder metadata only~~ **Resolved 2026-09-08**: all 7
  backfilled from the user-supplied `bibs.bib` — `CR18`→Reylé 2018 (`2018A&A...619L...8R`),
  `CC15`→Cardoso et al. 2015 (`2015MNRAS.450.2486C`), `DS21`→Sebastian et al. 2021
  (`2021A&A...645A.100S`), `JDK16`→Kirkpatrick et al. 2016 (`2016ApJS..224...36K`), `JG23`→Gagné et
  al. 2023 (`2023ApJ...945..119G`), `NS16`→Skrzypek et al. 2016 (`2016A&A...589A..49S`),
  `SK24`→Karpov et al. (`2025A&A...695A.195K` — dated 2025 in the bib despite the "24" code; used
  the real bibliographic data regardless). Zero `Publications` rows still missing a bibcode except
  `Hona26` itself (this paper, still in prep, as intended).
- Exact PhotometryFilters/SVO band IDs for each survey's Y/J/H/K bands — **resolved** during
  `astrodb-ingest-photometry` (see `ingest-workflow.md`).
