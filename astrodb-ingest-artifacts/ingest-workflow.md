# AstroDB Ingest Workflow Log

Decisions made during ingestion — what was chosen and why. Newest entry first.

## astrodb-ingest-photometry — 2026-08-28

**Input:** `MRTs_for_bot/ObjectCatalog.mrt` W1/W2 (CatWISE2020) and Y/J/H/K (survey-dependent) columns.

### Decisions
- **Y/J/H/K are not one filter system** — each row's `_source` column names the survey, and each
  survey uses a different instrument's filter curve: `2MASS`→`2MASS/2MASS`, `VHS`/`VIKING`/`VVV`/
  `VIRAC2`→`Paranal/VISTA`, `UHS`/`UKIDSS`(+`DR3`/`LAS`/`GCS`/`GPS` variants)→`UKIRT/WFCAM`,
  `PS1`→`PAN-STARRS/PS1` (Y only, lowercase `y`) — per CLAUDE.md's SVO facility-naming notes.
  14 filters set up total (all already present in the template's shipped `PhotometryFilters.json` —
  0 newly created).
- **Regime**: `RegimeList` has no `"mir"` entry (only `nir`, `optical`, `infrared`, etc.), so the
  skill's example `regime_from_wavelength` was adjusted to map WISE's mid-IR wavelengths to the
  existing `"infrared"` value instead of a non-existent `"mir"`.
- **`Telescope Paranal not found in Telescopes table`** — 299/1083 rows failed on the first dry run.
  Root cause: the template's own `PhotometryFilters.json` already ships `Paranal/VISTA.*` bands, but
  `Telescopes.json`/`Instruments.json` never had a matching `Paranal` row — a broken FK baked into
  the pristine template data, not something this project introduced. Fixed by calling
  `ingest_instrument(telescope, instrument, mode="Imaging")` unconditionally for every band before
  the "filter already exists, skip" check (idempotent, so safe even when unnecessary). Logged as a
  gotcha with a suggested fix for the upstream template.
- **No per-magnitude epoch** in the MRT — left unset for all 1083 rows, per the skill's guidance not
  to fabricate one.
- **VIRAC2 Publications reference** (`Smit25` — Smith et al. 2025) added before this step (flagged as
  an open item after the Publications-ingest step); `directions.md`'s reference map updated to close
  that open question.
- **Result**: 1083/1083 rows ingested on the clean dry run (400 W1/W2 + 683 Y/J/H/K present), 0
  skipped. Exactly matches 200×2 (W1,W2, always present) + 119+199+176+189 (Y/J/H/K non-masked
  counts from the parse-table step).
- Full test suite re-run: 11/11 passing (no hardcoded photometry-count assertions needed updating —
  `test_magnitudes` is a range sanity check, not a count).

### Open questions
- None.

## Proper motions & parallaxes (direct table insert; no dedicated astrodb_utils skill/helper) — 2026-08-28

**Input:** `MRTs_for_bot/ObjectCatalog.mrt` PM/Plx columns, into the 200-source database.

### Decisions
- **No dedicated skill or `astrodb_utils` helper exists** for `ProperMotions`/`Parallaxes` (checked:
  only `sources`, `photometry`, `publications`, `spectra`, `instruments` submodules have `ingest_*`
  helpers). Followed the same low-level pattern `ingest_publication`/`ingest_source` use internally
  (`db.engine.connect()` + `<Table>.insert().values(rows)`), confirmed `db.ProperMotions` and
  `db.Parallaxes` are accessible the same way `db.Publications` is.
- **ProperMotions**: all 200 rows ingested (every object has a PM measurement). `adopted=True` for
  every row (each source has exactly one PM measurement in this dataset, so it's trivially the
  adopted one).
- **Parallaxes**: only 64/200 rows ingested — exactly the rows where `Plx` is not masked in the MRT
  (136 objects have no parallax measurement). `adopted=True` for all 64.
- **`PM_source`/`Plx_source` → Publications.reference**: mapped via the same survey-code table as
  the Photometry step will use, extended with `JDK21`→`Kirk21` and `WB20`→`Best20` (same papers as
  the Discovery-code versions). The `" (Adam)"` credit suffix (e.g. `"VHS (Adam)"`) is stripped
  before lookup but the **raw original string is kept in `comments`** for every row — including the
  two-survey combos (`"VIKING+UKIDSS LAS (Adam)"`, `"VIKING+VHS (Adam)"`), where the *first*-named
  survey's reference was used since a row can only carry one reference, and the full combo string in
  `comments` preserves the original provenance.
- **Result**: 200 ProperMotions rows, 64 Parallaxes rows, 0 skipped, all resolved on the first dry
  run — no new gotchas hit this time (the `save_database("data/")` fix from earlier was already
  known and applied directly).
- **Tests updated**: `test_contents_kinematics.py`'s `n_proper_motions` (0→200) and `n_parallaxes`
  (0→64). Full suite re-run: 11/11 passing.

### Open questions
- None.

## astrodb-ingest-sources — 2026-08-28

**Input:** `MRTs_for_bot/ObjectCatalog.mrt`, 200 rows, into the fresh (empty) `HONA26_BYW` database.

### Decisions
- **Source name**: `"CWISE_" + CWISE_J` per directions.md, e.g. `CWISE_J000016.28-461456.4`.
  `Shortname` added as an alternate `Names.other_name` (e.g. `0000-4614`) via a direct
  `ingest_name` call after `ingest_source` (which already adds the source's own name as a
  self-referential alias — a quirk of the API, not something this script controls).
- **No SESAME/SIMBAD validation** (skipping the skill's default Step 1.5): per directions.md,
  these are brand-new CatWISE discoveries identified deterministically by `CWISE_J`, not existing
  catalog cross-matches, and RA/Dec are already provided directly from the MRT. `use_simbad=False`.
- **`epoch_year = 2015.4`** for every source (CatWISE2020 reference epoch), confirmed with the
  user. `equinox` left unset (coordinates are already ICRS, per the schema field's own
  description: "Not needed if using ICRS coordinates").
- **Discovery reference classification**: implemented directly from the Publications reference
  map in `directions.md` — a dict of the 16 digit-suffixed Discovery codes to their resolved
  `Publications.reference` (including the 7 placeholder-metadata rows, which already exist and
  work fine as FK targets even without bibcode/doi). Any Discovery value not in that dict and
  containing no digit is classified letters-only → `Hona26`, with the raw credit string kept in
  `Sources.comments`.
- **`search_db=False`**: `find_source_in_db`'s spatial-search fallback crashes on a completely
  empty `Sources` table (see `gotchas.md`). Since this was the very first ingest into a fresh
  table, there was nothing to dedupe against, so skipping the search was correct and safe — not
  a workaround that trades away real duplicate protection.
- **Result**: 200/200 rows ingested, 0 skipped, 0 failed. `Sources` has 200 rows, `Names` has 400
  (2 per source: self-alias + shortname). Reference distribution spot-checked: `Hona26` (141),
  `CR18` (14), `Kirk24` (16), `Kirk21` (5), `Roth24` (5), `SK24` (3), `Schn17` (4), and the rest
  singles/doubles — sums to 200.
- **Test suite updated**: `tests/test_contents_sources.py`'s `test_sources` expected count changed
  from 0 (pre-ingestion placeholder) to 200. Full suite re-run: 11/11 passing.
- Two gotchas logged in `gotchas.md`: the `save_database()` missing-argument issue (also affects
  this skill's template, not just publications) and the empty-table spatial-search crash.

### Open questions
- None — all 200 sources ingested cleanly on the first dry run once `search_db=False` was applied.

## astrodb-ingest-publications — 2026-08-28

**Input:** Publications needed for `ObjectCatalog.mrt`/`SpecObs.mrt` ingestion, per the
letters-only vs. digit-suffixed classification rule in `astrodb-build-artifacts/directions.md`:
13 survey/instrument reference papers, 9 digit-suffixed Discovery/Observer codes resolvable to
real papers, 7 digit-suffixed codes not yet identified, and the paper itself (Honaker et al. 2026).

### Decisions
- **No ADS token configured** — all ingestion used `ignore_ads=True` with hand-verified
  DOI/bibcode passed directly (still stored even under `ignore_ads=True`, confirmed by reading
  `ingest_publication`'s source).
- **Primary source for resolution: user-supplied `bibs.bib`** (`/Users/eastonhonaker/Downloads/bibs.bib`).
  Before the user provided this, a few surveys were spot-checked against Crossref; all matched
  the bib file exactly once it was supplied, so Crossref lookups were dropped in favor of the
  bib file for everything else.
- **19 references resolved and ingested** (survey/instrument papers + 9 digit-discovery codes):
  `Skru06` (2MASS), `Maro21` (CatWISE2020), `McMa13` (VHS), `Dye_18` (UHS), `Edge13` (VIKING),
  `Lawr07` (UKIDSS), `Minn10` (VVV), `Meis23` (unTimely), `Nide21` (NSC), `Cham16` (PS1), `Best20`,
  `Kirk21`; and `Schn16`=ACS16, `Schn17`=ACS17, `Schn26`=ACS26, `Meis20`=AM20a, `Roth24`=AR24,
  `Kirk24`=JDK24, `Grif12`=RG12 (JDK21/WB20 reuse `Kirk21`/`Best20` directly, since the MRT's own
  Discovery codes already match those two shortnames).
- **`Hona26`** (this paper) ingested with `doi=None`, `bibcode=None`, description = the MRT title —
  in prep, no DOI/bibcode exists yet. Used as the fallback reference for every letters-only
  Discovery/Observer credit and as the `SourceTypes` reference.
- **7 codes ingested with placeholder metadata, per explicit user instruction** ("ingest for now
  w/o descriptions, I'll modify later"): `JDK16`, `CR18`, `CC15`, `DS21`, `JG23`, `NS16`, `SK24`.
  Each was ingested as `reference=<code>` (the MRT code itself, consistent with how
  `WB20`/`JDK21`/`Best20`/`Kirk21` already coincide with real shortnames), with no
  bibcode/doi/description. **These rows exist only to unblock `Sources`/`Spectra` ingestion and
  must be backfilled** — see Open Questions.
- **Deduplication**: `find_publication` called before every insert; nothing was already present,
  so all 26 references (19 + 7, `Hona26` counted separately below) were new inserts, 0 skipped, 0
  failed, across two scripts:
  - `astrodb-ingest-artifacts/ingest_survey_and_discovery_publications.py` (19 resolved refs + `Hona26` = 20)
  - `astrodb-ingest-artifacts/ingest_pending_discovery_publications.py` (7 pending refs)
- **`save_database()` signature mismatch found and fixed**: the skill's template script calls
  `db.save_database()` with no arguments, but the installed `astrodbkit` requires a positional
  `directory` argument. Fixed to `db.save_database("data/")` in both scripts. Not logged as a
  skill gotcha since it's a version-specific `astrodbkit` API detail, not a skill-instruction
  error — but worth noting for future ingest scripts in this repo.
- Full test suite re-run after each save: 11/11 passing. `Publications` now has 31 rows.

### Open questions
- **Backfill needed** for `JDK16`, `CR18`, `CC15`, `DS21`, `JG23`, `NS16`, `SK24` — the user will
  supply author+year/DOI/bibcode for these later; use the backfill path in
  `astrodb-ingest-publications` (`references/ingest_publication_api.md` → "Backfilling existing
  references") since these rows already exist (direct `UPDATE`-equivalent via
  `ingest_publication` + check `get_db_publication` first, then `save_database("data/")`).
- If any of the 7 turn out to *not* be real citable papers after all, reclassify that row's
  Discovery/Observer occurrences as letters-only → `Hona26`, and remove the placeholder
  `Publications` row.
