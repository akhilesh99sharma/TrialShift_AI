import pytest

from trialshift.allocation.retrospective import (
    OutcomeNotRevealedError, SelectionBenefit, evaluate_on_panel, make_panels,
    obs_key, run_retrospective, withhold_outcomes)
from trialshift.run_record import RunRecord


def synth(years=(2020, 2021, 2022), sites=("A", "B"), genos=("g1", "g2")):
    return [dict(genotype=g, site=s, year=y, outcome=float(i + 1))
            for i, (g, s, y) in enumerate((g, s, y) for g in genos for s in sites for y in years)]


def evaluator(revealed, truth):
    mean = sum(o["outcome"] for o in revealed) / len(revealed) if revealed else 0.0
    rmse = (sum((o["outcome"] - mean) ** 2 for o in truth) / len(truth)) ** 0.5
    return {"rmse": rmse, "n_train": len(revealed)}


def test_panels_disjoint_and_recorded(tmp_path):
    rec = RunRecord(output_dir=str(tmp_path))
    p = make_panels(synth(), rec)
    assert p.identifiable
    assert not {obs_key(o) for o in p.selection} & {obs_key(o) for o in p.evaluation}
    assert {o["year"] for o in p.evaluation} == {2022}
    d = rec.notes["retrospective_panels"]
    assert d["n_selection"] == 8 and d["n_evaluation"] == 4


def test_site_year_split_configurable():
    p = make_panels(synth(), split_by="site_year", selection_groups=[("A", 2020)], evaluation_groups=[("B", 2021)])
    assert p.identifiable and len(p.selection) == 2 and len(p.evaluation) == 2


@pytest.mark.parametrize("kwargs,reason", [
    (dict(observations=[]), "only 0"),
    (dict(observations=synth(years=(2020,))), "only 1"),
    (dict(observations=synth(), selection_groups=[2020], evaluation_groups=[]), "Evaluation_Panel is empty"),
    (dict(observations=synth(), selection_groups=[], evaluation_groups=[2021]), "Selection_Panel is empty"),
    (dict(observations=synth(), selection_groups=[2020, 2021], evaluation_groups=[2021]), "disjoint"),
])
def test_not_identifiable(kwargs, reason, tmp_path):
    rec = RunRecord(output_dir=str(tmp_path))
    p = make_panels(run_record=rec, **kwargs)
    assert p.benefit is SelectionBenefit.NOT_IDENTIFIABLE and reason in p.reason
    r = run_retrospective(p, {"s": lambda v, b: []}, {}, 1, evaluator, rec)
    assert r.benefit is SelectionBenefit.NOT_IDENTIFIABLE and not r.results


def test_no_observed_evaluation_outcomes():
    obs = synth()
    for o in obs:
        if o["year"] == 2022:
            o["outcome"] = None
    assert "no observed" in make_panels(obs).reason


def test_withhold_until_reveal():
    p = make_panels(synth())
    v = withhold_outcomes(p.selection)
    item = v.items[0]
    with pytest.raises(OutcomeNotRevealedError):
        v.outcomes(item)
    v.reveal(item)
    assert len(v.outcomes(item)) == 2


def test_evaluation_excludes_unobserved_and_predicted():
    obs = synth()
    for o in obs:
        if o["year"] == 2022 and o["genotype"] == "g1":
            o["outcome"] = None
        elif o["year"] == 2022 and o["site"] == "A":
            o["outcome_source"] = "predicted"
    p = make_panels(obs)
    seen = {}
    def ev(revealed, truth):
        seen["truth"] = truth
        return {}
    v = withhold_outcomes(p.selection)
    m = evaluate_on_panel([v.items[0]], p.evaluation, ev, v)
    assert [obs_key(o) for o in seen["truth"]] == [("g2", "B", 2022)]
    assert m["evaluation_sample_size"] == 1


def test_overspender_rejected_others_kept(tmp_path):
    rec = RunRecord(output_dir=str(tmp_path))
    p = make_panels(synth(), rec)
    costs = {("A", 2020): 2, ("B", 2020): 2, ("A", 2021): 2, ("B", 2021): 2}
    strategies = {
        "ok": lambda v, b: [("A", 2020), ("B", 2020)],
        "greedy_over": lambda v, b: v.items,
    }
    r = run_retrospective(p, strategies, costs, 5, evaluator, rec)
    assert list(r.results) == ["ok"] and r.results["ok"]["n_train"] == 4
    assert r.results["ok"]["evaluation_sample_size"] == 4
    assert r.rejected["greedy_over"]["overspend"] == 3
    assert "greedy_over" in r.rejected["greedy_over"]["error"]


def test_requires_recorded_panels(tmp_path):
    p = make_panels(synth())  # not recorded
    with pytest.raises(RuntimeError):
        run_retrospective(p, {}, {}, 1, evaluator, RunRecord(output_dir=str(tmp_path)))
