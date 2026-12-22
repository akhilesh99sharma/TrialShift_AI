"""A11 regression: the production-weight period is separate from the weather period (closeout 2026-12-21)."""
import inspect
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from trialshift.siteselect import selector as S

ROOT = Path(__file__).resolve().parents[2]
NASS = ROOT / "data/processed/nass_county_corn.parquet"


def test_weight_years_default_keeps_recorded_behaviour():
    assert inspect.signature(S.season_tables).parameters["weight_years"].default is None


def test_production_weights_use_only_the_requested_years(tmp_path):
    d = tmp_path / "data/processed"
    d.mkdir(parents=True)
    pd.DataFrame({"fips": ["1", "1", "1", "2", "2"], "year": [2000, 2014, 2020, 2000, 2020],
                  "production_mg": [10.0, 20.0, 300.0, 5.0, np.nan]}).to_parquet(d / "nass_county_corn.parquet")
    early = S.production_weights(tmp_path, (1995, 2014))
    late = S.production_weights(tmp_path, (1995, 2023))
    assert early == {"1": 15.0, "2": 5.0}
    assert late == {"1": 110.0, "2": 5.0}          # a missing year is skipped, not zero
    assert S.production_weights(tmp_path, (1995, 2014), ["2", "9"]) == {"2": 5.0}


@pytest.mark.skipif(not NASS.is_file(), reason="processed NASS table not present")
def test_recorded_a11_weights_differ_from_original_baseline_weights():
    n = pd.read_parquet(NASS)
    ids = sorted(pd.read_parquet(ROOT / "data/processed/study_counties.parquet")["fips"].astype(str))[:997]
    a = S.production_weights(ROOT, (1995, 2023), ids)
    b = S.production_weights(ROOT, (1995, 2014), ids)
    ks = sorted(set(a) & set(b))
    va = np.array([a[k] for k in ks]); vb = np.array([b[k] for k in ks])
    assert not np.allclose(va / va.sum(), vb / vb.sum())
