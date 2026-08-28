# AstroDB Gotchas

Problems hit while running the AstroDB skills, and suggested fixes to the skills themselves.
Entries marked **gotcha** are worth reporting at
https://github.com/astrodbtoolkit/astrodb-bot/issues/new.
Each skill appends its own entries; do not edit existing ones.

## `database.toml` `lookup_tables` list not updated when a lookup table is removed from schema.yaml — astrodb-build-schema-generate/edit step, 2026-08-28

**Kind:** gotcha
**Where:** No skill currently instructs checking `database.toml`'s `lookup_tables` array when a table is removed from `schema.yaml`. The astrodb-build-schema-generate skill (and the general "modify schema.yaml" workflow) only mentions Felis YAML edits.
**What happened:** After removing `AssociationList` and `CompanionList` from `schema.yaml` (dataset had no data for those tables), `database.toml` still listed them under `lookup_tables`. This wasn't caught by Felis validation (`Schema.model_validate()` passed fine) since `database.toml` isn't part of the Felis schema — it's a separate astrodb_utils config file. It would have surfaced later as a confusing error when `build_db_from_json()` tried to load a nonexistent table.
**Workaround:** Manually grepped `database.toml` for the removed table names and edited the `lookup_tables` list by hand.
**Suggested change:** Any skill instructions covering schema.yaml table removal/renaming should add a step: "grep `database.toml`'s `lookup_tables` array for the removed/renamed table name and update it to match."

## Empty JSON array (`[]`) as a lookup-table reference file causes a silent-looking but confusing IntegrityError — data/reference/*.json convention, 2026-08-28

**Kind:** gotcha
**Where:** `astrodbkit.astrodb.Database.load_table()` (in the `astrodbkit` package, not this repo) does `conn.execute(self.metadata.tables[table].insert().values(data))` where `data` comes straight from `json.load()`. If the JSON file's top-level array is empty (`[]`), SQLAlchemy's `insert().values([])` is interpreted as "insert one row using column defaults" (a known SQLAlchemy quirk: an empty list to a multi-row `.values()` isn't a no-op), not "insert nothing."
**What happened:** After emptying `Publications.json`, `SourceTypeList.json`, and `ParameterList.json` to `[]` (clearing stale template-example placeholder rows before real data existed), `build_db_from_json()` failed with `sqlite3.IntegrityError: NOT NULL constraint failed: Publications.reference` — a single default-valued row was attempted, which violated the non-nullable `reference` column. The error message gives no hint that the root cause was an empty-array JSON file rather than a real data problem.
**Workaround:** Deleted the three now-empty JSON files entirely instead of leaving them as `[]` — `load_table()`'s existing `if os.path.exists(filename):` guard cleanly skips a missing file (with an optional verbose "not found" message), which is the actual correct way to represent "no data yet" for a reference table.
**Suggested change:** Either (a) `astrodbkit.astrodb.Database.load_table()` should special-case `if not data: return` before calling `insert().values(data)`, or (b) any astrodb-bot skill/reference doc describing the `data/reference/*.json` convention should explicitly say "represent an empty table by omitting the file, not by writing `[]`" so users don't hit this SQLAlchemy quirk.

## `db.save_database()` requires a positional `directory` argument not shown in the skill's template — astrodb-ingest-publications, 2026-08-28

**Kind:** gotcha
**Where:** `astrodb-ingest-publications` skill's `references/ingest_publication_api.md`, "Saving" section, and `scripts/ingest_publication.py` template — both call `db.save_database()` with no arguments.
**What happened:** Running the generated script with `SAVE_DB = True` raised `TypeError: Database.save_database() missing 1 required positional argument: 'directory'`. The installed `astrodbkit` version requires `save_database(directory, clear_first=True, reference_directory="reference", source_directory="source")`.
**Workaround:** Called `db.save_database("data/")` (matching `database.toml`'s `data_path`) in both ingest scripts.
**Suggested change:** Update `references/ingest_publication_api.md` and `scripts/ingest_publication.py` (and any other ingest skill's template making the same call — `astrodb-ingest-sources`, `astrodb-ingest-photometry` should be checked too) to show `db.save_database("data/")` or explicitly note the `directory` argument is required and should match `database.toml`'s `data_path`.

## `find_source_in_db`'s spatial fallback search crashes on a completely empty `Sources` table — astrodb-ingest-sources, 2026-08-28

**Kind:** gotcha
**Where:** `astrodb_utils.sources.find_source_in_db` (via `ingest_source` with `search_db=True`), called from the `astrodb-ingest-sources` skill's generated script.
**What happened:** Ingesting the very first source into a brand-new, completely empty `Sources` table with `search_db=True` failed on every single row with `"None of [Index(['ra_deg', 'dec_deg'], dtype='str')] are in the [columns]"`. This comes from `find_source_in_db`'s coordinate-based `db.query_region(...)` fallback (reached because there's no name match yet), which appears to return a DataFrame with no columns at all when queried against a table with zero rows, so the subsequent `db_name_matches[ra_col_name]` access fails.
**Workaround:** Set `search_db=False` for this first bulk ingest into a fresh table — there is nothing to dedupe against yet, so skipping the search entirely is correct and cheap. This would need to be revisited (`search_db=True`) for any future incremental ingest into an already-populated `Sources` table.
**Suggested change:** `astrodb-ingest-sources`'s skill instructions could note this edge case explicitly: "if this is the first ingest into an empty database, prefer `search_db=False`, since `find_source_in_db`'s spatial-search fallback errors on a zero-row table rather than returning zero matches." Longer-term, the fix belongs in `astrodb_utils.sources.find_source_in_db` (guard the empty-table case before indexing into `db_name_matches`).

## Template's own `PhotometryFilters.json` ships `Paranal/VISTA.*` bands with no matching `Paranal` row in `Telescopes.json`/`Instruments.json` — astrodb-ingest-photometry, 2026-08-28

**Kind:** gotcha
**Where:** The astrodb-template-db template's shipped reference data: `data/reference/PhotometryFilters.json` (inherited as-is from the template, never edited by this project) already contains `Paranal/VISTA.Y`, `Paranal/VISTA.J`, `Paranal/VISTA.H`, `Paranal/VISTA.Ks` (and other pre-populated bands like `PAN-STARRS/PS1.y`, `UKIRT/WFCAM.*`, `UKIRT/UKIDSS.*`, `UKIRT/UFTI.*`), but `data/reference/Telescopes.json` has no `Paranal` row at all (only `VLT-UT1..4` for that facility) and `Instruments.json` has no matching `Paranal` instrument row either.
**What happened:** `astrodb-ingest-photometry`'s Step 4 pattern (skip `ingest_photometry_filter` if the band already exists in `PhotometryFilters`, since `ingest_photometry_filter` raises "already exists") means the Telescopes/Instruments setup that `ingest_photometry_filter` would normally do as a side effect never ran for these pre-shipped bands. `ingest_photometry(..., telescope="Paranal", ...)` then failed for every VHS/VIKING/VVV/VIRAC2 magnitude with `Telescope Paranal not found in Telescopes table.` — 299 rows skipped on the first dry run.
**Workaround:** Added an explicit `ingest_instrument(db, telescope=telescope, instrument=instrument, mode="Imaging", raise_error=False)` call for every band in `BAND_SETUP` *before* the "does the filter already exist" check, regardless of whether `PhotometryFilters` already has the band. `ingest_instrument` is idempotent, so this is cheap and safe to always run.
**Suggested change:** Either (a) fix the shipped `data/reference/Telescopes.json`/`Instruments.json` in the upstream `astrodb-template-db` template to include `Paranal`/`VISTA` (and audit for other pre-populated `PhotometryFilters` bands with the same gap), or (b) update `astrodb-ingest-photometry`'s Step 4 instructions to call `ingest_instrument` unconditionally for every band's `(telescope, instrument)` pair before the "band already exists, skip" check, rather than only relying on `ingest_photometry_filter`'s side effect (which is skipped precisely when the band already exists).
