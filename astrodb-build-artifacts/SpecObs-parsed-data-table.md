# Column Information: SpecObs.mrt

**File:** `MRTs_for_bot/SpecObs.mrt`
**Format:** mrt
**Reader:** astropy
**Rows:** 200
**Columns:** 5

| Column | Description | Units | Type |
|--------|-------------|-------|------|
| Shortname | Object shortname identifier | — | str |
| Spt | Final spectral type | — | str |
| Instrument | Telescope/Instrument used | — | str |
| ObsDate | Observation date | — | str |
| Observer | Observer Credit | — | str |

## Notes

- All descriptions/units/types came directly from the MRT byte-by-byte header — none were inferred.
- No missing/masked values in any column — every one of the 200 rows is fully populated.
- 200 rows, one per source, matching `ObjectCatalog.mrt` 1:1 via `Shortname` (per the directions
  document).
- `Instrument` combines telescope and instrument as `Telescope/Instrument` (e.g. `IRTF/SPEX`,
  `Magellan/FIRE`); 5 unique values: `APO/TripleSpec`, `CTIO/ARCoIRIS`, `IRTF/SPEX`, `Keck/NIRES`,
  `Magellan/FIRE`. Splits into `Spectra.telescope` + `Spectra.instrument` on the `/` at ingestion.
  `Spectra.regime` is constant `"nir"` and `Spectra.mode` is constant `"spectroscopy"` for
  every row (all 5 instruments are NIR spectrographs), per the directions document.
- `ObsDate` is a free-text date (e.g. `"2023 June 29"`) — parsed to ISO format (`YYYY-MM-DD`) at
  ingestion.
- `Observer` values are credit codes, not publication references — same letters-only vs.
  contains-digits classification rule as `Discovery` in `ObjectCatalog.mrt` (see the directions
  document) resolves each row's actual `Spectra.reference`.
- `Spt` here duplicates the `Spt` value in `ObjectCatalog.mrt` for the same object — the
  `SourceTypes` table entry is built once from `ObjectCatalog.mrt`; this column is not
  re-ingested separately, just used as a cross-check.
