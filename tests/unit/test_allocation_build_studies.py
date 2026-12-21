"""Parity of forward.build_studies with the setup runner.run performs (task 4.2, Req 6.1)."""
from pathlib import Path
import numpy as np
import pytest
from trialshift.allocation import forward as fw
from trialshift.config import load_config
from trialshift.features import baseline as bl
from trialshift.features import covariates as cov
from trialshift.gap import inputs as gi
from trialshift.gap import pipeline as pl
from trialshift.gap.runner import _clean_weights

ROOT = Path(__file__).resolve().parents[2]


def _setup(smoke):
    gap_cfg = load_config("climate_gap")
    spec = bl.baseline_spec(gap_cfg)
    covs = cov.covariate_settings(gap_cfg)["covariates"]
    inp = gi.load_demo() if smoke else gi.load_real(ROOT, (spec.start_year, spec.end_year))
    tables = pl.build_tables(inp, gap_cfg)
    regions = inp.regions
    raw_weights = _clean_weights(regions)
    state_of = {r: s for r, s in zip(regions["region_id"], regions["state"])}
    return tables, covs, raw_weights, state_of


def _runner_path(tables, covs, raw_weights, state_of):
    """The loop body of runner.run, verbatim."""
    trial_pts = tables.trial[covs].to_numpy(dtype=float)
    studies = {}
    for pth in sorted({k[0] for k in tables.scenarios}):
        ens = fw.ensemble_table(tables.scenarios, pth, covs)
        studies[pth] = fw.build_pathway(pth, ens, trial_pts, covs, raw_weights, state_of)
    return studies


def _assert_parity(args):
    got, want = fw.build_studies(*args), _runner_path(*args)
    assert got and list(got) == list(want)
    for pth, a in got.items():
        b = want[pth]
        assert a.ids == b.ids and a.problem.candidate_ids == b.problem.candidate_ids
        np.testing.assert_array_equal(a.problem.weights, b.problem.weights)
        np.testing.assert_array_equal(a.problem.base_distance, b.problem.base_distance)
        np.testing.assert_array_equal(a.raw_problem.weights, b.raw_problem.weights)
        assert a.baseline_weighted_distance == b.baseline_weighted_distance
        assert a.strata == b.strata and a.index == b.index and a.n_targets == b.n_targets


def test_build_studies_matches_runner_path_demo():
    _assert_parity(_setup(True))


def test_build_studies_matches_runner_path_real():
    try:
        args = _setup(False)
    except Exception as exc:  # real inputs absent or restricted
        pytest.skip(f"real inputs unavailable: {exc}")
    _assert_parity(args)
