"""Task 21.4: hard feasibility constraints, kept separate from ranking (Requirements 45.1, 45.2, 46.1).

Each candidate is checked against each hard constraint and gets ``pass``, ``fail`` or ``needs review``.
An unknown value (missing, or recorded after the planning date) is ``needs review``; it is never
treated as a pass. Only candidates whose overall status is ``pass`` can enter the ranking in
``portfolio.plan_portfolio``. Ranking never changes a constraint status.

Information dated after the planning date is never read: ``as_of`` drops every attribute whose
``<attribute>_date`` is later than the cutoff before any check runs.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence

import pandas as pd

PASS, FAIL, REVIEW = "pass", "fail", "needs review"
#: Hard constraints of Requirement 45.1, in report order.
HARD = ("permission", "maturity_zone", "water_treatment", "planting_window", "min_area", "equipment", "crew")


@dataclass
class Target:
    """What the plan is for. ``water_treatment`` is ``rainfed`` or ``irrigated``; ``stress`` names the
    target condition (for example ``drought``, ``heat`` or ``current market``)."""
    name: str
    maturity_zones: Sequence[str]
    water_treatment: str
    stress: str
    planting_window: tuple            # (first day of year, last day of year)
    min_area_ha: float
    planning_date: str                # ISO date; information after this date is not read


@dataclass
class ConstraintTable:
    status: pd.DataFrame              # site_id x HARD plus "overall"
    reasons: Dict[str, List[str]] = field(default_factory=dict)

    def eligible(self) -> List[str]:
        return self.status.index[self.status["overall"] == PASS].tolist()

    def needs_review(self) -> List[str]:
        return self.status.index[self.status["overall"] == REVIEW].tolist()

    def failed(self) -> List[str]:
        return self.status.index[self.status["overall"] == FAIL].tolist()


ATTRS = ("host_approval", "maturity_zone", "irrigated", "suits_stress", "planting_doy_first",
         "planting_doy_last", "usable_area_ha", "equipment_ok", "crew_ok")


def as_of(candidates: pd.DataFrame, planning_date: str) -> pd.DataFrame:
    """Blank every attribute whose ``<attr>_date`` is after ``planning_date`` (it was not known then)."""
    out = candidates.copy()
    cut = pd.Timestamp(planning_date)
    for a in ATTRS:
        dc = f"{a}_date"
        if a in out.columns and dc in out.columns:
            late = pd.to_datetime(out[dc], errors="coerce") > cut
            out[a] = out[a].astype(object).where(~late, None)
    return out


def _missing(v: Any) -> bool:
    return v is None or (isinstance(v, float) and pd.isna(v)) or (isinstance(v, str) and v.strip() == "") or \
        v is pd.NA


def _truthy(v: Any) -> Optional[bool]:
    if _missing(v):
        return None
    if isinstance(v, str):
        s = v.strip().lower()
        if s in ("yes", "true", "1", "approved", "y"):
            return True
        if s in ("no", "false", "0", "refused", "revoked", "n"):
            return False
        return None
    return bool(v)


def check_constraints(candidates: pd.DataFrame, target: Target) -> ConstraintTable:
    """Evaluate the hard constraints for every candidate (indexed by ``site_id``)."""
    cand = as_of(candidates, target.planning_date).set_index("site_id")
    rows, reasons = {}, {}
    for sid, r in cand.iterrows():
        st: Dict[str, str] = {}
        why: List[str] = []

        def put(name: str, ok: Optional[bool], text: str) -> None:
            st[name] = REVIEW if ok is None else (PASS if ok else FAIL)
            if ok is not True:
                why.append(f"{name}: {text if ok is False else 'unknown, needs review'}")

        put("permission", _truthy(r.get("host_approval")), "no host approval")
        mz = r.get("maturity_zone")
        put("maturity_zone", None if _missing(mz) else str(mz) in set(map(str, target.maturity_zones)),
            f"maturity zone {mz} outside {list(target.maturity_zones)}")
        irr = _truthy(r.get("irrigated"))
        ok_w = None if irr is None else (irr == (target.water_treatment == "irrigated"))
        suits = r.get("suits_stress")
        if ok_w and target.stress == "drought" and target.water_treatment == "rainfed" and not _missing(suits):
            tags = {t.strip().lower() for t in str(suits).split(";") if t.strip()}
            if tags and "drought" not in tags:
                ok_w = False  # suits only heat (or other stresses): not a rainfed drought site (Req 45.2)
        put("water_treatment", ok_w, f"treatment or stress does not match a {target.water_treatment} "
                                     f"{target.stress} target")
        a, b = r.get("planting_doy_first"), r.get("planting_doy_last")
        ok_p = None if (_missing(a) or _missing(b)) else \
            (float(a) <= target.planting_window[1] and float(b) >= target.planting_window[0])
        put("planting_window", ok_p, "planting window does not overlap the target window")
        ua = r.get("usable_area_ha")
        put("min_area", None if _missing(ua) else float(ua) >= target.min_area_ha,
            f"usable area below {target.min_area_ha} ha")
        put("equipment", _truthy(r.get("equipment_ok")), "equipment not available")
        put("crew", _truthy(r.get("crew_ok")), "crew not available")
        vals = set(st.values())
        st["overall"] = FAIL if FAIL in vals else (REVIEW if REVIEW in vals else PASS)
        rows[sid] = st
        reasons[sid] = why
    status = pd.DataFrame.from_dict(rows, orient="index", columns=[*HARD, "overall"])
    status.index.name = "site_id"
    return ConstraintTable(status, reasons)
