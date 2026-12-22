# Private planning template (task 21.5)

Use `scripts/plan_trials.py` (offline). Copy these files into the private directory
(`TRIALSHIFT_PRIVATE_DIR`, default `%USERPROFILE%\TrialShift_private`) with `plan_trials.py init`. Never put real
sites in the repository.

## sites.csv columns (`sites_template.csv`)

Required (Requirement 47.2):

| Column | Meaning and unit |
|---|---|
| site_id | your own ID; unique |
| location_ref | `cell:<climate cell id>`, `boundary:<id>` or `latlon:<lat>,<lon>` (decimal degrees, latitude first). Used only in the CSV export; never in the brief or the log |
| season | year, e.g. 2027 |
| host_approval | `yes`, `no` or blank (blank = needs review). A known station is not a host until you record `yes` |
| maturity_range | relative maturity range, e.g. `100-105` |
| irrigated | `yes` or `no` |
| usable_area_ha | hectares (not acres) |
| plot_capacity | number of plots the site can take |
| cost | hypothetical cost units, not currency |
| base_travel_min | crew travel minutes for one visit |
| must_keep | `yes` locks the site |
| exclusions | semicolon list: `all`, or a target name (`current market`, `heat`, `future scenario`) the site must not be used for |
| data_source | where the row came from |

Optional: `host_approval_date` (information dated after the planning date is not read), `returning`, `suits_stress`
(e.g. `drought;heat`), `planting_doy_first`, `planting_doy_last`, `equipment_ok`, `crew_ok`, `field_inspected`,
`ops_signoff` (all three of approval, inspection and sign-off are needed for "confirmed trial site"),
`climate_cell`, `decision`, and climate values `gdd`, `precip_mm`, `heat_days` (or a `climate_cells.csv`).

Other files in the same folder: `targets.csv` (`target_id`, `scenario` = current/heat/future, `gdd`, `precip_mm`,
`heat_days`, `weight`), `existing.csv` (existing trial sites with the same climate columns), `current_plan.csv`
(`site_id`), `weather_seasons.csv` (`season`, `climate_cell`, climate values; for weather sensitivity),
`yield.csv` and `genotypes.csv` (optional, recognised and counted, not used for ranking).

`fictional_example/` is a complete FICTIONAL example. Every row is invented.
