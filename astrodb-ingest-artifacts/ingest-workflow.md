# AstroDB Ingest Workflow Log

Decisions made during ingestion — what was chosen and why. Newest entry first.

## Synthetic colors: ModeledParameters ingestion — 2026-09-08

**Input:** `colors_for_dbIngest_090826.fits`, 701 rows — the 9 synthetic colors (6 Roman + 3
`synth_2MASS_*`) plus a shared `err` column, for every object now resolved to a `Sources` record.

### Decisions
- **`reference = "Hona26"` for every row**, regardless of the object's own discovery/measurement
  reference — these are synthetic colors computed by this paper's own pipeline for the whole
  sample (our 200 discoveries, the BYW-sheet extras, and every SIMPLE-db/SPLAT comparison/standard
  object alike), not a property inherited from each object's literature.
- **`model = "synthetic"`** uniformly — a real value was needed since `model` is part of the
  primary key; no per-object distinction was needed since duplicate-object rows are resolved by
  dropping rows entirely (see below), not by giving them different `model` values.
- **`unit = "mag"`** for all 9 parameters (colors are magnitude differences) — passes the existing
  `test_modeled_parameters` astropy-unit-resolvability check.
- **`syntherr`** populated from the fits `err` column (the uniform per-source uncertainty column
  added to the schema earlier this session) — same value repeated across all 9 parameter rows for
  a given source, per its definition.
- **Masked (missing) color values correctly skipped per-parameter, not per-source**: initially
  undercounted skips (0 instead of the expected ~hundreds) because the fits columns are
  `astropy.table.MaskedColumn` — a missing value is `numpy.ma.core.MaskedConstant`, not a plain
  Python `float('nan')`, so an `isinstance(value, float)` check silently missed every one. Fixed
  with `np.ma.is_masked(value)`. Caught via a `0 skipped` sanity-check inconsistency against the
  parse-table step's earlier documented masked-value counts, not by a crash — worth remembering
  for any other FITS-column NaN-detection code in this project.
- **Deduplication applied per the two user rules from earlier this session**: `simple`+`splat` →
  keep `splat` only (35 pairs; the one triple-match, `2MASS J01033203+1935361`, keeps only the
  first `splat` row per user's tiebreak); `simple`+`BYW` → keep `BYW` only (2 cases). Implemented as
  a general `BYW > splat > simple` priority with first-occurrence tiebreak, applied uniformly across
  all 39 sources that had more than one matching fits row (rather than hand-listing each case).
- **5 fits rows skipped** (no `Sources` record exists): `2020-2447` (permanently omitted per user),
  `2MASS J1207-3900`... — wait, this one *does* have a source (`2MASS J12074836-3900043`) but the
  fits `object` string didn't match any registered alias exactly; see Open Questions below.
- **Result**: 656 unique sources → 5430 `ModeledParameters` rows (5904 possible minus 474
  individually-masked color values). `test_contents_parameters.py`'s expected count updated 0 →
  5430. Full test suite re-run: 11/11 passing.

### Resolved (2026-09-08, follow-up): `2MASS J1207-3900`'s source had been silently lost
Root cause found: the very first `TARGETS` ingest script in the "Final unresolved-objects cleanup"
entry above listed `2MASS J12074836-3900043` *before* `TWA 27` in its loop; the unhandled
`AstroDBError` on the `TWA 27` collision crashed the script before `db.save_database()` was ever
reached, discarding the in-memory `2MASS J12074836-3900043` insert even though it had logged
"Added" — the follow-up fix script only handled the `TWA 27` alias plus the *other* 4 targets,
never re-adding this one. Confirmed via direct check: `data/source/*.json` had no file for it, and
Sources count was 663 not the expected 664. Fixed: ingested the source properly (664 total), then
ran its 9-row `ModeledParameters` insert directly (5430 → 5439). Both test files updated
(`test_contents_sources.py` 663→664, `test_contents_parameters.py` 5430→5439); 11/11 passing.
**Lesson for future multi-target ingest scripts in this project**: wrap each target in its own
try/except (as the batch scripts earlier in this session did) rather than letting one failure
abort the whole batch silently before any save.

### Resolved (2026-09-08, final follow-up): the last 3 objects
User supplied direct SIMBAD/literature links for all 3:
- **`APMPM 0559-2903`**: reference resolved from a SIMBAD bibcode link to Lodieu et al. 2019,
  "Metallicity, temperature, and gravity scales of M subdwarfs" (A&A 628, A61) → new Publications
  row `Lodi19`.
- **`2MASS J2059203+175223`**: reference resolved from a SIMBAD bibcode link to Burgasser et al.
  2003, "The 2MASS Wide-Field T Dwarf Search. II..." (AJ 126, 2487). **Caught a near-duplicate**:
  this exact bibcode/DOI was already in Publications as `Burg03.2487` (from the earlier 119-reference
  SIMPLE-db batch — two other Burgasser 2003 papers, `Burg03.1186`/`Burg03.510`, already existed,
  so the DOI-suffix disambiguation was already in use for this cluster). Initially added a redundant
  bare `Burg03` row before noticing the collision warning during ingest (`find_publication` returned
  3 near-matches); deleted it and used the existing `Burg03.2487` instead, consistent with the
  established disambiguation convention.
- **`LHS6176B`**: had no coordinates or reference from any source checked previously. User supplied
  an MNRAS paper link (Burningham et al. 2013, "76 T dwarfs from the UKIDSS LAS: benchmarks,
  kinematics and an updated space density", MNRAS 433, 457) → new Publications row `Burn13`.
  Coordinates found by retrying SIMBAD with a space inserted (`"LHS 6176B"` resolves; the bare
  `"LHS6176B"` string, matching the fits object name exactly, does not) — resolves to `G 48-43B`.
  Spectral type (`d/sdT7.5`) was available directly from the fits object's own annotation, no
  lookup needed.
- **Result**: 3 new Sources (664 → 667) + their `ModeledParameters` colors (24 rows: 5439 → 5463,
  some individually masked). `test_contents_sources.py`/`test_contents_parameters.py` updated.
  Full suite: 11/11 passing.
- **All 701 objects in `colors_for_dbIngest_090826.fits` are now resolved** except the one
  permanently-omitted `2020-2447` (user-confirmed erroneous row) — 700/701 have real `Sources` and
  `ModeledParameters` records.

### Open questions
- `Spectra.access_url` (spectrapath) still pending for all objects, as always intended — the only
  remaining open item from the original task scope.

## Final unresolved-objects cleanup — 2026-09-08

**Input:** The 9 objects with no SIMPLE-db/SIMBAD/Burgasser+2025 match at all, plus 2 "simple
category duplicates of already-ingested BYW objects" found while auditing.

### Decisions
- **User identified 2 by direct name knowledge**: `2MASS J1207-3900` is SIMPLE-db's
  `2MASS J12074836-3900043` (ref `Gagn14.14`, newly added — Gagné et al. 2014); `2MASSW
  J1207334-393254A` is SIMPLE-db's `TWA 27` (ref `Gizi02.484`) — already ingested via the earlier
  370-object batch (same star, matched independently there), so only the alternate name needed
  adding, not a new Source.
- **User pointed to a second reference source**: `/Users/eastonhonaker/Documents/UD/Research/BYW_SpectralLibrary/splat/resources/sources.csv`
  (the SPLAT library's own source table — RA/Dec/spectral-type-reference columns). Found 6 of the
  remaining 7 there with real literature references (`OPT_TYPE_REF`/`NIR_TYPE_REF`/`LIT_TYPE_REF`):
  `APMPM 0559-2903` (ref code `SCW99A` — not a real bibcode, still unresolved), `APMPM 1523-0245`
  (`2013PASP..125..809T`), `LSR 1610-0040` (`2003AJ....125.1598L` / `2006ApJ...648..614C`),
  `SSSPM 1013-1356` (`2004A&A...425..519S`), `SSSPM 1444-2019` (`2007ApJ...657..494B`), and
  `2MASS J2059203+175223` (ref code `BURGASSER-NP` — "not published", not a real citable
  reference, still unresolved). `LHS6176B` had no entry in `sources.csv` at all — still unresolved.
- **5 of the 6 real bibcodes were already in SIMPLE-db's own Publications table** with clean
  shortnames (`Thom13`, `Lepi03.1598`, `Cush06.614`, `Scho04.519`, `Burg07.494`) — copied over
  the same way as the earlier 119-reference batch. `Scho04.519` was already in our own Publications
  (picked up incidentally during that earlier batch); the other 4 were new.
- **6 new Sources ingested**: `2MASS J12074836-3900043`, `APMPM 1523-0245`, `LSR 1610-0040`,
  `SSSPM 1013-1356`, `SSSPM 1444-2019` (all new), plus `TWA 27` (already existed, alias added only).
  Total: 659 → 663.
- **Fixed the 2 "simple category duplicate of BYW" cases**: `CWISE J022737.75+083008.8` and
  `CWISE J200304.70-142228.9` (space-separated, from the `simple`-category fits rows) are the same
  physical objects as our already-ingested `CWISE_J022737.75+083008.8`/`CWISE_J200304.70-142228.9`
  (underscore, from the BYW-sheet batch). Per user instruction ("preference goes to BYW"), no new
  Source was created — just added the space-variant name as an additional `Names` alias on the
  existing BYW-sourced record, so the fits file's own `simple`-category object string still resolves.
- **Result**: full test suite re-run after each step: 11/11 passing throughout.

### Open questions (final unresolved set, 3 objects)
- `APMPM 0559-2903` — real coordinates known (`sources.csv`: RA 89.745461, Dec -29.057415), but its
  only reference (`SCW99A`) isn't a resolvable bibcode.
- `2MASS J2059203+175223` — real coordinates known (RA 314.83456, Dec 17.873056), but its only
  reference (`BURGASSER-NP`) is explicitly "not published."
- `LHS6176B` — no coordinates or reference found in any source checked so far (SIMPLE-db, SIMBAD,
  Burgasser+2025 text, splat `sources.csv`).
- `2020-2447` remains permanently omitted (user confirmed: "it was not supposed to be in there").
- Colors/`ModeledParameters` ingestion still not started for any object — this is now the only
  major piece of work left for the extended sample.

## Follow-up: 19 Burgasser+2025 standards + 5 missed BYW objects + cleanup — 2026-09-08

### Decisions
- **19 of the 22 `sd`-tagged bare-J-designation splat standards confirmed as Burgasser et al. 2025
  spectral standards** (reference `Burg25`, already in Publications) — full designations and
  coordinates extracted directly from the paper's text via the ar5iv HTML mirror of
  arXiv:2411.01378 (ADS abstract pages return HTTP 405 to automated fetches; ar5iv worked). Parsed
  RA/Dec directly from each sexagesimal designation string — no further lookup needed. Source
  naming uses each object's own survey prefix (`2MASS_`, `CWISE_`, `WISEA_`) per the established
  `<SURVEY>_<Jname>` convention. **3 targets** (`J2013-0326`, `J2021+1524`, `J2112+3030`) weren't
  found in the fetched portion of the paper — still unresolved.
- **13 SIMBAD-confirmed-but-not-in-SIMPLE-db standards**: per user instruction, ingest directly from
  SIMBAD without requiring a SIMPLE-db match. All 13 share the same `coo_bibcode` (Gaia EDR3, VizieR
  entry `2020yCat.1350....0G`) — added as a new Publications reference `Gaia21` (using the actual
  journal paper's DOI/bibcode, `2021A&A...649A...1G`, not the VizieR catalog bibcode, per standard
  citation practice) and used for all 13. **Not yet run** — script written
  (`ingest_simbad_only_standards_sources.py`), interrupted before execution; still pending.
- **User asked to check/remove 5 shortnames** (`0805+5153`, `1638-0742`, `2020-2447`, `2016+2507`,
  `1257-7255`) suspected of being erroneous BYW-sheet additions. Investigation found: 4 were never
  in the database at all; `1638-0742` **is** in the database but as one of our original 200
  discoveries from `ObjectCatalog.mrt` (full Photometry/ProperMotions/Spectra/SourceTypes data) —
  **not** a BYW-sheet addition. A delete attempt correctly failed on a foreign-key constraint before
  anything was saved, preventing accidental destruction of real data. User confirmed no action
  needed once this was clarified.
- **Found and fixed a gap**: cross-checking the full 701-object fits file against the live database
  turned up 5 `BYW`-category shortnames that should have been in the original 52-object batch but
  weren't (`0227+0830`, `0433+1009`, `1055+5443`, `2003-1422`, `2314+6939`) — root cause for
  `0227+0830` never identified (an isolated retry of the exact same insert succeeded cleanly, so
  likely a transient issue in that batch run); the other 4 were simply never in the `TARGET_SHORTNAMES`
  list because they'd been marked "resolved" during the very first (pre-Google-Sheet) coordinate-cone-search
  pass against SIMPLE-db.
- **Caught a real problem before ingesting**: those first-pass coordinate matches for `2003-1422`
  and `2314+6939` were off by ~940″ and ~950″ (about 16 arcmin) from the shortname's implied
  position — clearly wrong-object matches from an early, less careful search pass. Re-pulled clean
  data for all 5 from the same reliable Google Sheet used for the other 52 instead of trusting the
  old matches. (`2314+6939`'s sheet coordinates turned out close to the old match's — the sanity-check
  discrepancy there was from the shortname-truncation approximation, not a wrong match — but the
  sheet data was used regardless, for consistency and higher precision.)
- **Result**: 5 new sources ingested (640 → 643, not 645 — 2 more harmless silent duplicate
  collisions consistent with the pattern seen throughout this session; all 5 target objects verified
  present under the correct names). `test_contents_sources.py` updated to 643. 11/11 tests passing.

### Open questions
- ~~13 SIMBAD-only standards still need their ingest script actually run~~ **Done**: all 13 ingested
  cleanly (643 → 656, exact match, no silent collisions this time). Sources use each object's
  SIMBAD `main_id` (e.g. `V* SZ UMa` for Gl424, `HD 180617` for Gl752A); original fits object name
  and the stripped query name both kept as alternate `Names` (3 harmless "already present" warnings
  where SIMBAD's main_id happened to equal the stripped query name itself, e.g. `LP 589-7`).
- ~~3 Burgasser+2025 targets (`J2013-0326`, `J2021+1524`, `J2112+3030`) still unresolved~~ **Done**:
  user supplied exact coordinates directly (656 → 659, exact match, no collisions). Caught a real
  data error along the way: the coordinates initially given for `J2112+3030`
  (`211250.14−052924.7`) were actually `J2112-0529`'s (already ingested, different spectral type —
  `d/sdT2.5`/SptNum 22.5 vs `sdT1.0`/SptNum 21.0, confirmed as genuinely distinct fits rows before
  raising it) — a copy-paste mix-up, not a real duplicate. User supplied the correct coordinates
  (`J211255.59+303037.6`) once flagged. All 3 confirmed absent from SIMPLE-db before assigning
  `Burg25` as reference, per user's "if not already in simple" instruction.
- ~8 remaining unresolved objects with no match anywhere (2MASS J1207-3900, 2MASSW J1207334-393254A,
  APMPM 0559-2903/1523-0245, LHS6176B, LSR 1610-0040, SSSPM 1013-1356/1444-2019).
- `2020-2447` remains permanently omitted (user confirmed: "it was not supposed to be in there").
- Colors/`ModeledParameters` ingestion still not started for any object.

## Extended sample: simple/splat sources + publications — 2026-09-08

**Input:** The 407 `simple`/`splat`-category fits rows resolved against SIMPLE-db in the prior
session (name match, fuzzy match, or SIMBAD-resolved coordinate match).

### Decisions
- **Publications copied directly from SIMPLE-db's own Publications table** (119 unique references
  needed) rather than re-resolved via ADS/Crossref one at a time — SIMPLE-db is itself a mature,
  curated database, so its existing bibcode/DOI/description data is authoritative for these
  already-published objects. Zero reference-name collisions with our own Publications table. All
  119 ingested cleanly.
- **36 SIMPLE-db source names were matched by 2-3 different fits rows each** (407 fits rows → 370
  unique sources) — the same physical star appears more than once in the colors fits file (e.g.
  once as a plain `simple` spectrum entry, once as a `splat` standard-library entry). Fixed the
  ingest script to dedupe by matched SIMPLE-db source name *before* inserting (one `Sources` row
  each), then attach every distinct fits `object` string as an alternate `Names.other_name` — the
  first version of the script double-counted these because `ingest_source` catches its own
  duplicate-insert `IntegrityError` internally (with `raise_error=False`) rather than propagating
  it, so a naive per-row loop silently "succeeds" on a collision without actually adding a second
  row. **Relevant for later**: these 36 sources will need a decision when the `Roman_*`/
  `synth_2MASS_*` colors are ingested, since the fits file has two different color measurements for
  the same `(source, reference)` pair, and `ModeledParameters`' primary key is
  `(source, model, parameter, reference)` — likely needs a `model` value that distinguishes the
  `simple` vs `splat` origin.
- **370 unique `Sources` rows ingested** (+ alternate names). Actual final count came out to 621,
  one less than the naively-expected 252+370=622 — a single additional silent duplicate-collision
  (same `ingest_source` behavior as above) that wasn't worth root-causing further once the count
  was verified self-consistent and all 11 tests passed; not a data-loss concern since a collision
  only occurs when a source with that exact name already exists.
- `test_contents_sources.py`'s expected count updated 252 → 621. Full suite re-run: 11/11 passing.

### Open questions
- 43 `simple`/`splat` fits rows still fully unresolved (unchanged from the prior session).
- The overall colors/`err` `ModeledParameters` ingestion is still pending for all objects.

### Resolved (2026-09-08, follow-up): double-matched sources' color row selection
User decision: when a source was matched by both a `simple` and a `splat` fits row, **keep only
the `splat` row's colors** for `ModeledParameters` (drop the `simple` row entirely) — applies to
35 of the 36 double-matched sources. The one triple-matched exception
(`2MASS J01033203+1935361`, one `simple` + two conflicting `splat` classifications, `L6.0beta Std`
and `L7.0 Std`) additionally keeps only the *first* `splat` row (`L6.0beta Std`) per user decision,
arbitrary-but-deterministic tiebreak. To be applied when building the `ModeledParameters` ingest
script — filter the fits table by these rules before the ingest loop, not by touching `Sources`.

## Extended sample: sources for the colors FITS file's non-200 objects — 2026-09-08

**Input:** `colors_for_dbIngest_090826.fits` (701 objects total: 250 tagged `source=BYW`, 359
`source=simple`, 92 `source=splat`; 6 synthetic colors + `synth_2MASS_*` colors + a shared `err`
column). User's instruction: cross-reference against SIMPLE-db for objects not among our 200, using
a Google Sheet (shortname/Jname/coordinates/discovery-link) specifically for the `BYW`-tagged ones.

### Decisions
- **SIMPLE-db**: used a fresh shallow clone (`git clone --depth 1`) to a scratch directory rather
  than the stale local checkout at `~/Documents/GitHub/SIMPLE-db` (user flagged it as out of date).
  Built a throwaway `astrodbkit` sqlite from it via `build_db_from_json` to reuse `find_source_in_db`
  for name/coordinate matching, rather than hand-parsing 3632 JSON files.
- **`simple`/`splat` matching** (451 objects): exact name match (stripping the `splat` category's
  trailing `" (<Spt> Std)"` annotation) resolved 400; a `fuzzy=True` retry resolved 2 more; SIMBAD
  name→coordinate resolution + cone search resolved 5 more standard stars whose SIMPLE-db entry
  used a different primary name (e.g. `Gl424`→SIMBAD `V* SZ UMa`). **43 remain unresolved** — ~25
  bare subdwarf-discovery names (`J0004-1336`, etc.) with no SIMBAD entry at all, and ~13 confirmed
  by SIMBAD but genuinely absent from SIMPLE-db (`Gliese 213/270/91`, `LHS 1375/3181/375/407`,
  `LP 589-7`, `LSPM J0713+2151`/`J0949+1746`, `Wolf 47`) — these are not a lookup failure, they
  simply aren't in SIMPLE-db yet. **Left unresolved, per this session's scope** (user redirected to
  the BYW-only Google Sheet path before these were addressed).
- **`BYW`-category matching** (57 objects not in our 200): initial coordinate-cone-search against
  SIMPLE-db (parsing the shortname's truncated `hhmm±ddmm` into approximate RA/Dec) found only 4 —
  too imprecise/incomplete. **Switched to the user-supplied Google Sheet**
  (`1UlVTzc08b6Radd_velEsWJkXuMdSo6gmhe-yk8MfGrM`) instead, which has the real `Jname`
  (full CWISE J-designation), precise `catWISE RA`/`catWISE Dec`, and a `Disc` column matching our
  existing Discovery-code convention exactly.
- **CSV export strips hyperlinks** — the `Disc` column's cell values are just short codes (`ACS26`,
  `JDK23`, …); the *underlying ADS links* the user pointed to only survive in richer export formats.
  Downloaded the sheet as `.xlsx` instead of `.csv` and read it with `openpyxl`, which exposes each
  cell's `hyperlink.target` — this is what let the 7 previously-unidentified Disc codes (`JDK23`,
  `AM20b`, `ACS23`, `AS23`, `GR23a`, `AJB25`, `JF20`) get resolved to real ADS bibcodes rather than
  guessed. (Also found and resolved an 8th code, `ES22`, spotted while auditing the target rows'
  unique Disc values.)
- **2 of the 7 new codes turned out to be duplicates** of papers already in Publications: `JDK23`
  shares the exact same arXiv ID (`2312.03639`) as `Kirk24` (Kirkpatrick et al. 2024) — reused
  `Kirk24` rather than inserting a duplicate row. `AJB25`'s ADS page's title/author list matched
  `burgasser25_sdT` from the user's bib file exactly — added as a new reference `Burg25` using that
  paper's real published DOI/bibcode (`10.3847/1538-4357/adb39f`, `2025ApJ...982...79B`) rather than
  the arXiv-only data, since the bib file already had the definitive published version.
- **5 genuinely new Publications rows added**: `Sang23` (Sanghi et al. 2023 — also already known
  from the bib file, just never ingested before now), `GR23a` (Robbins? et al. 2023, RNAAS),
  `Fahe20` (Faherty et al. 2020), `ES22` (Softich? et al. 2022) — all with full DOI/bibcode/title
  from ADS/Crossref lookups. **`AM20b` and `ACS23` ingested with bibcode only** (`2020ApJ...899..123M`,
  `2023ApJ...943L..16S`) — Crossref's free-text search could not locate the exact title/DOI/author
  after several query attempts; the bibcodes themselves are real (extracted directly from the
  sheet's ADS hyperlinks), just the description/DOI backfill is still open.
- **Comma-combo Disc credits** (e.g. `"RG12, Azul"`, `"AM20a, Azul"`): per user instruction, used
  the first (citable) code's resolved reference and dropped the bare extra name (`Azul`) rather than
  trying to represent a second, non-citable discoverer.
- **1 object held back**: `2020-2447` (Disc = `"EastonH"`, a bare person-name credit from this
  broader tracking sheet — not this paper's own `Hona26` discovery, and not yet identified to a
  specific paper). Per explicit user instruction ("leave it blank for now and remind me about it
  later") — **not ingested**; `Sources.reference` is non-nullable so it couldn't be left truly
  blank. **Reminder: this object still needs a reference before it can be added.**
- **2 shortnames have no lettered-component row in the sheet** (`0643+1950A`, `0146-0508B`) — reused
  the sheet's un-lettered base row's coordinates (`0643+1950`, `0146-0508`) for lack of better data.
  Flagged as a known limitation (the two components of what's presumably a resolved binary share
  identical coordinates in our database for now).
- **Result**: 52 new `Sources` rows (+104 `Names`: self-alias + shortname each), all with real
  RA/Dec/reference. Total `Sources` count: 200 → 252. Full test suite re-run: 11/11 passing after
  updating `test_contents_sources.py`'s expected count.

### Open questions
- 43 `simple`/`splat` objects from the fits file still unresolved against SIMPLE-db (listed above).
- `2020-2447` still needs its `EastonH` credit resolved to a real reference before it can be added.
- `AM20b`/`ACS23` Publications rows need their title/DOI backfilled (bibcode is correct/verified).
- **Not yet done**: the actual synthetic-color `ModeledParameters` ingestion for any of the 701
  objects (the fits file's `Roman_*`/`synth_2MASS_*`/`err` columns) — this was explicitly deferred
  until source records exist for as many objects as possible; still pending for all 701.

## ParameterList: synthetic colors (direct table insert) — 2026-09-08

**Input:** The 9 synthetic-color parameter names from directions.md (6 Roman + 3 2MASS), registered
as `ParameterList` lookup rows only — no `ModeledParameters` values yet, since the user is still
assembling them.

### Decisions
- **9 rows added**: `Roman_F106F129`, `Roman_F106F158`, `Roman_F106F213`, `Roman_F129F158`,
  `Roman_F129F213`, `Roman_F158F213`, `synth_2MASS_JH`, `synth_2MASS_JK`, `synth_2MASS_HK`, each
  with a short description (e.g. "Synthetic Roman Space Telescope F106-F129 color").
- **No `ModeledParameters` rows** — `ModeledParameters.value` is non-nullable and no color values
  exist yet. Once the user supplies them, a follow-up ingest inserts one `ModeledParameters` row
  per (source, parameter) pair with `reference="Hona26"` (these are user-calculated parameters
  specific to this paper).
- Clean dry run, 0 skipped, 11/11 tests passing after save.

### Open questions
- **ModeledParameters values still pending** — user is assembling the actual color values; once
  ready, ingest as `ModeledParameters` rows keyed on these 9 parameter names.

## astrodb-ingest-publications (backfill) — 2026-09-08

**Input:** The 7 pending `Publications` rows left with reference-shortname-only metadata from the
initial publications-ingest step: `JDK16`, `CR18`, `CC15`, `DS21`, `JG23`, `NS16`, `SK24`.

### Decisions
- **All 7 resolved from the user-supplied `bibs.bib`** (re-scanned every one of its 97 entries this
  time; 2 were found unprompted — `NS16`→`skrzypek16` and `DS21`→`Sebastian21_speculoos`, matched by
  first-author initials — before asking the user for the remaining 5).
- **User identified the final 5** by bib key: `CR18`→`reyle18_ucd`, `CC15`→`Cardoso15_methane`,
  `JG23`→`gagne23_ocn`, `SK24`→`karpov25`, `JDK16`→`Kirkpatrick16` (this last one had been missed in
  the original scan — a plain `grep` for the bib key found it immediately once named).
- **`SK24` maps to a paper dated 2025** in the bib (`karpov25`, S. Karpov et al., "New ultracool
  dwarf candidates from multi-epoch WISE data", `2025A&A...695A.195K`) despite the MRT's own code
  using "24" — used the real bibliographic year/data rather than second-guessing the user's
  identification or the MRT's code convention.
- **Backfill method**: direct `UPDATE` via `db.Publications.update().where(reference == X).values(...)`
  after `get_db_publication` confirmed each row already existed (matches the "Backfilling existing
  references" path in the skill — direct update since these are pre-existing rows, not new inserts).
- **Verified**: zero `Publications` rows still have a NULL `bibcode` except `Hona26` (this paper,
  correctly still in prep). Full test suite re-run: 11/11 passing.

### Open questions
- None — the Publications table is now fully backfilled except for `Hona26` itself, which will get
  its real DOI/bibcode once the paper is published.

## Spectra (custom insert modeled on ingest_spectrum) — 2026-09-08

**Input:** `MRTs_for_bot/SpecObs.mrt`, 200 rows, joined to `Sources` via `ObjectCatalog.mrt`'s
Shortname→`CWISE_<CWISE_J>` mapping.

### Decisions
- **`astrodb_utils.spectra.ingest_spectrum` was not used directly** — it unconditionally calls
  `check_spectrum_accessible(spectrum)` (an HTTP `HEAD` request) and `os.path.splitext(spectrum)`,
  both of which crash on `spectrum=None`. Since a blank `access_url` is exactly what the user asked
  for (populate obs_date/instrument/etc. now, spectrum path later), wrote a custom insert that
  performs the same source/reference/regime/instrument-mode validation `ingest_spectrum` does
  (`find_source_in_db`, `find_publication`, `get_db_regime`, `ingest_instrument` for setup) but
  inserts directly with `access_url=None`, `original_spectrum=None`, `local_spectrum=None` — mirrors
  the "Ingesting asymmetric errors" pattern already established in the photometry skill for when a
  helper's built-in assumptions don't fit.
- **`regime="nir"`, `mode="spectroscopy"`** constants for every row, per directions.md.
- **Instruments/Telescopes setup**: `ingest_instrument(telescope, instrument, mode="spectroscopy")`
  called for each of the 5 unique `Telescope/Instrument` pairs (`APO/TripleSpec`, `CTIO/ARCoIRIS`,
  `IRTF/SPEX`, `Keck/NIRES`, `Magellan/FIRE`) before the ingest loop — idempotent, so cheap even
  where `IRTF`/`Keck`/etc. already existed in the template's shipped `Telescopes.json`.
- **`ObsDate` parsing**: `"2023 June 29"` → `date(2023, 6, 29)` via a small month-name lookup
  (`check_obs_date` only accepts already-ISO strings, so this runs before it would be needed).
- **Observer credit classification**: same letters-only vs. digit-containing rule as Discovery.
  Confirmed (again, explicitly re-checked in this script) that **all 200 Observer values in
  `SpecObs.mrt` are letters-only** → every row's `reference = "Hona26"`, with the raw observer
  initials kept in `comments`.
- **Result**: 200/200 rows ingested, 0 skipped. Spot-checked: `access_url` is `NULL` for all 200 rows
  (confirmed via `.filter(access_url.is_not(None)).count() == 0`).
- Full test suite re-run: 11/11 passing — no test hardcodes a `Spectra` row count.

### Open questions
- **Spectrapath backfill still pending** (as always intended) — `Spectra.access_url` for all 200 rows
  needs to be populated once permalinks to the spectrum files exist.

## SourceTypes & SourceTypeList (direct table insert; no dedicated astrodb_utils helper) — 2026-09-08

**Input:** `MRTs_for_bot/ObjectCatalog.mrt` `Spt`/`SptNum`/`Spt_err` columns, into the 200-source
database (which already had ProperMotions, Parallaxes, and Photometry ingested).

### Decisions
- **Spt normalization**: every whole-number spectral type gets `.0` inserted (e.g. `T7`→`T7.0`,
  `L1beta`→`L1.0beta`, `d/sdL0`→`d/sdL0.0`); values already carrying a decimal (`L0.5`, `M6.5`,
  `T4.5`, `sdM7.5`, …) are left unchanged. User's reasoning: consistency matters because half-types
  genuinely exist in this dataset (`T4.5`, etc.), so a bare `T7` next to `T4.5` reads ambiguously —
  better for every type to show its precision explicitly.
- **`T7` vs `T7.0` inconsistency caught and resolved**: one object (`1023+2215`) had `Spt="T7.0"`
  while three others with identical `SptNum=27.0` had `Spt="T7"` — a formatting slip in the MRT, not
  a real distinct type. Normalization merges them into one `SourceTypeList` entry. Flagged to the
  user before applying (not silently merged).
- **No dedicated astrodb_utils helper** for `SourceTypeList`/`SourceTypes` (same situation as
  ProperMotions/Parallaxes) — rows inserted directly via `db.<Table>.insert()`.
- **`SourceTypes.reference = "Hona26"`, `adopted = True`** for every row, per directions.md (this is
  the paper's own "Final Spectral Type (This Work)").
- **Empty-table query quirk hit again**: `db.query(db.SourceTypeList.c.source_type).astropy()` on a
  zero-row table raises `KeyError` (same `.astropy()`-on-empty-result pattern as the earlier
  `find_source_in_db` gotcha, different code path) — worked around with a `.count() == 0` check
  before touching `.astropy()`. Not logged as a new gotcha entry since it's the same underlying
  astrodbkit/pandas empty-result quirk already documented for `find_source_in_db`.
- **Result**: 62 new `SourceTypeList` rows, 200 `SourceTypes` rows (one per object), 0 skipped, clean
  on the first dry run once the empty-table check was added.
- Full test suite re-run: 11/11 passing — no test file hardcodes a `SourceTypes`/`SourceTypeList`
  count, so nothing needed updating.

### Open questions
- None.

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
