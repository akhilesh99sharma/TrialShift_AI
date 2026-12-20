# M0 Audit

## 1. Repository file tree

| File | Status |
| --- | --- |
| .gitignore | not modified |
| FUTURE_RESEARCH_ROADMAP.md | not modified |
| README.md | not modified |
| pyproject.toml | reused |
| requirements.lock.txt | reused |
| .kiro/specs/trialshift-ai/.config.kiro | not modified |
| .kiro/specs/trialshift-ai/design.md | not modified |
| .kiro/specs/trialshift-ai/requirements.md | not modified |
| .kiro/specs/trialshift-ai/tasks.md | not modified |
| .kiro/specs/trialshift-ai/tasks.meta.json | not modified |
| .kiro/steering/coding-conventions.md | not modified |
| .kiro/steering/data-provenance.md | not modified |
| .kiro/steering/scientific-standards.md | not modified |
| .kiro/steering/scope-boundaries.md | not modified |
| configs/allocation.yaml | reused |
| configs/base.yaml | reused |
| configs/climate_gap.yaml | reused |
| configs/data_sources.yaml | reused |
| configs/prediction.yaml | reused |
| configs/schema/config_schema.json | reused |
| configs/schema/manifest_schema.json | reused |
| data/processed/.gitkeep | not modified |
| data/raw/.gitkeep | not modified |
| docs/IP_REGISTER.md | not modified |
| docs/README_SOURCES.md | not modified |
| docs/RESEARCH_CONTRIBUTIONS.md | not modified |
| docs/TASK_TRACKER.md | not modified |
| docs/data_catalog.md | not modified |
| docs/decision_log.md | not modified |
| docs/limitations.md | not modified |
| docs/literature.md | not modified |
| docs/methodology.md | not modified |
| docs/source/Kiro_Master_prompt.md | not modified |
| docs/source/Kiro_Prompt.md | not modified |
| docs/source/Semlitz.extracted.md | not modified |
| docs/source/Semlitz.pptx | not modified |
| docs/source/project_brief.docx | not modified |
| docs/source/project_brief.extracted.md | not modified |
| notebooks/.gitkeep | not modified |
| outputs/.gitkeep | not modified |
| outputs/data_inventory.json | not modified |
| outputs/decision_log.jsonl | not modified |
| outputs/logs/af9db778-e8ef-4488-b5ba-cf11ce740c56.log | not modified |
| scripts/.gitkeep | reused |
| scripts/build_data_inventory.py | reused |
| scripts/record_m0_approvals.py | reused |
| scripts/run_audit.py | reused |
| src/trialshift/__init__.py | reused |
| src/trialshift/audit.py | reused |
| src/trialshift/cli.py | reused |
| src/trialshift/config.py | reused |
| src/trialshift/decision_gate.py | reused |
| src/trialshift/run_record.py | reused |
| src/trialshift/allocation/__init__.py | reused |
| src/trialshift/export/__init__.py | reused |
| src/trialshift/export/evidence.py | reused |
| src/trialshift/export/figures.py | reused |
| src/trialshift/export/manifest.py | reused |
| src/trialshift/export/writer.py | reused |
| src/trialshift/features/__init__.py | reused |
| src/trialshift/gap/__init__.py | reused |
| src/trialshift/ingest/__init__.py | reused |
| src/trialshift/prediction/__init__.py | reused |
| src/trialshift.egg-info/PKG-INFO | reused |
| src/trialshift.egg-info/SOURCES.txt | reused |
| src/trialshift.egg-info/dependency_links.txt | reused |
| src/trialshift.egg-info/top_level.txt | reused |
| tests/contract/__init__.py | reused |
| tests/fixtures/demo/.gitkeep | reused |
| tests/integration/__init__.py | reused |
| tests/property/__init__.py | reused |
| tests/unit/__init__.py | reused |
| tests/unit/test_audit.py | reused |
| tests/unit/test_config.py | reused |
| tests/unit/test_decision_gate.py | reused |
| tests/unit/test_export.py | reused |
| tests/unit/test_run_record.py | reused |
| web/.gitkeep | not modified |

## 2. Python environment

- Python version: 3.12.10
- Interpreter: E:\TrialShift_AI\.venv\Scripts\python.exe
- Packages:
  - attrs==26.1.0
  - certifi==2026.11.20
  - charset-normalizer==3.5.3
  - cloudpickle==3.1.3
  - colorama==0.4.6
  - contourpy==1.4.0
  - cycler==0.12.1
  - fonttools==4.69.1
  - formulaic==1.2.2
  - hypothesis==6.170.27
  - idna==3.20
  - iniconfig==2.3.1
  - interface_meta==2.0.1
  - joblib==1.6.0
  - jsonschema==4.26.0
  - jsonschema-specifications==2025.9.1
  - kiwisolver==1.5.1
  - matplotlib==3.11.2
  - narwhals==2.30.0
  - numpy==2.5.5
  - packaging==26.4
  - pandas==3.1.2
  - patsy==1.0.3
  - pillow==13.0.0
  - pip==26.3
  - pluggy==1.7.0
  - psutil==7.2.2
  - pyarrow==26.0.1
  - pygments==2.21.0
  - pyparsing==3.3.3
  - pytest==9.2.0
  - python-dateutil==4.0.0
  - pyyaml==6.0.4
  - referencing==0.37.0
  - requests==2.34.2
  - rpds-py==2026.9.1
  - scikit-learn==1.9.1
  - scipy==1.18.1
  - sortedcontainers==2.4.0
  - statsmodels==0.15.0
  - threadpoolctl==3.8.0
  - trialshift==0.1.0
  - typing_extensions==4.16.0
  - tzdata==2026.6
  - urllib3==2.8.0
  - wrapt==2.5.2

## 3. Available compute

- CPU cores: 8
- RAM (GB): 31.71
- Free disk (GB): 32.11
- GPU: no

## 4. Existing datasets

No existing datasets.

## 5. Existing documentation

- FUTURE_RESEARCH_ROADMAP.md
- README.md
- .kiro/specs/trialshift-ai/design.md
- .kiro/specs/trialshift-ai/requirements.md
- .kiro/specs/trialshift-ai/tasks.md
- .kiro/steering/coding-conventions.md
- .kiro/steering/data-provenance.md
- .kiro/steering/scientific-standards.md
- .kiro/steering/scope-boundaries.md
- docs/IP_REGISTER.md
- docs/README_SOURCES.md
- docs/RESEARCH_CONTRIBUTIONS.md
- docs/TASK_TRACKER.md
- docs/data_catalog.md
- docs/decision_log.md
- docs/limitations.md
- docs/literature.md
- docs/methodology.md
- docs/source/Kiro_Master_prompt.md
- docs/source/Kiro_Prompt.md
- docs/source/Semlitz.extracted.md
- docs/source/Semlitz.pptx
- docs/source/project_brief.docx
- docs/source/project_brief.extracted.md

## 6. Candidate datasets

Sizes are declared in configs/data_sources.yaml; unknown is treated as over the storage threshold.

| Dataset | Availability | Download GB | On-disk GB | CPU hours | Peak RAM GB | Flag |
| --- | --- | --- | --- | --- | --- | --- |
| g2f | verified (https://pmc.ncbi.nlm.nih.gov/articles/PMC12983533/, 2026-11-30) | 0.14 | 0.3 | 0.2 | 4 |  |
| weather | verified (https://www.earthdata.nasa.gov/data/catalog/ornl-cloud-daymet-daily-v4r1-2129-4.1, 2026-11-30) | 1.4 | 0.4 | 3 | 2 |  |
| climate_projection | verified (https://cirrus.ucsd.edu/~pierce/LOCA2/NAmer/, 2026-11-30) | 7.6 | 7.8 | 2 | 6 |  |
| nass | verified (https://www.nass.usda.gov/datasets, 2026-11-30) | 1.06 | 0.1 | 0.3 | 2 |  |
| soil | verified (https://data.cyverse.org/dav-anon/iplant/commons/cyverse_curated/GenomesToFields_GenotypeByEnvironment_PredictionCompetition_2025/Training_data/, 2026-11-30) | 0.0001 | 0.001 | 0.01 | 0.5 |  |
