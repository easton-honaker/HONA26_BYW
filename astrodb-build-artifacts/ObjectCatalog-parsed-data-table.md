# Column Information: ObjectCatalog.mrt

**File:** `MRTs_for_bot/ObjectCatalog.mrt`
**Format:** mrt
**Reader:** astropy
**Rows:** 200
**Columns:** 31

| Column | Description | Units | Type |
|--------|-------------|-------|------|
| Shortname | Object shortname identifier | — | str |
| CWISE_J | CatWISE2020 J Coordinate Designation | — | str |
| RA | CatWISE2020 RA | deg | float64 |
| DEC | CatWISE2020 DEC | deg | float64 |
| W1 | CatWISE2020 W1 magnitude | mag | float64 |
| W1_err | Uncertainty of CatWISE2020 magnitude | mag | float64 |
| W2 | CatWISE2020 W2 magnitude | mag | float64 |
| W2_err | Uncertainty of CatWISE2020 W2 magnitude | mag | float64 |
| Y | Y magnitude | mag | float64 |
| Y_err | Uncertainty of Y magnitude | mag | float64 |
| Y_source | Source of Y magnitude | — | str |
| J | J magnitude | mag | float64 |
| J_err | Uncertainty of J magnitude | mag | float64 |
| J_source | Source of J magnitude | — | str |
| H | H magnitude | mag | float64 |
| H_err | Uncertainty of H magnitude | mag | float64 |
| H_source | Source of H magnitude | — | str |
| K | K magnitude | mag | float64 |
| K_err | Uncertainty of K magnitude | mag | float64 |
| K_source | Source of K magnitude | — | str |
| PMRA | RA Proper Motion | mas/yr | float64 |
| PMRA_err | Uncertainty in RA Proper Motion | mas/yr | float64 |
| PMDE | DEC Proper Motion | mas/yr | float64 |
| PMDE_err | Uncertainty in DEC Proper Motion | mas/yr | float64 |
| PM_source | Source of Proper Motions | — | str |
| Plx | Parallax | mas | float64 |
| Plx_err | Uncertainty of Parallax | mas | float64 |
| Plx_source | Source of Parallax | — | str |
| Discovery | Discovery credit | — | str |
| Spt | Final Spectral Type (This Work) | — | str |
| Spt_err | Uncertainty of Final Spectral Type (This Work) | — | float64 |
| SptNum | Numerical Spectral Type | — | float64 |

## Notes

- All descriptions/units/types came directly from the MRT byte-by-byte header — none were inferred.
- Genuine missing data (masked, not sentinel fill values): `Y`/`Y_err`/`Y_source` missing for 81/200
  rows, `H`/`H_err`/`H_source` missing for 24/200, `K`/`K_err`/`K_source` missing for 11/200,
  `J`/`J_err`/`J_source` missing for 1/200, `Plx`/`Plx_err`/`Plx_source` missing for 136/200. No
  sentinel values (e.g. `999`, `-99.9`) were found — the MRT reader correctly represents missing
  photometry/parallax as masked values, not placeholder numbers.
- 200 rows, one per source, per the directions document. 5 shortnames carry an `A`/`B` suffix
  (`0011-0521B`, `0809+7417B`, `1810-0657A`, `1810-0657B`, `2053+3319B`) and are treated as
  independent sources at ingestion time, per the directions document.
- `Discovery` values are credit codes (not publication references) — see the directions document for
  the letters-only vs. contains-digits classification rule used to resolve each row's actual
  `Sources.reference`.
- `Spt`/`Spt_err`/`SptNum` are routed to the (schema-modified) `SourceTypes` table, not `Spectra` or
  `ModeledParameters` — see the directions document.
