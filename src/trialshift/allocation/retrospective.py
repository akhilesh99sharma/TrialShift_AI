"""Retrospective validation of selection (Req 13, 12.14).

Observations are dicts with ``genotype``, ``site``, ``year`` and ``outcome``
(``None``/NaN = unobserved; ``outcome_source == "predicted"`` = model output,
never ground truth). The decision unit exposed to strategies is ``(site, year)``.
"""
from __future__ import annotations

import enum
import logging
import math
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from trialshift.allocation.cost_guard import BudgetExceededError, enforce_budget

logger = logging.getLogger(__name__)

OBS_KEY_FIELDS = ("genotype", "site", "year")
SPLIT_BY = ("year", "site_year", "site")


class OutcomeNotRevealedError(RuntimeError):
    """Raised when a Selection_Panel outcome is read before it was revealed."""


class SelectionBenefit(enum.Enum):
    IDENTIFIABLE = "identifiable"
    NOT_IDENTIFIABLE = "not identifiable"


def obs_key(o: Mapping) -> Tuple:
    return tuple(o[f] for f in OBS_KEY_FIELDS)


def _group(o: Mapping, by: str):
    if by == "year":
        return o["year"]
    if by == "site":
        return o["site"]
    return (o["site"], o["year"])


def is_observed(o: Mapping) -> bool:
    """True only for measured outcomes; unobserved and model-predicted are excluded."""
    v = o.get("outcome")
    if v is None or isinstance(v, bool):
        return False
    try:
        if not math.isfinite(float(v)):
            return False
    except (TypeError, ValueError):
        return False
    return str(o.get("outcome_source", "observed")).lower() not in ("predicted", "imputed", "model")


@dataclass(frozen=True)
class Panels:
    benefit: SelectionBenefit
    reason: Optional[str]
    split_by: str
    selection: Tuple[dict, ...] = ()
    evaluation: Tuple[dict, ...] = ()

    @property
    def identifiable(self) -> bool:
        return self.benefit is SelectionBenefit.IDENTIFIABLE

    def definition(self) -> Dict[str, Any]:
        return {
            "split_by": self.split_by,
            "benefit": self.benefit.value,
            "reason": self.reason,
            "selection_panel": sorted(map(list, (obs_key(o) for o in self.selection)), key=str),
            "evaluation_panel": sorted(map(list, (obs_key(o) for o in self.evaluation)), key=str),
            "n_selection": len(self.selection),
            "n_evaluation": len(self.evaluation),
        }


def _not_identifiable(reason: str, by: str, sel=(), ev=()) -> Panels:
    logger.warning("Selection benefit not identifiable: %s", reason)
    return Panels(SelectionBenefit.NOT_IDENTIFIABLE, reason, by, tuple(sel), tuple(ev))


def make_panels(
    observations: Iterable[Mapping],
    run_record=None,
    split_by: str = "year",
    selection_groups: Optional[Sequence] = None,
    evaluation_groups: Optional[Sequence] = None,
) -> Panels:
    """Build disjoint panels by assigning whole groups (year, site or site-year)
    to one panel. Without explicit groups, the latest group is the Evaluation_Panel
    and the rest the Selection_Panel. Both definitions are written to
    ``run_record.notes['retrospective_panels']`` before any strategy runs.
    """
    if split_by not in SPLIT_BY:
        raise ValueError(f"split_by must be one of {SPLIT_BY}, got {split_by!r}")
    obs = [dict(o) for o in observations]
    groups = sorted({_group(o, split_by) for o in obs}, key=str)
    if selection_groups is None and evaluation_groups is None:
        if len(groups) < 2:
            panels = _not_identifiable(
                f"panels cannot be made disjoint: only {len(groups)} {split_by} group(s) available", split_by)
            return _record(panels, run_record)
        ordered = sorted(groups)
        evaluation_groups, selection_groups = [ordered[-1]], ordered[:-1]
    else:
        selection_groups = list(selection_groups or [])
        evaluation_groups = list(evaluation_groups or [])
        both = set(selection_groups) & set(evaluation_groups)
        if both:
            panels = _not_identifiable(
                f"panels cannot be made disjoint: {split_by} groups {sorted(both, key=str)} are in both panels", split_by)
            return _record(panels, run_record)
    sg, eg = set(selection_groups), set(evaluation_groups)
    sel = [o for o in obs if _group(o, split_by) in sg]
    ev = [o for o in obs if _group(o, split_by) in eg]
    shared = {obs_key(o) for o in sel} & {obs_key(o) for o in ev}
    if shared:
        panels = _not_identifiable(
            f"panels share {len(shared)} observation(s) (genotype, site, year)", split_by, sel, ev)
    elif not sel:
        panels = _not_identifiable("Selection_Panel is empty", split_by, sel, ev)
    elif not ev:
        panels = _not_identifiable("Evaluation_Panel is empty", split_by, sel, ev)
    elif not any(is_observed(o) for o in ev):
        panels = _not_identifiable("Evaluation_Panel has no observed outcomes", split_by, sel, ev)
    else:
        panels = Panels(SelectionBenefit.IDENTIFIABLE, None, split_by, tuple(sel), tuple(ev))
    return _record(panels, run_record)


def _record(panels: Panels, run_record) -> Panels:
    if run_record is not None:
        run_record.notes["retrospective_panels"] = panels.definition()
    return panels


class OutcomeView:
    """Selection_Panel view keyed by decision unit ``(site, year)``; outcomes are
    hidden until ``reveal(item)``."""

    def __init__(self, selection_panel: Iterable[Mapping]):
        self._by_item: Dict[Tuple, List[dict]] = {}
        for o in selection_panel:
            self._by_item.setdefault((o["site"], o["year"]), []).append(dict(o))
        self._revealed: set = set()

    @property
    def items(self) -> List[Tuple]:
        return sorted(self._by_item, key=str)

    @property
    def revealed_items(self) -> List[Tuple]:
        return sorted(self._revealed, key=str)

    def reveal(self, item) -> None:
        if item not in self._by_item:
            raise KeyError(f"Item {item!r} is not in the Selection_Panel")
        self._revealed.add(item)

    def outcomes(self, item) -> List[dict]:
        if item not in self._by_item:
            raise KeyError(f"Item {item!r} is not in the Selection_Panel")
        if item not in self._revealed:
            raise OutcomeNotRevealedError(f"Outcome of {item!r} has not been revealed (select it first)")
        return [dict(o) for o in self._by_item[item]]

    def revealed_observations(self) -> List[dict]:
        return [o for i in self.revealed_items for o in self.outcomes(i)]


def withhold_outcomes(selection_panel: Iterable[Mapping]) -> OutcomeView:
    return OutcomeView(selection_panel)


def evaluate_on_panel(
    selection: Iterable,
    evaluation_panel: Iterable[Mapping],
    evaluator: Callable[[List[dict], List[dict]], Mapping[str, Any]],
    view: OutcomeView,
) -> Dict[str, Any]:
    """Reveal the selected items, then call ``evaluator(revealed_selection_obs,
    observed_evaluation_obs)``. Only observed outcomes reach the evaluator as
    ground truth; unobserved or model-predicted rows are dropped."""
    for item in selection:
        view.reveal(item)
    truth = [dict(o) for o in evaluation_panel if is_observed(o)]
    if not truth:
        raise ValueError("Evaluation_Panel has no observed outcomes")
    revealed = [o for o in view.revealed_observations() if is_observed(o)]
    metrics = dict(evaluator(revealed, truth))
    metrics["evaluation_sample_size"] = len(truth)
    return metrics


@dataclass
class RetrospectiveResult:
    benefit: SelectionBenefit
    reason: Optional[str] = None
    results: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    rejected: Dict[str, Dict[str, Any]] = field(default_factory=dict)


def run_retrospective(
    panels: Panels,
    strategies: Mapping[str, Callable[[OutcomeView, float], Iterable]],
    costs: Mapping,
    budget: float,
    evaluator: Callable[[List[dict], List[dict]], Mapping[str, Any]],
    run_record=None,
) -> RetrospectiveResult:
    """Run every strategy on the same pool, costs and budget. Overspending
    strategies are rejected (error recorded, overspend reported); others are kept.
    No estimate is produced when the panels are not identifiable."""
    if not panels.identifiable:
        return RetrospectiveResult(SelectionBenefit.NOT_IDENTIFIABLE, panels.reason)
    if run_record is not None and "retrospective_panels" not in run_record.notes:
        raise RuntimeError("Panel definitions must be recorded in the RunRecord before strategies run")
    out = RetrospectiveResult(SelectionBenefit.IDENTIFIABLE)
    for name, strategy in strategies.items():
        view = withhold_outcomes(panels.selection)
        selected = list(strategy(view, budget))
        try:
            spent = enforce_budget(name, selected, budget, costs)
        except BudgetExceededError as e:
            out.rejected[name] = {"error": str(e), "budget": budget, "cost": e.amount,
                                  "overspend": e.amount - budget}
            continue
        metrics = evaluate_on_panel(selected, panels.evaluation, evaluator, view)
        metrics.update(cost=spent, budget=budget, selected=[list(i) for i in selected])
        out.results[name] = metrics
    return out
