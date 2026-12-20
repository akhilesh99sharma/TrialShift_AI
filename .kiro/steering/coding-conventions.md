---
inclusion: always
---

# Coding conventions

- Language: Python (version detected in task 1.1). Package `src/trialshift/`. Environment pinned in `requirements.lock.txt` with exact versions; `pyproject.toml` holds pytest config and the markers `integration` and `smoke`.
- No hardcoded research parameters (seeds, thresholds, scenarios, budgets, costs, units, CRS). Read them from `configs/` through `trialshift.config.load_config`. A missing or invalid key stops the run before analysis and names the key.
- Every stochastic step uses a seed from config. Identical config, inputs and environment give identical numeric output.
- One CLI entry point per analysis under `scripts/` (climate gap, prediction, allocation), each independent, each with `--smoke` (under 10 minutes on the DEMO fixture), exit code 0 on success and non-zero on failure.
- Every run writes a Run_Record (run_id, config, seeds, Python and package versions, sha256 of each input and output, status, log path) and a log named with the run_id. Failed runs write `status="failed"` with the cause.
- Intermediate tables are Parquet. Exports are CSV, JSON or GeoJSON; figures are SVG or PDF plus PNG at 300 dpi or more.
- Every exported artifact carries a Manifest (13 fields) and an Evidence_Label. Writes validate first, stage to a temp path and rename atomically. Metric payloads require `status == "computed"`.
- Use absolute paths in tooling. Write files as UTF-8. Do not add new dependencies without need.
- Tests: pytest under `tests/{unit,property,contract,integration}`. Property tests use Hypothesis with at least 100 examples and carry the tag `Feature: trialshift-ai, Property {n}: {title}`. Tests must not hardcode result values as evidence.
- Git is local only. Commit small, reviewable changes. Never add a remote or push.
- Do not delete or rewrite working code without a Decision_Log entry naming the file and reason.
