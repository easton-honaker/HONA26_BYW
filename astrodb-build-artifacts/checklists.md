# AstroDB build-workflow checklists

## astrodb-build-setup

- [x] **Directions** — `astrodb-build-artifacts/directions.md` was drafted collaboratively with the user before setup edits were made; used for name/description.
- [x] The repo is present — Path B, already cloned (remote `origin` = `https://github.com/easton-honaker/HONA26_BYW.git`), structure verified (`data/`, `database.toml`, `schema.yaml` all present).
- [x] Template's pre-generated schema representations removed — `docs/figures/schema_erd.png` and `docs/schema/*.md` confirmed gone.
- [x] `db_name` in `database.toml` set to `HONA26_BYW`.
- [x] **README** — title/description updated from `directions.md`; astrodb-utils line and ERD image link removed; bottom credit line to AstroDB Toolkit/template kept intact.
- [x] **CLAUDE.md** — project description updated to reflect this database; Git/GitHub section is this repo's own custom policy (not template boilerplate) and was kept as-is; `astrodb-template.sqlite` references renamed to `HONA26_BYW.sqlite`; `CompanionParameters` example replaced with `SourceTypes` (Companion tables are being removed from schema.yaml).
- [x] **LICENSE** — copyright line now reads `Copyright (c) 2026, Easton Honaker, AstroDBToolKit, Kelle Cruz, David Rodriguez, Arjun Savel` (added alongside template authors, per skill default).
- [x] **Artifacts** — `astrodb-build-artifacts/` exists and contains `directions.md` (user-authored, not a placeholder).
- [x] User told the cloned directory is the project directory going forward; next step named (parse the two MRT tables).
- [x] Repo name (`HONA26_BYW`) and `db_name` (`HONA26_BYW`) match — no mismatch to raise.
- [x] Gotchas — none logged for this skill.

## astrodb-build-parse-table

- [x] Descriptions were extracted using astropy's MRT reader (`Table.read(..., format="ascii.mrt")`), which reliably populates `.description` for CDS/MRT files — not taken from raw Step-2 print output.
- [x] Both input files are `.mrt` and were confirmed via the `Byte-by-byte Description of file` header signature before any pandas fallback was considered (astropy's MRT reader succeeded directly, no fallback needed).
- [x] Numeric columns spot-checked for sentinel fill values (999, -999, -99.9, 99.9, 0.0 tested across all float columns in ObjectCatalog.mrt) — none found; all missing data is properly masked, not a placeholder value.
- [x] No missing descriptions/units remained — every column had a description and unit (or a legitimate "—" for dimensionless/string fields) straight from the MRT header; no gap-filling questions were needed.
- [x] dtypes shown as human-readable strings (`float64`, `str`) in both output files, not raw numpy codes.
- [x] Output written to fresh files in `astrodb-build-artifacts/`: `ObjectCatalog-parsed-data-table.md`/`.html` and `SpecObs-parsed-data-table.md`/`.html` — no existing files were overwritten.
- [x] Both files read successfully with astropy in a verified Python 3.11+ environment (system `python3` already had astropy/pandas); sidecar `astrodb-build-artifacts/astrodb-parse-result.json` records reader, format, and row count for both files, including output paths.
- [x] Links to all four output files shown in chat; user invited to review before proceeding.
- [x] No skill problems worth logging in `gotchas.md`.

## astrodb-build-schema-match

- [x] Input was already-parsed mapping tables from `astrodb-build-parse-table` (both MRT files) — no separate parse invocation needed.
- [x] Read `references/schema.md` before mapping; applied name/unit/description matching layers, but nearly every column was resolved directly by explicit rules already recorded in `directions.md` (source-name construction, Discovery/Observer classification, SourceTypes repurposing, constant regime/mode), which took precedence over default heuristics.
- [x] Photometry band names flagged for per-row SVO resolution (Y/J/H/K vary by survey: VHS/UHS/PS1/2MASS/VIKING) rather than assumed generic — captured in the Lookup Table Checklist for the ingest-photometry step.
- [x] Every input column has a row with DB Table, DB Field, Confidence, Notes for both files; `Shortname`/`Spt` in SpecObs.mrt marked User-assigned/Ignored respectively rather than silently dropped.
- [x] No columns were left genuinely Unmatched needing a user round-trip — directions.md pre-resolved every case that would otherwise have been Low/Medium confidence.
- [x] Output written as both `.md` and `.html` for both files in `astrodb-build-artifacts/` (fresh filenames, nothing overwritten), including Lookup Table Checklist and Proposed Schema Additions sections.
- [x] Chat summary given with file paths to all four output files.
- [x] No skill problems worth logging in `gotchas.md`.

## astrodb-build-schema-generate (applied as direct schema.yaml edits, per user's explicit table-removal/field-addition decisions)

- [x] Removed 8 tables with no data in this dataset: `RadialVelocities`, `RotationalParameters`, `Morphology`, `Associations`, `AssociationList`, `CompanionList`, `CompanionRelationships`, `CompanionParameters`. Verified no dangling foreign-key references remain (`grep` for each removed table name in `schema.yaml` returns nothing).
- [x] Added 2 new nullable double columns to `SourceTypes`: `spectral_type_number`, `spectral_type_uncertainty` (per user's explicit instruction to route `SptNum`/`Spt_err` there).
- [x] `schema.yaml` validated against the Felis datamodel directly (`felis.datamodel.Schema.model_validate()`) — passes, 17 tables.
- [x] `database.toml`'s `lookup_tables` list updated to drop `AssociationList`/`CompanionList` (caught as a gotcha — Felis validation alone didn't catch this since `database.toml` isn't part of the Felis schema).
- [x] Regime value corrected from the originally-drafted `"near-infrared"` to `"nir"` in `directions.md` and all schema-match/parse-table artifacts, after discovering the existing `RegimeList` lookup only has `"nir"`, not `"near-infrared"`.
- [x] No skill problems beyond the two logged in `gotchas.md` (database.toml lookup_tables list, and empty-array JSON files — see below).

## astrodb-build-create-db

- [x] Removed template-example data no longer consistent with the trimmed schema: `data/source/*.json` (6 template example objects), `data/reference/AssociationList.json`, `data/reference/CompanionList.json` — confirmed with the user before deleting.
- [x] Cleared stale template-placeholder content from `data/reference/Publications.json`, `SourceTypeList.json`, `ParameterList.json`, but kept the 4 real Publications entries (`Cohe03`, `Cutr03`, `Wrig10`, `Gaia23`) still referenced by the legitimate WISeREP-derived `Telescopes.json`/`Instruments.json`/`PhotometryFilters.json` lookup data.
- [x] Updated test suite to match the trimmed schema and now-empty `data/source/`: removed `tests/test_contents_morphology.py`; removed dead tests referencing deleted tables in `test_contents_kinematics.py`, `test_contents_parameters.py`, `test_contents.py`; updated hardcoded row-count expectations to 0 in `test_contents_sources.py`, `test_contents_positions.py`, `test_contents_kinematics.py`, `test_contents_parameters.py`; fixed table-count assertion in `test_contents.py` from 25 to 17.
- [x] Fixed stale `astrodb-template.sqlite` filename check in `tests/conftest.py` to `HONA26_BYW.sqlite`.
- [x] Full test suite run and passing: `13 passed in 0.56s` (using the `astrodb` conda environment, which has a working `astrodb_utils` install — the system `python3`'s editable install was missing `build_db_from_json` entirely; user pointed to the correct environment).
- [x] `HONA26_BYW.sqlite` confirmed created (221184 bytes) via `build_db_from_json()`.
- [x] Two gotchas logged in `gotchas.md`: (1) `database.toml` lookup_tables list not auto-updated on table removal, (2) empty-array JSON reference files cause a misleading `IntegrityError` via an `astrodbkit`/SQLAlchemy quirk rather than being treated as "no data."

## astrodb-build-schema-generate (follow-up: Positions removal)

- [x] Removed `Positions` table from `schema.yaml` — confirmed no dangling FK references (`grep` for "Positions" in schema.yaml returns nothing after removal).
- [x] Felis validation re-run: passes, 16 tables.
- [x] `tests/test_contents_positions.py` deleted; `test_contents.py` table-count assertion updated 17 → 16.
- [x] `ObjectCatalog-schema-match.md`/`.html` updated to remove the `Positions` mapping for RA/DEC.
- [x] Full test suite re-run: 11/11 passing.
- [x] `directions.md` updated with this decision plus a backlog of decisions from the prior step that hadn't been written back yet (LICENSE holder, conda environment, removed template data, empty-JSON gotcha).

## astrodb-build-schema-generate (follow-up: ProperMotions error columns removed, ModeledParameters.syntherr added) — 2026-09-08

- [x] Removed `pm_ra_error_upper`, `pm_ra_error_lower`, `pm_dec_error_upper`, `pm_dec_error_lower` from `ProperMotions` — no data source in this dataset populates asymmetric PM errors. Stripped the now-orphaned keys from all 200 already-saved `data/source/*.json` ProperMotions rows (they'd been written as explicit `null`s) so the rebuild wouldn't `CompileError` on unconsumed columns.
- [x] Added `ModeledParameters.syntherr` (double, nullable) — a uniform synthetic-color uncertainty shared across all 9 colors for a given source, per explicit user instruction to use a dedicated column rather than reuse `ModeledParameters.error`.
- [x] Felis validation re-run after each change: passes, 16 tables both times.
- [x] Full test suite re-run after each change: 11/11 passing.
- [x] `directions.md` updated with both decisions.
