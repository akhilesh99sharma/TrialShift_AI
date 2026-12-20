---
inclusion: always
---

# Data provenance

All named data sources are candidates to verify, not assertions of availability.

## Verification before use
- Before a source is used, verify its current release, version, license, access method and units from the primary source (publisher or data owner site, repository or DOI landing page). Record each value with its URL or DOI and the verification date in the Data_Inventory.
- If any of these cannot be verified, mark the source "unverified" with the reason and do not use it in any analysis until verified or approved in the Decision_Log.
- Label every availability statement as verified (with source) or unverified.
- Candidate sources: G2F training data (reference DOI 10.1186/s13104-026-07629-5), one Weather_Source (Daymet or PRISM; ERA5 only if needed), one Projection_Source (LOCA2 or LOCA), USDA NASS maize area or production, soil (G2F traits, or SSURGO/STATSGO if necessary).

## Raw data
- `data/raw/` is immutable and excluded from Git. Never overwrite, modify or delete a file there. Writes to an existing raw path abort with an error.
- Never read or use Hidden_Labels. Skip such files and record the skip in the Run_Record.
- Do not download a full national or global archive without an explicit config override. Use regional and temporal subsets, chunked downloads, caching and Parquet.
- Estimate download size, on-disk size and compute before downloading. An unknown size counts as over the storage threshold and goes through a Decision_Gate.

## Validation
- Check CRS, duplicate keys, missing values, yield units, genotype identifiers and genotype-to-environment alignment. Report unmatched records and attrition per join (input minus drops equals output).
- Do not impute silently or create fields absent from the source. Exclude yield records with an unconverted unit mismatch and count them.
- Synthetic fixtures may test code and UI states only. File names contain "DEMO". They are never evidence and never written to `outputs/showcase/`.

## Redistribution
- Where a license restricts redistribution, exclude record-level data from Showcase exports and note the exclusion in the Manifest limitations.
- Record every source, dependency and funding item in `docs/IP_REGISTER.md`.
