"""Loader for the synthetic DEMO fixture used by ``--smoke`` runs (Requirement 15.8).

The files under ``tests/fixtures/demo/`` are invented. Anything computed from them is
ILLUSTRATIVE and must never reach ``outputs/showcase/``. The loader returns tables in the
same column conventions the real adapters produce (monthly ``tmax_mean``, ``tmin_mean``,
``precip_total`` per entity, year, month).
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional, Union

import pandas as pd

PathLike = Union[str, Path]

EVIDENCE_LABEL = "ILLUSTRATIVE"
DEFAULT_DIR = Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "demo"

DEMO_FILES: Dict[str, str] = {
    "trials": "DEMO_trials.csv",                       # hybrid, location, year, yield_mg_ha
    "environments": "DEMO_trial_environments.csv",     # location_year, lat, lon, planting_date
    "climate_trials": "DEMO_climate_trials_monthly.csv",
    "climate_regions": "DEMO_climate_regions_monthly.csv",
    "climate_projections": "DEMO_climate_projections_monthly.csv",
    "region_weights": "DEMO_region_weights.csv",
    "genotype_pcs": "DEMO_genotype_pcs.csv",
    "soil": "DEMO_soil.csv",
}


def demo_dir(path: Optional[PathLike] = None) -> Path:
    return Path(path) if path is not None else DEFAULT_DIR


def load_demo(path: Optional[PathLike] = None) -> Dict[str, pd.DataFrame]:
    """Read every DEMO table; raises FileNotFoundError naming a missing file."""
    base = demo_dir(path)
    out: Dict[str, pd.DataFrame] = {}
    for key, fname in DEMO_FILES.items():
        f = base / fname
        if not f.is_file():
            raise FileNotFoundError(f"DEMO fixture file missing: {f}")
        out[key] = pd.read_csv(f)
    return out


def write_demo_parquet(out_dir: PathLike, path: Optional[PathLike] = None,
                       run_record: object = None) -> Dict[str, str]:
    """Write the DEMO tables as ``DEMO_<name>.parquet`` into ``out_dir`` (a smoke directory).

    Returns {table: path}. Callers must pass a scratch directory, never ``data/processed``.
    """
    from .sources import write_parquet

    paths: Dict[str, str] = {}
    for key, df in load_demo(path).items():
        paths[key] = str(write_parquet(df, Path(out_dir) / f"DEMO_{key}.parquet", run_record))
    return paths
