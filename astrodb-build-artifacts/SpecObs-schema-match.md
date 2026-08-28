# Schema Match: SpecObs.mrt

Mapping built directly from `astrodb-build-artifacts/directions.md`.

| Column | Description | Units | Type | DB Table | DB Field | Confidence | Notes |
|---|---|---|---|---|---|---|---|
| Shortname | Object shortname identifier | — | str | — | — | User-assigned | Join key to Sources via ObjectCatalog.mrt's Names.other_name; not a standalone Spectra column |
| Spt | Final spectral type | — | str | — | — | Ignored | Duplicates ObjectCatalog.mrt's Spt for the same object; SourceTypes row is built once from ObjectCatalog, not re-ingested here |
| Instrument | Telescope/Instrument used | — | str | Spectra | telescope, instrument | User-assigned | Split on `/`: telescope = part before `/`, instrument = part after |
| ObsDate | Observation date | — | str | Spectra | observation_date | High | Parse "2023 June 29" → ISO `2023-06-29` |
| Observer | Observer Credit | — | str | Spectra | reference (+ comments) | User-assigned | Same letters-only vs. digits classification as Discovery (directions.md) |
| (constant) | — | — | — | Spectra | regime | User-assigned | `"nir"` for every row |
| (constant) | — | — | — | Spectra | mode | User-assigned | `"spectroscopy"` for every row |
| (blank for now) | — | — | — | Spectra | access_url | User-assigned | Left NULL; future spectrapath permalink |

## Lookup Table Checklist

- **RegimeList**: `nir` exists in RegimeList — confirmed present
- **Telescopes**: `IRTF`, `Magellan`, `Keck`, `APO`, `CTIO`
- **Instruments**: `(SPEX, spectroscopy, IRTF)`, `(FIRE, spectroscopy, Magellan)`, `(NIRES, spectroscopy, Keck)`, `(TripleSpec, spectroscopy, APO)`, `(ARCoIRIS, spectroscopy, CTIO)`
- **Publications**: same set as ObjectCatalog.mrt's Discovery-code list, plus `Honaker2026` for letters-only Observer credits (very likely all 200 rows, per the user — "there probably aren't any" digit-suffixed Observer codes; confirm during ingest-publications)

No Proposed Schema Additions from this file — everything routes to existing (or already-agreed
schema-modified) fields.
