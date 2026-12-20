"""Candidate_Pool of feasible options of exactly one Decision_Unit (Req 12.1-12.3)."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from trialshift.allocation.validation import validate_decision_unit

DEFAULT_FEASIBILITY_RULE = "all_options_in_historical_network"


@dataclass(frozen=True)
class CandidatePool:
    decision_unit: str
    candidates: tuple[Mapping[str, Any], ...]
    feasibility_rule: str
    excluded_ids: tuple[str, ...] = field(default_factory=tuple)

    @property
    def ids(self) -> list[str]:
        return [str(c["candidate_id"]) for c in self.candidates]

    def record(self) -> dict[str, Any]:
        """Run_Record entry: one decision unit and the feasibility rule used."""
        return {
            "decision_unit": self.decision_unit,
            "feasibility_rule": self.feasibility_rule,
            "n_candidates": len(self.candidates),
            "n_excluded": len(self.excluded_ids),
        }


def build(decision_unit: Any, feasibility_cfg: Mapping[str, Any] | None = None,
          candidates: Sequence[Mapping[str, Any]] = ()) -> CandidatePool:
    """Validate the Decision_Unit (before any computation) and build a sorted pool.

    feasibility_cfg: optional ``rule`` (name, recorded) and ``required_fields``
    (a candidate lacking any, or with None/NaN, is infeasible). Candidates need a
    unique ``candidate_id``. Raises InvalidDecisionUnitError on a bad unit.
    """
    unit = validate_decision_unit(decision_unit)
    cfg = feasibility_cfg or {}
    rule = str(cfg.get("rule", DEFAULT_FEASIBILITY_RULE))
    required = list(cfg.get("required_fields", []))
    feasible, excluded, seen = [], [], set()
    for c in candidates:
        if "candidate_id" not in c:
            raise ValueError("candidate missing 'candidate_id'")
        cid = str(c["candidate_id"])
        if cid in seen:
            raise ValueError(f"duplicate candidate_id {cid!r}")
        seen.add(cid)
        ok = all(c.get(f) is not None and c.get(f) == c.get(f) for f in required)
        (feasible if ok else excluded).append(c)
    feasible.sort(key=lambda c: str(c["candidate_id"]))
    return CandidatePool(unit, tuple(feasible), rule, tuple(sorted(str(c["candidate_id"]) for c in excluded)))
