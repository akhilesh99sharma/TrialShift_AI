# Phase 5 data evaluation (Requirement 42)

Date: 2026-12-21. Pilot region: the 15 New York study counties (FIPS 36011, 36037, 36045, 36051, 36053, 36055, 36063, 36065, 36067, 36069, 36073, 36099, 36101, 36117, 36121). Decisions D-052 to D-054 (owner, 2026-12-21): Phase 5 at full scope, public downloads up to about 5 GB in total, New York only.

All facts below were read from the primary source on 2026-12-21, unless a line says "not verified". Machine-readable entries are in `configs/data_sources.yaml` (`cdl_ny`, `csb`, `ssurgo_ny`, `census_places_ny`) and prose entries are in `docs/data_catalog.md` (sections 9 to 12).

## Summary

| Source | Release used | Licence or terms | NY size fetched | Status |
|---|---|---|---|---|
| USDA NASS Cropland Data Layer (CDL) | 2022 and 2023, New York state file from the CropScape service. Latest published: 2025. | Public domain (NASS metadata quote below) | 2 x 376,363,658 B = 0.753 GB | acquired |
| USDA NASS Crop Sequence Boundaries (CSB) | 2016-2023 (`rev23`). Latest published: 2018-2025. | No licence text found on the NASS pages (see below) | 3,505,346,935 B = 3.505 GB (national file; no state file is offered) | acquired |
| NRCS SSURGO (per survey area, 15 counties) | Web Soil Survey export, survey-area dates 2026-08-31 to 2026-09-03 | NRCS use constraints from the file metadata: "public information", acknowledge NRCS | 15 zips, 585,572,172 B = 0.586 GB | acquired |
| Census Places Gazetteer (New York) | 2026 vintage (file dated 2026-09-08) | Federal work; terms text not located (see below) | 134,191 B | acquired |
| Census cartographic boundaries 1:500,000 (counties, NY places) | GENZ2021 | Federal work; terms text not located | 11,838,247 B + 617,346 B | acquired |
| **Total** | | | **4,856,236,207 B = 4.856 GB** (gate 5 GB) | within gate |

Sizes are the provider's `Content-Length`, read before downloading, and match the bytes on disk. Raw files are under `data/raw/<source>/` (gitignored), hashed in `outputs/raw_checksums.json`. The fetch log is `outputs/phase5_fetch_log.json` and the code is `scripts/fetch_phase5_data.py` (raw guard, no overwrite, resume on a broken stream; the CropScape server closed one connection at 310 MB, so the script resumes with HTTP Range).

## 1. Cropland Data Layer (CDL)

- Official pages: https://www.nass.usda.gov/Research_and_Science/Cropland/Release/index.php (release list, last modified 2026-06-12) and state metadata such as https://www.nass.usda.gov/Research_and_Science/Cropland/metadata/metadata_ny23.htm .
- Release: annual, 2008 to 2025 national files are listed. The 2025 CDL is current. The 2024 and 2025 releases are listed as 10 m products with a resampled 30 m companion; 2023 and earlier are 30 m. The 2023 New York metadata (Metadata_Date 20240131) gives the 30 m grid below.
- Access: national zips are 1.6 to 2.0 GB per year (2023: 2,059,094,665 B by HEAD; 2025 frequency layer 2,109,610,693 B). That is too large for the gate. The CropScape web service returns a New York state file: `https://nassgeodata.gmu.edu/axis2/services/CDLService/GetCDLFile?year=<Y>&fips=36` answers with a URL of the form `https://nassgeodata.gmu.edu/webservice/nass_data_cache/byfips/CDL_<Y>_36.tif`. Sizes by HEAD, 2016 to 2025: 376,363,484 to 376,363,746 B per year, about 0.376 GB each. Fetched: 2022 and 2023 (the 2023 year matches the end of the CSB window).
- Licence, quoted from the 2023 NY metadata (`Use_Constraints`): "The USDA NASS Cropland Data Layer is provided to the public as is and is considered public domain and free to redistribute. The USDA NASS does not warrant any conclusions drawn from these data." Same page: "in no case are farmer reported data revealed or derivable from the public use Cropland Data Layer."
- Native grid and CRS: 30 m pixels, Albers Conical Equal Area (standard parallels 29.5 and 45.5, central meridian -96, origin 23 N, NAD83). Read from the downloaded files with Pillow: both 2022 and 2023 are 22,229 columns x 16,925 rows, pixel 30 x 30 m, tie point (1,324,215, 2,658,585), palette 8-bit. The two years share one grid and can be combined cell by cell (Requirement 42.4). The metadata states 21,951 x 16,747 for the state extent; the service file is a padded bounding box of the same grid.
- Not verified: the grid of the CropScape files for 2024 and 2025 (not downloaded). Their byte size equals the earlier years, which suggests the same 30 m grid, but this is an inference. Check before combining those years.
- Known limits: the New York 2023 statewide accuracy report gives 74.6 percent correct for FSA crops, kappa 0.678. NASS states producer's accuracy is "generally 85% to 95%" for major crops. Non-agricultural classes depend on NLCD. A 30 m pixel is a classification, not a field survey. Corn-soy rotation needs several years; CSB already carries the majority crop per year for 2016 to 2023.

## 2. Crop Sequence Boundaries (CSB)

- Official page: https://www.nass.usda.gov/Research_and_Science/Crop-Sequence-Boundaries/index.php . Metadata: https://www.nass.usda.gov/research-and-science/crop-sequence-boundaries/metadata-crop-sequence-boundaries-2025 . Code: https://github.com/USDA-REE-NASS/crop-sequence-boundaries .
- Release: eight-year windows for 2008-2015 to 2018-2025. The page says "The 2018-2025 released March 27, 2026. Current version is v2024." Fetched: the 2016-2023 window, `NationalCSB_2016-2023_rev23.zip`.
- Why not the newest window: `NationalCSB_2018-2025_rev23.zip` is 3,758,023,527 B. With the other layers that would reach 5.1 GB, above the gate. The 2016-2023 file is 3,505,346,935 B (HEAD, Last-Modified 2026-10-05). No state or county subset is offered, only national files, so the New York clip happens after download.
- Content (metadata): feature class `CSB1623.gdb/national1623` in a file geodatabase (zip holds 50 entries, 5.58 GB unpacked). Fields: `CSBID` (first two digits are the state FIPS), `CSBACRES`, `CDL2016` to `CDL2023` (majority CDL class inside the polygon per year), `STATEFIPS`, `STATEASD`, `ASD`, `CNTY`, `CNTYFIPS`, `INSIDE_X`, `INSIDE_Y`, `Shape_Length` (m), `Shape_Area` (m2).
- Licence: not stated. The NASS page says the product "is open source" and the data are USDA federal work, so no copyright claim is expected, but no licence or use-constraint text appears on the page or in the metadata page, and the GitHub licence endpoint returned 404. Recorded as "federal work; explicit terms not found". Re-check with NASS (sm.nass.rdd.gib@usda.gov) before any redistribution.
- CRS and scale: the metadata page does not state the CRS. To be read from the geodatabase when it is opened (needs a GDAL reader, see the blocker in the pilot section).
- Known limits, quoted: "The boundaries captured are of crops grown only, not ownership boundaries or tax parcels (unit of property). The data are from satellite imagery and publicly available data, it does not come from producers or agencies like the Farm Service Agency." CSB gives estimated field boundaries. It does not show ownership, permission, availability or management. It is derived from the CDL, so CDL errors carry through.

## 3. NRCS SSURGO

- Official pages: https://www.nrcs.usda.gov/resources/data-and-reports/soil-survey-geographic-database-ssurgo and https://websoilsurvey.sc.egov.usda.gov/ . Both `nrcs.usda.gov` pages returned HTTP 403 to this client, so their text was not read. Facts below come from the Web Soil Survey download service, the Soil Data Access service (https://sdmdataaccess.sc.egov.usda.gov/) and the metadata inside each downloaded file.
- Release: each survey area has its own date. `sacatalog.saverest` for the 15 areas is 2026-08-31 to 2026-09-03. The NY011 metadata gives Publication_Date 20250902 and the title "Soil Survey Geographic (SSURGO) database for Cayuga County, New York". Niagara (36063) is survey area NY664 ("Niagara County Area").
- Access: per-survey-area zips at `https://websoilsurvey.sc.egov.usda.gov/DSD/Download/Cache/SSA/wss_SSA_<area>_[<saverest date>].zip` (anonymous GET; HEAD returns 405). Sizes 19,972,457 to 67,567,237 B, total 585,572,172 B for the 15 counties. The statewide gSSURGO geodatabase was not fetched: its size could not be read because the NRCS site blocked this client, and the per-area files cover the pilot with less data. Each zip holds `spatial/` shapefiles (`soilmu_a_<area>`, polygons) and `tabular/` tables (`mapunit`, `component`, `muaggatt`, `comonth`, and others).
- Licence, quoted from the NY011 metadata (`Use_Constraints`; `Access_Constraints: None`): "The U.S. Department of Agriculture, Natural Resources Conservation Service, should be acknowledged as the data source in products derived from these data. This data set is not designed for use as a primary regulatory tool in permitting or citing decisions, but may be used as a reference source. This is public information..." Use: cite NRCS as the source.
- Native scale and CRS: geographic coordinates in decimal degrees, WGS84 (metadata). The map scale is survey-specific. NY011 cites a 1:15,840 source atlas (1971 survey, 1968 correlation). Other counties differ; the scale for each was not read.
- Known limits: a map unit holds several soil components, each with a percentage, so a map-unit value is a summary and not a point value. Fields in `muaggatt` are aggregates ("dominant condition" or weighted average). Water, urban and other non-soil map units have no rating. Properties are not irrigation, drainage works, access or management. The project summary reports missing shares per county.

## 4. Census Places

- Official pages: https://www.census.gov/geographies/reference-files/time-series/geo/gazetteer-files.html and the 2023 page https://www.census.gov/geographies/reference-files/time-series/geo/gazetteer-files.2023.html . The page lists vintages 1990 to 2026.
- Release: 2026 Gazetteer, `https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2026_Gazetteer/2026_gaz_place_36.txt` (HTTP 200, Last-Modified 2026-09-08, 134,191 B). The national Places zip is 1,214,650 B. Fields include GEOID, name, land and water area and the representative latitude and longitude (`INTPTLAT`, `INTPTLONG`).
- Boundaries (needed to measure distance to a place boundary, Requirement 43.4): `cb_2021_36_place_500k.zip` (617,346 B) and, replacing the 1:20,000,000 county file for clipping, `cb_2021_us_county_500k.zip` (11,838,247 B). Both from https://www2.census.gov/geo/tiger/GENZ2021/shp/ , Last-Modified 2022-04-25, scale 1:500,000, NAD83 geographic coordinates. The existing `cb_2021_us_county_20m.zip` is too generalised for a field-scale clip. The 2021 county vintage matches the study table; New York county FIPS did not change.
- Licence: Census data are a U.S. federal government work (public domain, 17 U.S.C. 105). A search of the Gazetteer and API terms pages for "public domain" found no statement, so the page's own terms text was not located; the public-domain status rests on the federal-work rule, as for the existing Census entries.
- Known limits: the Gazetteer point is the Census-defined representative point of the place, not a town centre or a population centre. A place label is only an orientation aid, and no pin goes at a town centre (Requirement 43.6). The 1:500,000 files are generalised; they serve clipping and rough distance, not surveying.

## 5. Daymet and LOCA2 limits for sub-county work

Already verified in `configs/data_sources.yaml` (`weather`, `climate_projection`, 2026-11-30): Daymet V4 R1 is a 1 km daily grid. LOCA2 is a 1/16 degree grid (about 6 km). A field boundary at CSB resolution cannot make a projection field-specific: several fields share one Daymet cell and many share one LOCA2 cell. Zones must carry the grid cell as their climate unit and show a tie or one zone where the climate resolution cannot separate nearby areas. New Daymet cells are retrieved for the pilot only after this source review (Requirement 42.5), and daily values are kept for stress windows.

## Gate arithmetic

CDL 2 x 376,363,658 + CSB 3,505,346,935 + SSURGO 585,572,172 + Gazetteer 134,191 + county 500k 11,838,247 + places 500k 617,346 = 4,856,236,207 B (4.856 GB), below 5,000,000,000 B. Not fetched because of the gate: CSB 2018-2025 (3.76 GB), more CDL years (0.376 GB each), national CDL and frequency layers (about 2 GB each), statewide gSSURGO.
