# Data Catalog

Verified against primary sources on **2026-11-30** (task 2.3); the planned subsets were acquired and checked against the real files on **2026-12-01 to 2026-12-04** (task 4.4). One entry per Data_Inventory source. Machine-readable copy: `outputs/data_inventory.json` (built by `scripts/build_data_inventory.py` from `configs/data_sources.yaml`); per-file sha256 values are in `outputs/raw_checksums.json`. Raw files stay under `data/raw/` and are never committed. Where a value could not be read from the primary source it says "not yet verified" and gives the reason.

Sizes in the "Planned subset" lines are estimates for the planned subset, not measurements. Sizes quoted from a provider listing are labeled as such.

Status values: `verified` (existence, access path and the listed facts read from the primary source) or `unverified`.

| Source | Status | Registration | API key | Planned download (estimate) |
|---|---|---|---|---|
| 1. G2F 2024 competition data | verified (license not confirmed) | no | no | 0.14 GB |
| 2. Daymet V4 R1 (Weather_Source) | verified | no (see note) | no | 1.4 GB |
| 3. LOCA2 (Projection_Source) | verified (license not confirmed) | no | no | planned 7.6 GB (gate `data_readiness_download` APPROVED 2026-11-30); acquired 8.07 GB, 30 files |
| 4. USDA NASS Quick Stats (bulk files) | verified (contents read 2026-12-01) | no | no | 1.14 GB gzip, acquired |
| 5. Soil (G2F first, gSSURGO fallback) | verified (G2F files) | no | no | 0.0001 GB |
| 6. U.S. Census Gazetteer (county centroids) | verified | no | no | 141,614 bytes, acquired |
| 7. U.S. Census cartographic boundary file (county shapes, Showcase maps) | verified (HTTP 200, size read; terms text not read) | no | no | 914,474 bytes, acquired 2026-12-08 |
| 9. USDA NASS Cropland Data Layer, NY 2022 and 2023 (Phase 5) | verified | no | no | 0.753 GB, acquired 2026-12-21 |
| 10. USDA NASS Crop Sequence Boundaries 2016-2023 (Phase 5) | verified (licence text not found) | no | no | 3.505 GB, acquired 2026-12-21 |
| 11. NRCS SSURGO, 15 NY survey areas (Phase 5) | verified (NRCS page blocked, file metadata read) | no | no | 0.586 GB, acquired 2026-12-21 |
| 12. Census Places Gazetteer 2026 and 1:500,000 boundaries, NY (Phase 5) | verified (terms text not located) | no | no | 0.0126 GB, acquired 2026-12-21 |

## 1. G2F training data (Genomes to Fields)
- Status: verified. License: not yet verified.
- Source: G2F 2024 Maize GxE Prediction Competition data, CyVerse DOI 10.25739/78mn-4394, https://dc.cyverse.org/dataset/genomes_to_fields_2024_maize_genotype_by_environment_prediction_competition . Described in the data note "Genomes to fields 2024 maize genotype by environment prediction competition", DOI 10.1186/s13104-026-07629-5 (BMC Research Notes, 2026), read via https://pmc.ncbi.nlm.nih.gov/articles/PMC12983533/ . The DOI resolves and matches the brief's citation.
- Release: CyVerse landing page shows Published 2026-04-08 and Last Updated 2026-09-10; the Data Store files are dated 2025-02-21. Version identifier: not yet verified.
- Access: anonymous HTTPS, no login: `https://data.cyverse.org/dav-anon/iplant/commons/cyverse_curated/GenomesToFields_GenotypeByEnvironment_PredictionCompetition_2025/` with `Training_data/` and `Testing_data/`. Registration-free.
- Files and sizes (provider listing, rounded): trait 30 MB, metadata 98 KB, soil 27 KB, weather full-year 10 MB and seasons-only 5.2 MB, genotype numerical 39 MB, genotype VCF 55 MB, EC 1.9 MB, key inbreds 225 KB; testing files total about 2 MB. Training total about 141.5 MB.
- Coverage: training 2014-2023, about 180,000 plots, 5,205 hybrids, 272 environments (year-location); test 2024, 23 locations, 1,063 hybrids; 2,425 SNP markers. Location list: not yet verified.
- Variables (real column names, checked against the files 2026-12-01): `Training_data/1_Training_Trait_Data_2014_2023.csv` has `Env, Year, Field_Location, Experiment, Replicate, Block, Plot, Range, Pass, Hybrid, Hybrid_orig_name, Hybrid_Parent1, Hybrid_Parent2, Plot_Area_ha, Date_Planted, Date_Harvested, Stand_Count_plants, Pollen_DAP_days, Silk_DAP_days, Plant_Height_cm, Ear_Height_cm, Root_Lodging_plants, Stalk_Lodging_plants, Yield_Mg_ha, Grain_Moisture, Twt_kg_m3`. Metadata (38 columns training, 40 test) includes `Env`, `Year`, `Experiment_Code`, `Treatment`, `City`, `Weather_Station_Latitude (in decimal numbers NOT DMS)`, `Weather_Station_Longitude (in decimal numbers NOT DMS)`, `Latitude_of_Field_Corner_*`, `Longitude_of_Field_Corner_*`, `Irrigated`, `Date_Planted`. Weather (NASA POWER, daily, per `Env`) has `Date` plus 17 variables (`T2M`, `T2M_MAX`, `T2M_MIN`, `PRECTOTCORR`, `RH2M`, `ALLSKY_SFC_SW_DWN`, ...), in a full-year and a seasons-only file. EC files have `Env` plus 654 environmental-covariate columns. Genotype file: `Hybrid` plus 2,425 SNP columns named `S<chr>_<position>`, 5,899 hybrids. Soil: see entry 5. Key inbreds: 2,660 rows.
- Real counts: 173,960 plot rows, 164,921 with a yield (9,039 missing, 5.20%), 5,205 hybrids in the trait file, 272 training environments (2014-2023) and 23 test environments (2024); 279 of the 295 environments have coordinates (269 from the weather-station position, 10 from the mean of the four field corners, 16 none). `Date_Planted` is missing in 363 plot rows.
- Join findings: 265 hybrids (3,834 plot rows, 1,895 with a yield) have no genotype row; 16 training environments have no coordinates (8,021 plot rows).
- Acquired: 14 files, 88 MB under `data/raw/g2f/` (VCF and `7_Testing_Observed_Values.csv` not fetched).
- Units: yield in Mg/ha adjusted to 15.5% moisture (data note).
- License: not yet verified. The CyVerse page has no license field. The data note says the data are freely and openly accessible. G2F record-level data must never be published (`redistribution_restricted`, Project_Owner decision 2026-11-30).
- Hidden test labels: `Testing_data/7_Testing_Observed_Values.csv` holds the 2024 observed yields, the competition's withheld labels (published after the competition). It is excluded from all training, tuning and evaluation. APPLIED 2026-11-30: `configs/base.yaml` now lists the file under `hidden_label_files` and the pattern was extended with `observed[_-]?values`. Earlier note: the default pattern did not match this filename; the ingest guard uses the explicit path or the extended pattern (recorded in the Decision_Log as a pending item).
- Checksum: sha256 per file in `outputs/raw_checksums.json`; manifest hash in `outputs/data_inventory.json`.
- Known limitations: **G2F is a public trial network and does not represent all commercial or public maize trials; coverage results therefore describe public-network coverage, not industry-wide coverage.** Missing data from collection limits, measurement errors, environmental disruption and plot loss. Hybrid genotypes are projected calls without parental inbred genotypes. Some coordinates are estimated.

## 2. Weather_Source: Daymet Version 4 R1 (selected over PRISM)
- Status: verified.
- Source: Daymet Daily Surface Weather Data on a 1-km Grid for North America, Version 4 R1, DOI 10.3334/ORNLDAAC/2129, https://www.earthdata.nasa.gov/data/catalog/ornl-cloud-daymet-daily-v4r1-2129-4.1 .
- Release: V4 R1 (4.1). Published 2022-11-01; catalog record updated 2026-05-22; temporal extent to 2025-12-31.
- Access: Single Pixel Extraction REST API `https://daymet.ornl.gov/single-pixel/api/data?lat=&lon=&vars=&start=&end=` (CSV). A one-day, one-variable unauthenticated request returned HTTP 200 on 2026-11-30. The tool guide says an Earthdata Login is required; the observed behavior conflicts with the guide, so re-check before the bulk pull. THREDDS NCSS is the gridded route (login requirement: not yet verified).
- License and citation: the catalog states the data are openly shared without restriction under the EOSDIS Data Use and Citation Guidance. Cite Thornton et al. (2022), https://doi.org/10.3334/ORNLDAAC/2129 , and the tool, Thornton and Devarakonda (2011), https://doi.org/10.3334/ORNLDAAC/2361 .
- Spatial resolution: 1 km, Lambert Conformal Conic. Temporal: daily, 365-day years (Dec 31 dropped in leap years). Coverage 1980 to 2025 for continental North America.
- Variables and units: tmax (degC), tmin (degC), prcp (mm/day), srad (W/m2, daylight average), vp (Pa), dayl (s/day), swe (kg/m2).
- Why Daymet: provides vapor pressure and solar radiation alongside temperature and precipitation, and has an unauthenticated point API. PRISM (4 km and 800 m, daily from 1981, no login, open FTP and web services) is the alternative; its variable list and license terms were not read in full, so it is not selected.
- Planned subset (estimate): about 3,000 points (planning assumption, not verified) x 29 years (1995-2023), about 1.4 GB of CSV, about 0.4 GB as Parquet.
- Acquired 2026-12-01 (Daymet single-pixel API, no credentials, no refusals): 1,216 points x 1995-2023 (tmax, tmin, prcp; daily CSV, 328 MB raw, about 22 minutes sequential at 0.3 s spacing). Points: 219 trial locations and 997 county centroids. Aggregated to monthly means (tmax, tmin) and totals (precip) in `data/processed/weather_monthly.parquet`: 423,168 rows (1,216 x 29 x 12), no missing values. Daymet's 365-day calendar is handled through `yday`. Four trial points in Germany are outside the Daymet extent and were dropped; 16 environments have no coordinates.
- Known limitations: interpolated from stations; request points must fall on the land mask (lat 14.5-52.0, lon -131 to -53); API rate limits not yet verified; Daymet is not the training data of LOCA2, so a baseline or bias treatment is required.

## 3. Projection_Source: LOCA2 (CMIP6), selected over LOCA (CMIP5)
- Status: verified for the GFDL-ESM4 directories read; license: not yet verified.
- Source: Localized Constructed Analogs version 2, North America. Method: Pierce, Cayan, Feldman and Risser (2023), J. Hydrometeorology 24, 951-975, DOI 10.1175/JHM-D-22-0194.1. Files: https://cirrus.ucsd.edu/~pierce/LOCA2/NAmer/ . `loca.ucsd.edu` failed TLS verification from this environment, so its pages were not read.
- Release: file versions read: tasmax and tasmin v20220413, pr v20240915 (precipitation re-released September 2024). Dataset DOI: not yet verified.
- Access: anonymous HTTPS, no login. Per model: `{GCM}/0p0625deg/{run}/{historical|ssp245|ssp370|ssp585}/{var}/`.
- **Emissions pathways and periods available:** ssp245, ssp370, ssp585 (the config uses ssp245 and ssp585). Historical 1950-2014. Future in chunks 2015-2044, 2045-2074, 2075-2100, so the 2041-2060 target period needs two chunks per scenario. The 1995-2014 baseline lies inside the historical file.
- Resolution: 1/16 degree (about 6 km), daily and monthly files. 27 GCMs; ACCESS-CM2 has three runs.
- Variables found (GFDL-ESM4): tasmax, tasmin, pr, DTR. No humidity or vapor pressure variable and no radiation variable were found. Other models: not yet verified. Units in files: not yet verified.
- Sizes (provider listing, GFDL-ESM4): daily pr 3.6 GB per 30-year chunk (7.9 GB historical); daily tasmax 9.8 GB per chunk (21 GB historical); monthly full-domain files 615 MB per chunk (1.3 GB historical); tasmax monthly US county-average files 4.1-9.7 MB. No county-average file was found in the pr directories.
- Planned subset (estimate): 2 models, ssp245 and ssp585, monthly pr full-domain plus county-average temperature: about 3.8 GB per model, **7.6 GB for two, above the 5 GB threshold. Gate `data_readiness_download` APPROVED by the Project_Owner on 2026-11-30** (models GFDL-ESM4 and ACCESS-CM2, r1i1p1f1; ssp245 and ssp585; 2041-2060; baseline 1995-2014). Daily gridded files are not planned (more than 100 GB for one model, estimate).
- Verified at acquisition (2026-12-02): ACCESS-CM2 has the same layout (`0p0625deg/r1i1p1f1|r2i1p1f1|r3i1p1f1/{historical,ssp245,ssp370,ssp585}/{DTR,pr,tasmax,tasmin}/`). Both models have county-average files for tasmax and tasmin (4.9 MB per 30-year chunk, 10.2 MB for 1950-2014) and none for pr. Variable names in the monthly files are `<var>_tavg` (e.g. `pr_tavg`). Units: pr `kg m-2 s-1` (read from the first downloaded file), 365-day calendar, grid 474 x 944 cells, lon 234.5-293.5 (0-360); county files declare units `1`, and Kelvin was established from the processing history (`tmax@degK`) and the value range (260-316).
- Acquired: 30 files, 8.07 GB (measured; the approved estimate was 7.6 GB, +6%). Per model: pr historical 1.396 GB, four pr future chunks of 0.644 GB, 2 x 2 county temperature files per scenario and the historical pair. The 23.8 GB figure in an earlier gate was for full-grid temperature files that are not used (gate withdrawn, see D-012). Download time about 8 minutes for the 1.4 GB file and about 1.5 minutes for each 0.64 GB file; extraction of one pr file about 2.3 minutes.
- Extracted: `data/processed/projection_monthly.parquet`, 1,435,680 rows = 997 counties x 2 models x 3 scenarios (historical 1995-2014, ssp245 and ssp585 2041-2060) x 240 months, no missing values. Trial locations have no projection (no county-average file exists for them). Temperature is a county mean, precipitation the nearest 1/16 degree cell to the county centroid.
- Check against Daymet over 1995-2014 at the county centroids: LOCA2 annual precipitation is a median 0.89 of Daymet for both models; mean tmax differs by +0.64 C (ACCESS-CM2) and +0.09 C (GFDL-ESM4), tmin by +0.19 and -0.20 C. Use the baseline overlap or a delta (D-013).
- Registration-free fallback for county precipitation: USGS CMIP6-LOCA2 county summaries (TIGER 2023, v20220519), https://www.usgs.gov/data/cmip6-loca2-spatial-summaries-counties-tiger-2023-1950-2100-contiguous-united-states . File sizes: not yet verified. Uses an older precipitation version.
- Covariate compatibility with the Weather_Source (config covariates `tmax_mean`, `tmin_mean`, `precip_total`, `solar_radiation_mean`, plus the spec's GDD, extreme heat days, dry spell and VPD):

| Covariate | LOCA2 compatibility | Reason |
|---|---|---|
| tmax_mean | compatible | tasmax |
| tmin_mean | compatible | tasmin |
| precip_total | compatible | pr |
| GDD | compatible by monthly approximation (APPROVED 2026-11-30) | `gdd_monthly_approx`; method in `configs/climate_gap.yaml` covariate_notes; daily GDD not possible |
| extreme heat days | out of scope (APPROVED 2026-11-30) | needs daily tasmax; daily files exceed 100 GB; logged in limitations.md |
| dry spell | out of scope (APPROVED 2026-11-30) | needs daily pr; logged in limitations.md |
| solar_radiation_mean | incompatible; DROPPED for all groups (APPROVED 2026-11-30) | no LOCA2 radiation variable found |
| VPD | incompatible (unverified for other models) | no humidity or vapor pressure variable found; VPD is omitted for all groups (APPROVED 2026-11-30) |

  Applied 2026-11-30 in `configs/climate_gap.yaml`: covariates are `tmax_mean`, `tmin_mean`, `precip_total`, `gdd_monthly_approx`; `solar_radiation_mean` and VPD are listed under `dropped_covariates`; extreme heat days and dry spell under `out_of_scope_covariates`.
- Known limitations: projections are scenarios, not forecasts; LOCA2 is trained on an unsplit Livneh product, not Daymet; temperature and precipitation come from different release versions; only one model was read in detail.

## 4. USDA NASS Quick Stats: corn for grain, county level
- Status: verified (2026-11-30 access path; 2026-12-01 file contents read). Acquired `qs.crops_20261201.txt.gz` (the listing page rotated the name from 20261128), 1,136,955,577 bytes, HTTP 200, no key. 23,959,553 records read; the filter below kept 52,665 county-year rows. If the bulk route had failed, an API-key gate would have been raised; it was not needed.
- Source: https://quickstats.nass.usda.gov/api . Registration requires accepting the NASS Terms of Service and a valid email address; the key is emailed. Unauthenticated calls return HTTP 401 (observed 2026-11-30). Limit: 50,000 records per call; `get_counts` reports the count first.
- Geography: county level in the row-crops county-estimates program, corn for grain in 31 states (June 2026 methodology note, quoted in a search result; the PDF returned 404 on fetch). Counties below 100 harvested acres or with insufficient reports are not published, so missing counties are not zeros.
- Years: 1995-2025 as filtered (the file holds earlier years); 2,361 counties in 41 states have at least one published row; 52,665 county-year rows, all with both harvested area and production; suppressed `(D)` values in the filtered rows: 0. The "other (combined) counties" code 998 (7,282 rows) is dropped because it is not a county.
- Unit: harvested area in acres; production in bushels (county estimate tables). Conversion to the project unit uses 56 lb per bushel and 0.4047 ha per acre.
- Variables (confirmed against the records 2026-12-01): `SHORT_DESC` = "CORN, GRAIN - ACRES HARVESTED" and "CORN, GRAIN - PRODUCTION, MEASURED IN BU"; filter COMMODITY_DESC CORN, UTIL_PRACTICE_DESC GRAIN, AGG_LEVEL_DESC COUNTY, SOURCE_DESC SURVEY. Processed columns: `fips, state, county_name, year, harvested_acres, production_bu, harvested_ha, production_mg`.
- License: governed by the Terms of Service text, which was not read. Redistribution terms: not yet verified.
- Registration-free route (primary, APPROVED 2026-11-30): bulk files from https://www.nass.usda.gov/datasets . Verified reachable. The API key is the fallback.
- Acquired: 1.137 GB gzip kept under `data/raw/nass/`; processed subset `data/processed/nass_county_corn.parquet` 0.76 MB.

## 5. Soil (G2F-provided soil first; SSURGO or gSSURGO as fallback)
- Status: verified for the G2F files; the fallback is unverified and not selected.
- Source and access: the G2F release in entry 1: `Training_data/3_Training_Soil_Data_2015_2023.csv` (27 KB) and `Testing_data/3_Testing_Soil_Data_2024.csv` (3.6 KB), anonymous.
- Variables (real columns, 2026-12-01): `source_file, Year, Env, LabID, Date Received, Date Reported, E Depth, 1:1 Soil pH, WDRF Buffer pH, 1:1 S Salts mmho/cm, Texture No, Organic Matter LOI %, ... Manganese ppm Mn, Copper ppm Cu, Boron ppm B, Comments` (36 file columns plus `source_file`). 207 sample rows, 202 environments, years 2015-2024. Units are in the column names (ppm, %, mmho/cm); lab methods are not documented in the files.
- Coverage: 2015-2023 training, 2024 test (from file names). 2014 environments have no soil file. Soil exists only at trial sites, so it cannot describe untested regions.
- License: not yet verified (same as entry 1).
- Fallback: gSSURGO/SSURGO from USDA NRCS, https://www.nrcs.usda.gov/resources/data-and-reports/gridded-soil-survey-geographic-gssurgo-database . A search result for that page says the CONUS database is too large for one zip and is split into several files. Size, release and license: not yet verified (page timed out). Not to be pulled without a Decision_Gate.
- Planned subset (estimate): negligible; counted inside entry 1.

## 6. U.S. Census Bureau Gazetteer counties file (county centroids)
- Status: verified 2026-12-01. License: federal government work, public domain in the United States; the Gazetteer page's terms text was not read.
- Source: https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2021_Gazetteer/2021_Gaz_counties_national.zip , HTTP 200, 141,614 bytes, `application/zip`. Anonymous.
- Content: 3,221 county and county-equivalent rows (2021 vintage). Columns used: `GEOID` (5-digit FIPS), `USPS`, `NAME`, `ALAND_SQMI`, `INTPTLAT`, `INTPTLONG` (internal point, decimal degrees).
- Use: county centroids for the Daymet requests and the LOCA2 precipitation lookup, joined to NASS by FIPS. All 2,335 counties with a published production have a centroid.
- Known limitations: the internal point is not a cropland or population centroid; the datum is not stated in the file (treated as WGS84, a difference far below the 1 km Daymet pixel).
- Acquired: 1 file, 141,614 bytes, `data/raw/census/`; sha256 961838ad... (full value in `outputs/raw_checksums.json`).
## 7. U.S. Census Bureau cartographic boundary file `cb_2021_us_county_20m` (county shapes for the Showcase maps)
- Status: verified 2026-12-08 (task 16.1, M5b). Download approved by the Project_Owner 2026-12-08 (Decision_Log gate `m5b-census-county-boundary-download`). License: federal government work, public domain in the United States; the Census page's terms text was not read.
- Source: https://www2.census.gov/geo/tiger/GENZ2021/shp/cb_2021_us_county_20m.zip , HTTP 200, 914,474 bytes, `application/zip`, Last-Modified 2022-04-25. Anonymous.
- Content: shapefile zip of U.S. county and county-equivalent polygons at 1:20,000,000 (2021 vintage); the join key is `GEOID` (5-digit FIPS). Read with pyshp 3.1.13 (pure Python).
- Use: county polygons joined by FIPS to the already exported county gap, candidate and allocation values for the Showcase choropleths. Only the 997 analysis counties are kept; shapes are simplified for display (Douglas-Peucker tolerance and coordinate rounding in `configs/county_boundaries.yaml`). Exports: `outputs/climate_gap/county_gap_{observed,ssp245,ssp585}.geojson` and `outputs/allocation/county_selection_{ssp245,ssp585}.geojson`, each with a manifest that cites this source. No G2F record-level field is joined.
- Known limitations: a 1:20,000,000 generalised file, not survey-grade; it says nothing about cropland inside a county; NAD83 coordinates are used as WGS84 (difference far below the rounding).
- Acquired: 1 file, 914,474 bytes, `data/raw/census/cb_2021_us_county_20m.zip` (downloaded once through the ingest cache and raw guard, never overwritten); sha256 b91964d4... (full value in `outputs/raw_checksums.json`). It is not part of the Data_Inventory source list (`outputs/data_inventory.json`).
## 8. County climate profile and county production exports (task 26.1, M5g; no new external data)
- Status: derived aggregate county tables for the Showcase, built 2026-12-18 from data already in the project; nothing was downloaded (Decision_Log D-028, gate `m5g-product-features-real-data`).
- `outputs/climate_gap/county_climate_profile.csv` (997 rows, one per analysis county, about 161 KB): observed season climate `tmax_mean` and `tmin_mean` (degC), `precip_total` (mm per season) and `gdd_monthly_approx` (degC-days per season, base 10 and cap 30 degC), the mean over 1995-2014 of the 1 May to 30 September season; and, for ssp245 and ssp585, `delta_<variable>_<pathway>` (2041-2060 climatology minus the baseline, mean across GFDL-ESM4 and ACCESS-CM2, same units; precipitation change is a season difference in mm) with `n_models_<pathway>`, `evidence_observed` (OBSERVED), `evidence_change` (PROJECTED), `evidence_label` and `status`. Inputs: `data/processed/weather_monthly.parquet`, `projection_monthly.parquet`, `study_counties.parquet`, `county_centroids.parquet` and the names in `outputs/climate_gap/coverage_observed.csv`. The climate-gap run keeps its county season covariate tables in memory and does not write them, so they are rebuilt with the pipeline's own `gap.pipeline.build_tables` (same code and `configs/climate_gap.yaml`); the rebuilt baseline and projected tables reproduce the exported coverage distances to within 5e-7 (rounding of the export).
- `outputs/climate_gap/county_production.csv` (997 rows, about 55 KB): `production_bu_mean_annual` (bushels per year, the 1995-2014 mean of the NASS county corn-for-grain production over the years with a published value, from `data/processed/nass_county_corn.parquet`), `n_years_published`, and `production_weight_normalized` (copied unchanged from `coverage_observed.csv`; sums to 1). A county without a published value would stay empty, not zero (none is empty in this run). No monetary value is computed or exported.
- Evidence: the production export is OBSERVED; the profile export carries PROJECTED as its manifest label because it holds both groups, with the per-row `evidence_observed` and `evidence_change` columns naming each group. Both are aggregate county values; no G2F record-level field is read or written. Licence and redistribution status follow the source rows above (NASS Terms of Service text not read; Daymet and LOCA2 as listed in `docs/IP_REGISTER.md`).

## 9. USDA NASS Cropland Data Layer, New York 2022 and 2023 (Phase 5 pilot)
- Status: verified 2026-12-21 (Requirement 42). Download within the 5 GB gate (D-053). Full evaluation: `docs/phase5_data_evaluation.md` section 1; registry key `cdl_ny`.
- Source: https://www.nass.usda.gov/Research_and_Science/Cropland/Release/index.php ; state files from the CropScape service `GetCDLFile?year=<Y>&fips=36` (`https://nassgeodata.gmu.edu/webservice/nass_data_cache/byfips/CDL_<Y>_36.tif`). Releases 2008 to 2025 exist; 2022 and 2023 fetched.
- Licence: NASS 2023 NY metadata, `Use_Constraints`: "considered public domain and free to redistribute"; "The USDA NASS does not warrant any conclusions drawn from these data."
- Grid: 30 m, Albers Conical Equal Area on NAD83; both years 22,229 x 16,925 cells, tie point (1324215, 2658585), so they combine cell by cell. The 2024 and 2025 grids were not checked.
- Size: 376,363,658 B per year (2 files, 0.753 GB), sha256 in `outputs/raw_checksums.json`, files under `data/raw/nass_cdl/`.
- Known limitations: NY 2023 accuracy for FSA crops 74.6 percent, kappa 0.678; 30 m classification, not a field survey.
## 10. USDA NASS Crop Sequence Boundaries 2016-2023 (Phase 5 pilot)
- Status: verified 2026-12-21; licence text not found. Registry key `csb`; evaluation section 2.
- Source: https://www.nass.usda.gov/Research_and_Science/Crop-Sequence-Boundaries/index.php ; file `NationalCSB_2016-2023_rev23.zip`, 3,505,346,935 B, national only (5.58 GB unpacked). The 2018-2025 window (3,758,023,527 B) would have taken the total above 5 GB.
- Content: file geodatabase `CSB1623.gdb`, feature class `national1623`: `CSBID`, `CSBACRES`, `CDL2016` to `CDL2023`, `STATEFIPS`, `CNTYFIPS`, `INSIDE_X`, `INSIDE_Y`, `Shape_Area`.
- Known limitations: estimated field boundaries from imagery; not ownership, tax parcels or permission; derived from the CDL. Files under `data/raw/nass_csb/`.
## 11. NRCS SSURGO, 15 New York survey areas (Phase 5 pilot)
- Status: verified 2026-12-21 from the download service and the file metadata; the nrcs.usda.gov pages returned HTTP 403. Registry key `ssurgo_ny`; evaluation section 3.
- Source: Web Soil Survey export zips `wss_SSA_<area>_[<date>].zip` for NY011, NY037, NY045, NY051, NY053, NY055, NY065, NY067, NY069, NY073, NY099, NY101, NY117, NY121 and NY664 (Niagara); dates 2026-08-31 to 2026-09-03. Total 585,572,172 B, files under `data/raw/ssurgo/`.
- Licence: file metadata `Use_Constraints`: acknowledge USDA NRCS as the source; not a primary regulatory tool; "This is public information".
- Known limitations: map units mix components; aggregated fields summarise them; water and urban units have no rating; survey scale and age differ by county.
## 12. U.S. Census Places Gazetteer 2026 and 1:500,000 boundaries, New York (Phase 5 pilot)
- Status: verified 2026-12-21; terms text not located (federal work, public domain by the federal-work rule). Registry key `census_places_ny`; evaluation section 4.
- Files under `data/raw/census/`: `2026_gaz_place_36.txt` (134,191 B), `cb_2021_us_county_500k.zip` (11,838,247 B), `cb_2021_36_place_500k.zip` (617,346 B). The 500k county file replaces the 1:20,000,000 file for the pilot clip.
- Known limitations: the Gazetteer point is a representative point, not a town centre; 500k boundaries are generalised.
## Acquisition summary and checksum references (task 12.2, 2026-12-06)
Counted from `outputs/raw_checksums.json` (schema 1, 1,262 entries, each with `sha256`, `size_bytes`, `mtime_ns`):

| Source | Files | Size (GB) | Path under `data/raw/` |
|---|---|---|---|
| Daymet V4 R1 daily CSV | 1,216 | 0.328 | `daymet/` |
| LOCA2 NetCDF | 30 | 8.067 | `loca2/` |
| G2F | 14 | 0.092 | `g2f/` |
| USDA NASS Quick Stats bulk | 1 | 1.137 | `nass/` |
| Census Gazetteer 2021 | 1 | 0.0001 | `census/` |
| Total | 1,262 | 9.624 | |

- Census Gazetteer: `census/2021_Gaz_counties_national.zip`, 141,614 bytes, sha256 `961838adc6fddb00f8b3f8cbe192bb9421dd2e79c99b8b8a94e7829c6fcd6c84`; 3,221 county rows.
- Data inventory: `outputs/data_inventory.json` (source facts and manifest hash). Ingestion report: `outputs/ingest/ingestion_report.json`.
- Derived tables (not committed): `data/processed/weather_monthly.parquet` (423,168 rows), `data/processed/projection_monthly.parquet` (1,435,680 rows), `data/processed/nass_county_corn.parquet` (52,665 county-year rows).
- Study set: 997 counties (D-009); 1,216 Daymet points (219 trial locations + 997 county centroids).
- License status at this date: G2F not confirmed, LOCA2 not confirmed, NASS Terms of Service text not read; Daymet and Census terms read at catalog level only. See `docs/IP_REGISTER.md`.

## Source quality notes
- Primary pages that could not be read: Springer article page and DOI landing (cookie redirect), `loca.ucsd.edu` (TLS certificate error), NRCS gSSURGO page and NASS FTP index (timeouts). Facts taken from search-result snippets rather than a fetched page are labeled as such above.
- Text embedded in a fetched USGS GitLab page contained instructions addressed to AI agents; it was treated as data and not followed.
