"""Task 4.7 (W1.22, Req 6.1, 7.6): an expensive candidate wins under unit costs and loses under cost weighting."""
import numpy as np
import pandas as pd
from trialshift.allocation import forward as fw
from trialshift.allocation.baselines import MIN_RANDOM_SEEDS
from trialshift.allocation.greedy import CoverageProblem

SEEDS = list(range(MIN_RANDOM_SEEDS))
IDS = ("cheap_a", "cheap_b", "expensive")


def _study():
    # Two equally weighted targets, base distance 4. "expensive" closes both gaps (gain 4);
    # each cheap candidate closes one gap by 2 (gain 1).
    w = np.array([0.5, 0.5])
    base = np.array([4.0, 4.0])
    dist = np.array([[2.0, 4.0], [4.0, 2.0], [0.0, 0.0]])
    p = CoverageProblem(IDS, np.ones(3), w, base, dist)
    return fw.PathwayStudy("p", IDS, pd.DataFrame({"region_id": list(IDS)}), p, p, {i: "S" for i in IDS},
                           float(w @ base), {i: j for j, i in enumerate(IDS)}, 2)


def test_expensive_candidate_wins_unit_cost_and_loses_under_cost_weighting():
    pw = _study()
    unit = fw.run_equal_cost(pw, [1], SEEDS)[1]
    mult = {"cheap_a": 1.0, "cheap_b": 1.0, "expensive": 10.0}
    weighted = fw.Cell(pw, "high", 1.0, 2.0, mult, SEEDS, "cost weighted")
    assert unit.greedy.selected == ["expensive"]
    assert "expensive" not in weighted.greedy.selected
    assert set(weighted.greedy.selected) == {"cheap_a", "cheap_b"}
    assert unit.greedy.selected != weighted.greedy.selected
    assert weighted.greedy.total_cost <= weighted.budget
