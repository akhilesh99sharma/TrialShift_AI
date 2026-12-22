"""Task 21.6: prior-climate selector mechanics on synthetic data (no project data)."""
import numpy as np
import pandas as pd

from trialshift.siteselect.selector import RULE, run_selector


def _synthetic(persistent: bool):
    rng = np.random.default_rng(0)
    ids = [f"{i:05d}" for i in range(60)]
    base = rng.normal(0, 1, (60, 2))
    rows = []
    for y in range(2000, 2024):
        noise = rng.normal(0, 0.2 if persistent else 3.0, (60, 2))
        for i, r in enumerate(ids):
            rows.append({"region_id": r, "season_year": y, "a": base[i, 0] + noise[i, 0], "b": base[i, 1] + noise[i, 1]})
    feats = pd.DataFrame(rows)
    trial = feats[feats.region_id.isin(ids[:4])].assign(env_id=lambda d: d.region_id + "_" + d.season_year.astype(str))
    xy = pd.DataFrame({"x": np.arange(60.0), "y": np.zeros(60)}, index=ids)
    return feats, trial, {i: 1.0 for i in ids}, xy


def test_selector_uses_prior_seasons_and_beats_random_when_climate_persists():
    feats, trial, w, xy = _synthetic(True)
    t, s = run_selector(feats, trial, w, xy, ["a", "b"], seasons=range(2014, 2024), window=10, draws=50, seed=1,
                        min_wins=7)
    assert list(t.prior_seasons)[0] == "2004-2013" and len(t) == 10
    assert s["wins_vs_matched_random_median"] >= 7
    assert (t.realized_climate_reference <= t.prior_climate_selector + 1e-12).all()
    assert s["verdict"] in ("supported", "partly supported", "not supported")
    assert "7 of 10" in s["decision_rule"]


def test_future_season_values_do_not_change_the_prior_choice():
    feats, trial, w, xy = _synthetic(True)
    t1, _ = run_selector(feats, trial, w, xy, ["a", "b"], seasons=[2015], window=10, draws=5, seed=1, min_wins=1)
    f2 = feats.copy()
    f2.loc[f2.season_year >= 2015, ["a", "b"]] *= 5.0  # change season Y and later only
    t2, _ = run_selector(f2, trial, w, xy, ["a", "b"], seasons=[2015], window=10, draws=5, seed=1, min_wins=1)
    # same prior window -> the same standardization and the same chosen sites; only the realized score changes
    assert t1.prior_seasons.iloc[0] == t2.prior_seasons.iloc[0] == "2005-2014"
    assert t1.pcs_county_ids.iloc[0] == t2.pcs_county_ids.iloc[0]
    assert t1.prior_climate_selector.iloc[0] != t2.prior_climate_selector.iloc[0]
