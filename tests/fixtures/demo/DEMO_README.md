# DEMO fixture

Synthetic data for `--smoke` runs and tests. **Every value is invented.** Results computed from
these files are labeled ILLUSTRATIVE and must never be written to `outputs/showcase/`.
Regenerate with `tests/fixtures/demo/DEMO_generate.py` (seeded, deterministic).

| File | Content |
| --- | --- |
| `DEMO_trials.csv` | 240 plot records: hybrid, location, year, location_year, plot, `yield_mg_ha` (24 hybrids, 5 locations, 2015-2018) |
| `DEMO_trial_environments.csv` | 20 location-years with lat, lon, planting_date |
| `DEMO_climate_trials_monthly.csv` | monthly tmax_mean, tmin_mean, precip_total (April-October) per trial location and year |
| `DEMO_climate_regions_monthly.csv` | the same for 8 regions, baseline 1995-2014 |
| `DEMO_climate_projections_monthly.csv` | the same for 8 regions, 2 invented models x ssp245/ssp585, 2041-2060 |
| `DEMO_region_weights.csv` | region centroids and production weights (DEMO-R7 has no weight) |
| `DEMO_genotype_pcs.csv` | 5 genotype principal components per hybrid |
| `DEMO_soil.csv` | sand, clay and organic matter per trial location |

Regions R1-R5 have trials; R6-R8 are untested and warmer, so the gap analysis has something to find.
