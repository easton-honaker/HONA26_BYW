# Schema Match: ObjectCatalog.mrt

Mapping built directly from `astrodb-build-artifacts/directions.md` (the user resolved every
ambiguous case explicitly, so all mappings below are High confidence / User-assigned — none needed
a separate confirmation round).

| Column | Description | Units | Type | DB Table | DB Field | Confidence | Notes |
|---|---|---|---|---|---|---|---|
| Shortname | Object shortname identifier | — | str | Names | other_name | User-assigned | Alternate name; also the join key to SpecObs.mrt |
| CWISE_J | CatWISE2020 J Coordinate Designation | — | str | Sources | source | User-assigned | Built as `"CWISE_" + CWISE_J` (CWISE_J already starts with `J`) |
| RA | CatWISE2020 RA | deg | float64 | Sources | ra_deg | High | Positions table removed (redundant with Sources.ra_deg/dec_deg) |
| DEC | CatWISE2020 DEC | deg | float64 | Sources | dec_deg | High | Positions table removed (redundant with Sources.ra_deg/dec_deg) |
| W1 | CatWISE2020 W1 magnitude | mag | float64 | Photometry | magnitude | High | band=`WISE/WISE.W1` (SVO); reference=CatWISE2020 publication |
| W1_err | Uncertainty of CatWISE2020 magnitude | mag | float64 | Photometry | magnitude_error | High | paired with W1 row |
| W2 | CatWISE2020 W2 magnitude | mag | float64 | Photometry | magnitude | High | band=`WISE/WISE.W2` (SVO); reference=CatWISE2020 publication |
| W2_err | Uncertainty of CatWISE2020 W2 magnitude | mag | float64 | Photometry | magnitude_error | High | paired with W2 row |
| Y | Y magnitude | mag | float64 | Photometry | magnitude | Medium | band resolved per-row from Y_source (VHS/UHS/PS1/…); see Lookup Table Checklist |
| Y_err | Uncertainty of Y magnitude | mag | float64 | Photometry | magnitude_error | High | paired with Y row |
| Y_source | Source of Y magnitude | — | str | Photometry | reference (+ band selection) | User-assigned | Per directions.md: one Publications entry per survey code |
| J | J magnitude | mag | float64 | Photometry | magnitude | Medium | band resolved per-row from J_source (VHS/UHS/2MASS/…) |
| J_err | Uncertainty of J magnitude | mag | float64 | Photometry | magnitude_error | High | paired with J row |
| J_source | Source of J magnitude | — | str | Photometry | reference (+ band selection) | User-assigned | Per directions.md |
| H | H magnitude | mag | float64 | Photometry | magnitude | Medium | band resolved per-row from H_source |
| H_err | Uncertainty of H magnitude | mag | float64 | Photometry | magnitude_error | High | paired with H row |
| H_source | Source of H magnitude | — | str | Photometry | reference (+ band selection) | User-assigned | Per directions.md |
| K | K magnitude | mag | float64 | Photometry | magnitude | Medium | band resolved per-row from K_source |
| K_err | Uncertainty of K magnitude | mag | float64 | Photometry | magnitude_error | High | paired with K row |
| K_source | Source of K magnitude | — | str | Photometry | reference (+ band selection) | User-assigned | Per directions.md |
| PMRA | RA Proper Motion | mas/yr | float64 | ProperMotions | pm_ra | High | |
| PMRA_err | Uncertainty in RA Proper Motion | mas/yr | float64 | ProperMotions | pm_ra_error | High | |
| PMDE | DEC Proper Motion | mas/yr | float64 | ProperMotions | pm_dec | High | |
| PMDE_err | Uncertainty in DEC Proper Motion | mas/yr | float64 | ProperMotions | pm_dec_error | High | |
| PM_source | Source of Proper Motions | — | str | ProperMotions | reference | User-assigned | One Publications entry per survey code (GaiaDR3, NSC DR2, unTimely, CatWISE2020, Best20, …) |
| Plx | Parallax | mas | float64 | Parallaxes | parallax_mas | High | 136/200 rows have no parallax — skip Parallaxes row entirely for those sources |
| Plx_err | Uncertainty of Parallax | mas | float64 | Parallaxes | parallax_error | High | |
| Plx_source | Source of Parallax | — | str | Parallaxes | reference | User-assigned | Almost all GaiaDR3, some WB20 etc. |
| Discovery | Discovery credit | — | str | Sources | reference (+ comments) | User-assigned | Letters-only → Honaker et al. 2026 + initials in comments; contains digits → that code's own Publications entry (see directions.md) |
| Spt | Final Spectral Type (This Work) | — | str | SourceTypes | source_type | User-assigned | Schema-modified table; reference=Honaker et al. 2026; adopted=true |
| Spt_err | Uncertainty of Final Spectral Type (This Work) | — | float64 | SourceTypes | spectral_type_uncertainty | Proposed (new field) | New column added to SourceTypes — see Proposed Schema Additions |
| SptNum | Numerical Spectral Type | — | float64 | SourceTypes | spectral_type_number | Proposed (new field) | New column added to SourceTypes — see Proposed Schema Additions |

## Lookup Table Checklist

Entries needed before ingestion can proceed:

**Publications** (reference column throughout):
- `Honaker2026` (or similar shortname) — this paper; used for all letters-only Discovery/Observer credits and as the SourceTypes reference
- One per survey code found in `_source`/`PM_source`/`Plx_source` columns: `VHS`, `UHS`, `PS1`, `2MASS`, `VIKING`, `NSC`/`NSC DR2`, `GaiaDR3`, `unTimely`, `CatWISE2020`, `Best20`, `WB20`, and any others found during full-column extraction
- One per digit-containing Discovery code: `AR24`, `CR18`, `JDK16`, `JDK21`, `JDK24`, `SK24`, `ACS16`, `ACS17`, `ACS26`, `AM20a`, `CC15`, `DS21`, `JG23`, `NS16`, `RG12`, and any others found during full-column extraction

**PhotometryFilters / Telescopes / Instruments** (via SVO):
- `WISE/WISE.W1`, `WISE/WISE.W2` (CatWISE2020)
- Y/J/H/K bands per survey: VHS, UHS, PS1, 2MASS, VIKING each have their own SVO filter curves for these bands — must be resolved individually, not treated as one generic "J band"

**SourceTypeList**: one row per unique `Spt` string value across the 200 objects (e.g. `T7`, `L2`, `sdL3`, `d/sdM8`, `L2beta`, `L6gamma`, …)

## Proposed Schema Additions

| Table | Field | Datatype | Units | Description |
|---|---|---|---|---|
| SourceTypes | spectral_type_number | double | — | Numerical spectral type (from `SptNum`) |
| SourceTypes | spectral_type_uncertainty | double | — | Uncertainty of the spectral type (from `Spt_err`) |

(Both already agreed with the user in `directions.md`; carried here for `astrodb-build-schema-generate`
to apply as an actual `schema.yaml` edit.)
