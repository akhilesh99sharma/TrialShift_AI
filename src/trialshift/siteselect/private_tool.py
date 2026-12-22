"""Task 21.5: offline private planning tool (Requirements 47 and 48).

A coordinator imports a CSV of current sites and potential hosts, picks a season, a target and a budget,
and gets a "Current plan", a "Proposed plan" and a "Backup" side by side, a one-page printable brief and a
CSV. Everything runs on the local machine. Nothing is sent anywhere.

Privacy rules, enforced in code:

* Inputs, outputs and the decision log live under the private directory (env ``TRIALSHIFT_PRIVATE_DIR``,
  default ``%USERPROFILE%/TrialShift_private``). A private directory inside the repository is refused, and
  every write goes through :func:`_safe_write`, which refuses any path outside the private directory.
* Exact locations (``location_ref``) appear only in the exported CSV. They never appear in the brief, the
  decision log, console messages or any link. The brief contains no links.
* Output about the Fictional_Fixture is labelled FICTIONAL in the brief, the CSV and the log.

The planning maths is the Phase 5 portfolio code (``portfolio.plan_portfolio``) and constraint code
(``constraints.check_constraints``); this module only reads, validates, compares and reports. Costs are
hypothetical units, never currency. Climate comes from a grid cell: two fields in one cell share one
climate signal and only soil or operations can tell them apart.
"""
from __future__ import annotations

import dataclasses
import hashlib
import html
import json
import os
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist

from trialshift.allocation.greedy import standardize
from trialshift.siteselect import EVIDENCE_LEVELS
from trialshift.siteselect.constraints import FAIL, PASS, REVIEW, ConstraintTable, Target, as_of, check_constraints
from trialshift.siteselect.portfolio import (INFEASIBLE, NO_BUDGET, NO_FEASIBLE, OK, PlanResult, _cell_vectors,
                                             backup, evaluate_selection, plan_portfolio)

REPO = Path(__file__).resolve().parents[3]
TEMPLATE_DIR = REPO / "templates" / "private_planning"
COVARIATES = ["gdd", "precip_mm", "heat_days"]
#: Required template columns (Requirement 47.2). ``location_ref`` is ``cell:<id>``, ``latlon:<lat>,<lon>`` or
#: ``boundary:<id>``.
REQUIRED = ["site_id", "location_ref", "season", "host_approval", "maturity_range", "irrigated", "usable_area_ha",
            "plot_capacity", "cost", "base_travel_min", "must_keep", "exclusions", "data_source"]
#: Optional columns the constraint code and the climate lookup can use.
OPTIONAL = ["host_approval_date", "returning", "suits_stress", "planting_doy_first", "planting_doy_last",
            "equipment_ok", "crew_ok", "field_inspected", "ops_signoff", "climate_cell", "decision", *COVARIATES]
TARGET_NAMES = {"current": "current market", "heat": "heat near flowering", "future": "future scenario"}
#: A target condition counts as gained (lost) when its standardized distance to the nearest site falls (rises)
#: by more than this many standard deviations between two plans.
CONDITION_TOL_SD = 0.25
LAT_MAX, LON_MAX = 90, 180            # valid decimal-degree ranges
SEASON_MIN, SEASON_MAX = 1990, 2100   # plausible season years for input validation
DEFAULT_WINDOW = (110, 150)           # default planting window (day of year); the CLI can override it
FICTIONAL_TAG = "FICTIONAL"
FICTIONAL_TEXT = "FICTIONAL: Fictional_Fixture example. Invented sites, hosts and costs; not a real farm or location."
COST_NOTE = "hypothetical cost units, not currency"


class PrivacyError(RuntimeError):
    """A write or a private directory that would put private data in the repository."""


class ValidationError(ValueError):
    """The coordinator CSV failed validation. ``problems`` lists every problem found, one per line."""

    def __init__(self, problems: Sequence[str]):
        self.problems = list(problems)
        super().__init__("Input validation failed:\n- " + "\n- ".join(self.problems))


# ----------------------------------------------------------------------------- private directory
def private_dir() -> Path:
    """The private directory: ``TRIALSHIFT_PRIVATE_DIR`` or ``%USERPROFILE%/TrialShift_private``. Refused if it
    is inside the repository."""
    raw = os.environ.get("TRIALSHIFT_PRIVATE_DIR") or str(Path(os.path.expandvars("%USERPROFILE%")
                                                              if os.name == "nt" else Path.home()) / "TrialShift_private")
    p = Path(raw).expanduser().resolve()
    if _inside(p, REPO):
        raise PrivacyError("Refused: the private directory must be outside the repository "
                           f"(set TRIALSHIFT_PRIVATE_DIR to a folder outside {REPO.name}).")
    return p


def _inside(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def _safe_write(path: Path, text: str, priv: Path, *, append: bool = False) -> Path:
    path = Path(path).resolve()
    if _inside(path, REPO) or not _inside(path, priv):
        raise PrivacyError("Refused: writes are allowed only inside the private directory, never in the repository.")
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a" if append else "w", encoding="utf-8", newline="") as fh:
        fh.write(text)
    return path


def resolve_input(name: str, priv: Path) -> Path:
    """An input folder name inside the private directory (absolute paths elsewhere are refused)."""
    p = (priv / name).resolve()
    if not _inside(p, priv):
        raise PrivacyError("Refused: inputs must live inside the private directory.")
    return p


# ----------------------------------------------------------------------------- import and validation
_YES = {"yes", "y", "true", "1"}
_NO = {"no", "n", "false", "0"}
_LOC = re.compile(r"^(cell:[\w.\-]+|boundary:[\w.\-]+|latlon:\s*-?\d+(\.\d+)?\s*,\s*-?\d+(\.\d+)?)$")
_MATURITY = re.compile(r"^\d{2,3}-\d{2,3}$")


def parse_latlon(ref: str) -> Optional[Tuple[float, float]]:
    m = re.match(r"^latlon:\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)$", ref)
    return (float(m.group(1)), float(m.group(2))) if m else None


def _yn(v: Any) -> Optional[bool]:
    s = "" if v is None or (isinstance(v, float) and np.isnan(v)) else str(v).strip().lower()
    return True if s in _YES else False if s in _NO else None


def _blank(v: Any) -> bool:
    return v is None or (isinstance(v, float) and np.isnan(v)) or str(v).strip() == ""


def validate_sites(raw: pd.DataFrame) -> Tuple[pd.DataFrame, List[str]]:
    """Check columns, units, locations and seasons. Returns the cleaned frame and a list of problems (every
    problem names the row's site ID and the column)."""
    problems: List[str] = []
    cols = list(raw.columns)
    acres = [c for c in cols if "acre" in c.lower()]
    if acres:
        problems.append(f"Units: column {acres} is in acres. Provide usable_area_ha in hectares (1 acre = 0.404686 ha).")
    for c in cols:
        if c.lower().startswith("cost") and c != "cost":
            problems.append(f"Units: column '{c}' is not 'cost'. Use 'cost' in hypothetical cost units.")
    missing = [c for c in REQUIRED if c not in cols]
    if missing:
        problems.append(f"Missing required column(s): {missing}. See the template columns: {REQUIRED}.")
        return raw, problems
    if len(raw) == 0:
        return raw, ["The sites file has no rows."]
    df = raw.copy()
    df["site_id"] = df["site_id"].astype(str).str.strip()
    dup = df.loc[df["site_id"].duplicated(), "site_id"].tolist()
    if dup:
        problems.append(f"Duplicate site ID(s): {sorted(set(dup))}.")
    for i, r in df.iterrows():
        sid = r["site_id"] or f"row {i + 2}"
        loc = "" if _blank(r["location_ref"]) else str(r["location_ref"]).strip()
        if not loc:
            problems.append(f"{sid}: location_ref is blank. Use cell:<id>, boundary:<id> or latlon:<lat>,<lon>.")
        elif not _LOC.match(loc):
            problems.append(f"{sid}: location_ref is not understood. Use cell:<id>, boundary:<id> or latlon:<lat>,<lon>.")
        else:
            ll = parse_latlon(loc)
            if ll and not (-LAT_MAX <= ll[0] <= LAT_MAX and -LON_MAX <= ll[1] <= LON_MAX):
                problems.append(f"{sid}: latitude/longitude out of range (latitude within +/-{LAT_MAX}, longitude within +/-{LON_MAX}); "
                                "check the order is latitude,longitude and the units are decimal degrees.")
        try:
            s = int(float(r["season"]))
            if not SEASON_MIN <= s <= SEASON_MAX:
                problems.append(f"{sid}: season {s} is outside {SEASON_MIN} to {SEASON_MAX}.")
        except (TypeError, ValueError):
            problems.append(f"{sid}: season '{r['season']}' is not a year such as 2027.")
        for col in ("usable_area_ha", "plot_capacity", "cost", "base_travel_min"):
            try:
                v = float(r[col])
                if not np.isfinite(v) or v < 0 or (col in ("usable_area_ha", "cost") and v == 0):
                    problems.append(f"{sid}: {col} must be a positive number (got {r[col]}).")
            except (TypeError, ValueError):
                problems.append(f"{sid}: {col} is blank or not a number.")
        if not _blank(r["maturity_range"]) and not _MATURITY.match(str(r["maturity_range"]).strip()):
            problems.append(f"{sid}: maturity_range '{r['maturity_range']}' should look like 100-105 (relative maturity days).")
        for col in ("irrigated", "must_keep"):
            if not _blank(r[col]) and _yn(r[col]) is None:
                problems.append(f"{sid}: {col} must be yes or no (got '{r[col]}').")
        if not _blank(r["host_approval"]) and _yn(r["host_approval"]) is None:
            problems.append(f"{sid}: host_approval must be yes, no or blank (got '{r['host_approval']}').")
        if _blank(r["data_source"]):
            problems.append(f"{sid}: data_source is blank. Say where this site's information came from.")
    return df, problems


def _num(df: pd.DataFrame, cols: Sequence[str]) -> None:
    for c in cols:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")


@dataclass
class Inputs:
    sites: pd.DataFrame                  # internal columns (see ``_internal``)
    targets: pd.DataFrame
    existing: Optional[pd.DataFrame]
    current_plan: Optional[List[str]]
    weather: Optional[pd.DataFrame]
    optional_files: Dict[str, int]       # yield / genotype files: found, row counts (not used for ranking)
    versions: Dict[str, str]
    fictional: bool
    notes: List[str] = field(default_factory=list)
    other_season_rows: int = 0


def _read(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, dtype=str, keep_default_na=False, na_values=[""], comment=None)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12]


def _internal(df: pd.DataFrame, season: int) -> Tuple[pd.DataFrame, int]:
    """Map template names to the names used by the constraint and portfolio code."""
    d = df.copy()
    d["season"] = pd.to_numeric(d["season"], errors="coerce")
    other = int((d["season"] != season).sum())
    d = d[d["season"] == season].copy()
    d["maturity_zone"] = d["maturity_range"].astype(str).str.strip().where(~d["maturity_range"].isna(), None)
    if "climate_cell" not in d.columns:
        d["climate_cell"] = None
    from_ref = d["location_ref"].astype(str).str.extract(r"^cell:(.+)$")[0]
    d["climate_cell"] = d["climate_cell"].where(~d["climate_cell"].isna(), from_ref)
    _num(d, ["usable_area_ha", "plot_capacity", "cost", "base_travel_min", "planting_doy_first", "planting_doy_last",
             *COVARIATES])
    for c in ("planting_doy_first", "planting_doy_last", "equipment_ok", "crew_ok", "suits_stress", "host_approval_date",
              "field_inspected", "ops_signoff", "returning", "decision", *COVARIATES):
        if c not in d.columns:
            d[c] = np.nan
    d["host_approval"] = d["host_approval"].where(~d["host_approval"].isna(), None)
    d["must_keep"] = d["must_keep"].map(lambda v: _yn(v) is True)
    d["site_id"] = d["site_id"].astype(str)
    return d.reset_index(drop=True), other


def load_inputs(folder: Path, season: int) -> Inputs:
    """Read ``sites.csv`` (required) and the optional files from one folder under the private directory."""
    sp = folder / "sites.csv"
    if not sp.is_file():
        raise ValidationError([f"No sites.csv in the input folder '{folder.name}'. Run `plan_trials.py init` to "
                               "copy the template, or put your coordinator CSV there."])
    raw = _read(sp)
    clean, problems = validate_sites(raw)
    if problems:
        raise ValidationError(problems)
    sites, other = _internal(clean, season)
    notes: List[str] = []
    if sites.empty:
        raise ValidationError([f"No rows for planning season {season}; the file has seasons "
                               f"{sorted(set(clean['season'].astype(str)))}."])
    if other:
        notes.append(f"{other} row(s) belong to other seasons and were left out of this {season} plan.")
    # climate lookup from a cell file when the site rows carry no values
    cp = folder / "climate_cells.csv"
    if cp.is_file():
        cc = _read(cp)
        _num(cc, COVARIATES)
        miss = cc.columns.difference(["climate_cell", *COVARIATES])
        keep = cc.drop(columns=list(miss)).drop_duplicates("climate_cell").set_index("climate_cell")
        for c in COVARIATES:
            if c in keep.columns:
                sites[c] = sites[c].where(~sites[c].isna(), sites["climate_cell"].map(keep[c]))
    tp = folder / "targets.csv"
    if not tp.is_file():
        raise ValidationError(["No targets.csv (target conditions with gdd, precip_mm, heat_days and weight) in the "
                               "input folder."])
    targets = _read(tp)
    _num(targets, [*COVARIATES, "weight"])
    if "scenario" not in targets.columns:
        targets["scenario"] = "current"
    if "target_id" not in targets.columns:
        targets["target_id"] = [f"T{i + 1:02d}" for i in range(len(targets))]
    ex = None
    if (folder / "existing.csv").is_file():
        ex = _read(folder / "existing.csv")
        _num(ex, COVARIATES)
    plan = None
    if (folder / "current_plan.csv").is_file():
        plan = _read(folder / "current_plan.csv")["site_id"].astype(str).str.strip().tolist()
    weather = None
    if (folder / "weather_seasons.csv").is_file():
        weather = _read(folder / "weather_seasons.csv")
        _num(weather, COVARIATES)
    optional = {}
    for nm in ("yield.csv", "genotypes.csv"):
        if (folder / nm).is_file():
            optional[nm] = int(len(_read(folder / nm)))
    versions = {p.name: _sha(p) for p in sorted(folder.glob("*.csv"))}
    lab = (clean["data_source"].astype(str).str.lower().str.contains("fictional|synthetic").any()
           or clean.get("label", pd.Series(dtype=str)).astype(str).str.contains("Fictional_Fixture").any())
    return Inputs(sites, targets, ex, plan, weather, optional, versions, bool(lab), notes, other)


# ----------------------------------------------------------------------------- planning
@dataclass
class PlanRequest:
    season: int
    target: str = "current"                     # current | heat | future
    budget: Optional[float] = None
    planning_date: str = ""
    water_treatment: str = "rainfed"
    maturity_zones: Sequence[str] = ()
    planting_window: Tuple[int, int] = DEFAULT_WINDOW
    min_area_ha: float = 2.0
    lock: Sequence[str] = ()
    lock_returning: bool = False
    revoke: Sequence[str] = ()
    backup_for: Optional[str] = None
    reason: str = ""


@dataclass
class ToolResult:
    status: str
    message: str
    request: PlanRequest
    target: Target
    fictional: bool
    plans: Dict[str, Dict[str, Any]]            # "Current plan", "Proposed plan", "Backup"
    removal: pd.DataFrame
    constraints: ConstraintTable
    explanation: str
    verify: Dict[str, List[str]]
    sites: pd.DataFrame
    trace: Dict[str, Any]
    notes: List[str]
    plan_id: str


def _target_for(req: PlanRequest) -> Target:
    stress = {"current": "current market", "heat": "heat", "future": "future scenario"}.get(req.target)
    if stress is None:
        raise ValidationError([f"Unknown target '{req.target}'. Choose current, heat or future."])
    return Target(TARGET_NAMES[req.target], list(req.maturity_zones), req.water_treatment, stress,
                  tuple(req.planting_window), float(req.min_area_ha), req.planning_date)


def _apply_exclusions(ct: ConstraintTable, sites: pd.DataFrame, target: Target) -> None:
    """A coordinator exclusion (``all`` or the target's name/stress) fails the site. Ranking never changes it."""
    tags = {target.name.lower(), target.stress.lower()}
    for _, r in sites.iterrows():
        ex = {t.strip().lower() for t in str(r.get("exclusions", "") or "").split(";") if t.strip() and t.lower() != "nan"}
        if ex & ({"all"} | tags):
            sid = r["site_id"]
            ct.status.loc[sid, "overall"] = FAIL
            ct.reasons.setdefault(sid, []).append(f"exclusion: coordinator excluded this site ({sorted(ex & ({'all'} | tags))})")


def _evidence_level(r: pd.Series) -> str:
    """Never ``confirmed trial site`` from a known station or a bare approval: consent, field inspection and
    operational sign-off must all be recorded as ``yes`` (Requirement 44)."""
    if _yn(r.get("host_approval")) is True and _yn(r.get("field_inspected")) is True and _yn(r.get("ops_signoff")) is True:
        return "confirmed trial site"
    return "potential field"


def _geometry(sites: pd.DataFrame, targets: pd.DataFrame, existing: Optional[pd.DataFrame]):
    """Standardized positions with the same rule as the portfolio code (same-cell sites share a vector)."""
    cand = _cell_vectors(sites.assign(site_id=sites["site_id"].astype(str)), COVARIATES)
    ex = existing if existing is not None and len(existing) else None
    ref = ex[COVARIATES].to_numpy(float) if ex is not None else targets[COVARIATES].to_numpy(float)
    _, cz, tz, ez = standardize(ref, cand[COVARIATES].to_numpy(float), targets[COVARIATES].to_numpy(float),
                                ex[COVARIATES].to_numpy(float) if ex is not None else np.zeros((0, len(COVARIATES))))
    return cand, cz, tz, ez, ref


def _target_dist(ids: Sequence[str], geo, w: np.ndarray, ex_included: bool = True) -> np.ndarray:
    cand, cz, tz, ez, _ = geo
    idx = {s: i for i, s in enumerate(cand["site_id"])}
    pts = [cz[idx[s]] for s in ids if s in idx]
    if ez is not None and len(ez):
        pts = [*pts, *ez]
    return cdist(tz, np.array(pts)).min(axis=1) if pts else np.full(len(tz), np.nan)


def _weather_sensitivity(ids: Sequence[str], inp: Inputs, w: np.ndarray, geo) -> Dict[str, Any]:
    """Weighted target distance of the plan when each past season's weather replaces the site climate (cells
    in the weather file only). Returns ``{}`` when no multi-season file was supplied."""
    if inp.weather is None or not len(ids):
        return {}
    cand, cz, tz, ez, ref = geo
    wx = inp.weather
    cells = cand.set_index("site_id")["climate_cell"]
    out = []
    for season, g in wx.groupby("season"):
        gv = g.drop_duplicates("climate_cell").set_index("climate_cell")
        rows = [gv.loc[cells[s], COVARIATES].to_numpy(float) for s in ids if cells.get(s) in gv.index]
        if len(rows) < len(ids):
            continue
        ex_raw = (inp.existing[COVARIATES].to_numpy(float) if inp.existing is not None and len(inp.existing)
                  else np.zeros((0, len(COVARIATES))))
        _, pz, tz2, ez2 = standardize(ref, np.array(rows), inp.targets[COVARIATES].to_numpy(float), ex_raw)
        pts = np.vstack([pz, ez2]) if len(ez2) else pz
        out.append((str(season), float(w @ cdist(tz2, pts).min(axis=1))))
    if not out:
        return {"note": "Weather file does not cover every cell of this plan."}
    vals = np.array([v for _, v in out])
    return {"seasons": [s for s, _ in out], "mean": float(vals.mean()), "worst": float(vals.max()),
            "best": float(vals.min()), "range": float(vals.max() - vals.min()),
            "worst_season": out[int(vals.argmax())][0]}


def _plan_metrics(name: str, ids: Sequence[str], locked: Sequence[str], inp: Inputs, ct: ConstraintTable,
                  geo, w: np.ndarray, budget: float, target_ids: List[str]) -> Dict[str, Any]:
    s = inp.sites.set_index("site_id")
    cost = float(s.loc[list(ids), "cost"].sum()) if ids else 0.0
    trav = s.loc[list(ids), "base_travel_min"]
    d = _target_dist(ids, geo, w)
    bad = {x: ct.reasons.get(x, []) for x in ids if ct.status["overall"].get(x) != PASS}
    gain = evaluate_selection([x for x in ids if x not in set(locked)], list(locked), inp.sites,
                              targets=inp.targets, covariates=COVARIATES, existing=inp.existing) if ids else 0.0
    return {"name": name, "sites": list(ids), "n_sites": len(ids), "cost": cost, "budget": budget,
            "within_budget": cost <= budget + 1e-9, "travel_min": None if trav.isna().any() else float(trav.sum()),
            "gain_vs_locked": float(gain), "weighted_distance": float(w @ d) if len(d) and not np.isnan(d).any() else None,
            "target_distance": dict(zip(target_ids, d.tolist())), "constraint_problems": bad,
            "weather": _weather_sensitivity(ids, inp, w, geo)}


def _gained_lost(a: Dict[str, Any], b: Dict[str, Any]) -> Dict[str, List[str]]:
    """Target conditions that plan ``b`` covers better (gained) or worse (lost) than plan ``a``."""
    da, db = a["target_distance"], b["target_distance"]
    gained = [t for t in db if da.get(t) is not None and da[t] - db[t] > CONDITION_TOL_SD]
    lost = [t for t in db if da.get(t) is not None and db[t] - da[t] > CONDITION_TOL_SD]
    return {"gained": gained, "lost": lost}


def run_plan(inp: Inputs, req: PlanRequest) -> ToolResult:
    """Compute the three plans. Never raises for planning outcomes: no budget, missing data, an infeasible lock
    set and no feasible site all come back as ``status`` and a plain ``message``."""
    target = _target_for(req)
    notes = list(inp.notes)
    sites = inp.sites.copy()
    revoked = [str(x) for x in req.revoke]
    unknown = [x for x in revoked if x not in set(sites["site_id"])]
    if unknown:
        notes.append(f"Revoked ID(s) {unknown} are not in the candidate set; nothing was removed for them.")
    sites = sites[~sites["site_id"].isin(revoked)].reset_index(drop=True)
    tg = inp.targets[inp.targets["scenario"].astype(str).str.lower() == req.target].copy()
    if tg.empty and req.target == "current":
        tg = inp.targets.copy()
    locked = [s for s in sites.loc[sites["must_keep"], "site_id"]]
    if req.lock_returning:
        locked += [s for s in sites.loc[sites["returning"].map(lambda v: _yn(v) is True), "site_id"]]
    locked += [str(s) for s in req.lock if str(s) not in revoked]
    locked = list(dict.fromkeys(locked))
    budget = float(req.budget) if req.budget is not None else 0.0
    ct = check_constraints(sites, target)
    _apply_exclusions(ct, sites, target)
    sites["evidence_level"] = sites.apply(_evidence_level, axis=1)
    trace = {"candidate_set_sha": hashlib.sha256(",".join(sorted(sites["site_id"])).encode()).hexdigest()[:16],
             "n_candidates": int(len(sites)), "season": req.season, "target": target.name, "target_stress": target.stress,
             "planning_cutoff": req.planning_date, "data_versions": dict(inp.versions),
             "constraints": {"maturity_zones": list(target.maturity_zones), "water_treatment": target.water_treatment,
                             "planting_window": list(target.planting_window), "min_area_ha": target.min_area_ha},
             "budget": budget, "cost_units": COST_NOTE, "locked": locked, "revoked": revoked,
             "n_target_rows": int(len(tg))}
    plan_id = hashlib.sha256(json.dumps(trace, sort_keys=True).encode()).hexdigest()[:12]
    empty = {"Current plan": None, "Proposed plan": None, "Backup": None}

    def stop(status: str, msg: str) -> ToolResult:
        return ToolResult(status, msg, req, target, inp.fictional, empty, pd.DataFrame(), ct, msg, {}, sites, trace,
                          notes, plan_id)

    if tg.empty:
        return stop("missing data", f"Missing data: targets.csv has no rows for the '{target.name}' scenario "
                                    f"(scenario column '{req.target}'). Add target conditions for it.")
    if not target.maturity_zones:
        return stop("missing data", "Missing data: no maturity range was chosen for the target (use --maturity).")
    if not req.planning_date:
        return stop("missing data", "Missing data: no planning date. Information dated after it is never read.")
    tg = tg.reset_index(drop=True)
    inp = dataclasses.replace(inp, targets=tg)   # every later step scores against the chosen scenario only
    kw = dict(target=target, targets=tg, covariates=COVARIATES, existing=inp.existing, data_versions=inp.versions)
    prop = plan_portfolio(locked, sites, ct, budget, **kw)
    # With locked sites, 'no budget left' and 'no feasible addition' still leave the locked network as a plan to show.
    show = prop.status in (NO_BUDGET, NO_FEASIBLE) and bool(prop.locked) and np.isfinite(prop.plan_distance)
    if prop.status != OK and not show:
        return ToolResult(prop.status, prop.message, req, target, inp.fictional,
                          {"Current plan": None, "Proposed plan": None, "Backup": None}, pd.DataFrame(), ct,
                          prop.message, _verify(sites, ct, prop.plan), sites, {**trace, **{"portfolio": prop.trace}},
                          notes, plan_id)
    w = tg["weight"].to_numpy(float)
    w = w / w.sum()
    geo = _geometry(sites, tg, inp.existing)
    tids = tg["target_id"].astype(str).tolist()
    plans: Dict[str, Dict[str, Any]] = {}
    # Current plan: the coordinator's list as given
    if inp.current_plan is None:
        plans["Current plan"] = None
        notes.append("No current_plan.csv: 'Current plan' is not shown.")
    else:
        cur_ids = [x for x in inp.current_plan if x in set(sites["site_id"])]
        gone = [x for x in inp.current_plan if x not in set(sites["site_id"])]
        cur = _plan_metrics("Current plan", cur_ids, locked, inp, ct, geo, w, budget, tids)
        if gone:
            cur["removed_or_unknown"] = gone
        plans["Current plan"] = cur
    plans["Proposed plan"] = _plan_metrics("Proposed plan", prop.plan, locked, inp, ct, geo, w, budget, tids)
    plans["Proposed plan"]["contributions"] = prop.contributions.to_dict(orient="records")
    # Backup: lose the plan site that matters most (or the one named)
    victim = req.backup_for
    if victim is None:
        pool = prop.selected or prop.locked
        gains = {r["site_id"]: r["contribution"] for r in plans["Proposed plan"]["contributions"]}
        victim = max(pool, key=lambda s: (gains.get(s, 0.0), s)) if pool else None
    bk: Optional[PlanResult] = None
    if victim is not None:
        lk = [s for s in locked if s != victim]
        bk = backup(victim, locked, sites, budget, **kw)
        mb = _plan_metrics("Backup", bk.plan, lk, inp, ct, geo, w, budget, tids)
        mb.update({"if_unavailable": victim, "status": bk.status, "message": bk.message})
        plans["Backup"] = mb
    else:
        plans["Backup"] = None
    removal = _removal_table(prop, locked, sites, budget, kw, plans["Proposed plan"])
    if bk is not None and bk.status != OK:
        notes.append(bk.message)
    for nm in ("Current plan", "Backup"):
        if plans.get(nm):
            plans[nm]["vs_proposed"] = _gained_lost(plans["Proposed plan"], plans[nm])
    if plans.get("Current plan"):
        plans["Proposed plan"]["vs_current"] = _gained_lost(plans["Current plan"], plans["Proposed plan"])
    verify = _verify(sites, ct, prop.plan)
    expl = _explain(prop, plans, sites, ct, inp)
    return ToolResult(prop.status, prop.message, req, target, inp.fictional, plans, removal, ct, expl, verify, sites,
                      {**trace, "portfolio": prop.trace}, notes, plan_id)


def _removal_table(prop: PlanResult, locked: Sequence[str], sites: pd.DataFrame, budget: float, kw: Dict[str, Any],
                   metrics: Dict[str, Any]) -> pd.DataFrame:
    rows = []
    for s in prop.plan:
        b = backup(s, locked, sites, budget, **kw)
        rows.append({"if_unavailable": s, "was_locked": s in set(locked), "replacement_status": b.status,
                     "replacement_sites": ";".join(b.plan), "gain_vs_locked_after": b.gain_vs_locked,
                     "gain_change": b.gain_vs_locked - prop.gain_vs_locked})
    return pd.DataFrame(rows)


def _verify(sites: pd.DataFrame, ct: ConstraintTable, plan: Sequence[str]) -> Dict[str, List[str]]:
    """What still has to be verified, per plan site, from the recorded evidence only."""
    s = sites.set_index("site_id")
    cells = sites.groupby("climate_cell")["site_id"].apply(list).to_dict()
    out: Dict[str, List[str]] = {}
    for sid in plan:
        r = s.loc[sid]
        t: List[str] = []
        if _yn(r.get("host_approval")) is not True:
            t.append("host approval is not recorded as yes")
        if _yn(r.get("field_inspected")) is not True:
            t.append("field inspection not recorded")
        if _yn(r.get("ops_signoff")) is not True:
            t.append("operational sign-off not recorded")
        if _yn(r.get("equipment_ok")) is not True or _yn(r.get("crew_ok")) is not True:
            t.append("equipment or crew availability not confirmed")
        if _blank(r.get("host_approval_date")):
            t.append("no approval date")
        shared = [x for x in cells.get(r.get("climate_cell"), []) if x != sid]
        if shared:
            t.append(f"shares a climate cell with {', '.join(shared)}: climate cannot tell them apart, check soil and operations")
        ev = _evidence_level(r)
        t.append(f"evidence level: {ev}")
        out[sid] = t
    return out


def _explain(prop: PlanResult, plans: Dict[str, Dict[str, Any]], sites: pd.DataFrame, ct: ConstraintTable,
             inp: Inputs) -> str:
    """Plain-language reason for the top choice, using only computed numbers."""
    p = plans["Proposed plan"]
    c = prop.contributions
    if c.empty:
        return (f"No site was added. The locked network ({', '.join(prop.locked) or 'none'}) is the plan; its weighted "
                f"climate distance to the targets is {prop.locked_distance:.3f}.")
    top = c.sort_values(["contribution", "step"], ascending=[False, True]).iloc[0]
    sid = top["site_id"]
    share = 100 * top["contribution"] / prop.gain_vs_locked if prop.gain_vs_locked > 0 else float("nan")
    r = sites.set_index("site_id").loc[sid]
    txt = [f"Top choice: {sid}. It adds the most climate coverage of the sites chosen: {top['contribution']:.3f} of the "
           f"{prop.gain_vs_locked:.3f} total gain ({share:.0f}%), at {top['cost']:g} cost units "
           f"({COST_NOTE}). Gain means the drop in production-weighted distance between the target conditions "
           f"and the nearest plan site (standardized climate: gdd, precip, heat days)."]
    txt.append(f"The proposed plan keeps {len(prop.locked)} locked site(s), adds {len(prop.selected)} and costs "
               f"{p['cost']:g} of a {prop.budget:g} budget; weighted distance falls from {prop.locked_distance:.3f} "
               f"(locked network) to {prop.plan_distance:.3f}.")
    if plans.get("Current plan"):
        cp = plans["Current plan"]
        txt.append(f"Current plan: gain {cp['gain_vs_locked']:.3f} at cost {cp['cost']:g}"
                   + (f"; it includes site(s) that fail hard constraints: {sorted(cp['constraint_problems'])}."
                      if cp["constraint_problems"] else "; every site passes the hard constraints.")
                   + (" A higher gain does not make a plan usable when a hard constraint fails." if
                      cp["constraint_problems"] and cp["gain_vs_locked"] > p["gain_vs_locked"] else ""))
    if r.get("climate_cell") is not None and not _blank(r.get("climate_cell")):
        n = int((sites["climate_cell"] == r["climate_cell"]).sum())
        if n > 1:
            txt.append(f"{sid} shares climate cell {r['climate_cell']} with {n - 1} other candidate(s), so its climate "
                       "signal is the cell's, not the field's.")
    return " ".join(txt)


# ----------------------------------------------------------------------------- outputs
def _f(v: Any, nd: int = 3) -> str:
    return "n/a" if v is None or (isinstance(v, float) and np.isnan(v)) else (f"{v:.{nd}f}" if isinstance(v, float) else str(v))


def export_csv(res: ToolResult) -> str:
    """One row per site in any plan: loadable into a trial system. Contains ``location_ref`` (private)."""
    s = res.sites.set_index("site_id")
    members: Dict[str, List[str]] = {}
    for nm, p in res.plans.items():
        for sid in (p or {}).get("sites", []):
            members.setdefault(sid, []).append(nm)
    rows = []
    for sid, where in members.items():
        r = s.loc[sid]
        rows.append({"label": FICTIONAL_TAG if res.fictional else "", "plan_id": res.plan_id, "site_id": sid,
                     "in_plans": ";".join(where), "season": res.request.season, "locked": sid in res.trace["locked"],
                     "location_ref": r["location_ref"], "cost_units": r["cost"], "base_travel_min": r["base_travel_min"],
                     "plot_capacity": r["plot_capacity"], "maturity_range": r["maturity_zone"],
                     "irrigated": r["irrigated"], "usable_area_ha": r["usable_area_ha"],
                     "evidence_level": r["evidence_level"], "constraint_status": res.constraints.status["overall"].get(sid),
                     "to_verify": " | ".join(res.verify.get(sid, [])), "data_source": r["data_source"]})
    cols = ["label", "plan_id", "site_id", "in_plans", "season", "locked", "location_ref", "cost_units",
            "base_travel_min", "plot_capacity", "maturity_range", "irrigated", "usable_area_ha", "evidence_level",
            "constraint_status", "to_verify", "data_source"]
    return pd.DataFrame(rows, columns=cols).to_csv(index=False, lineterminator="\n")


def _esc(x: Any) -> str:
    return html.escape(str(x))


def export_brief(res: ToolResult) -> str:
    """One printable page. No location values, no links."""
    rq, tr = res.request, res.trace
    fx = res.fictional
    banner = f'<div class="fx">{_esc(FICTIONAL_TEXT)}</div>' if fx else ""
    head = (f"<h1>{'FICTIONAL ' if fx else ''}Trial network plan, season {rq.season}</h1>"
            f"<p class='meta'>Target: {_esc(res.target.name)} &middot; budget {tr['budget']:g} ({COST_NOTE}) &middot; "
            f"planning cutoff {_esc(rq.planning_date)} &middot; plan {res.plan_id}</p>")
    if res.plans.get("Proposed plan") is None:
        body = f"<h2>No plan: {_esc(res.status)}</h2><p class='bad'>{_esc(res.message)}</p>"
        verify = ""
    else:
        cols = [("Current plan", res.plans.get("Current plan")), ("Proposed plan", res.plans["Proposed plan"]),
                ("Backup", res.plans.get("Backup"))]

        def cell(p, fn):
            return "<td>not provided</td>" if p is None else f"<td>{fn(p)}</td>"
        gl = lambda p, k: ("gained " + (", ".join(p[k]["gained"]) or "none") + "; lost " + (", ".join(p[k]["lost"]) or "none")) if p and p.get(k) else "reference"
        def wx(p):
            w = p.get("weather")
            return "no weather file" if not w else (w.get("note") or f"mean {w['mean']:.2f}, worst {w['worst']:.2f} ({w['worst_season']})")
        rows = [
            ("Sites", lambda p: _esc(", ".join(p["sites"]))),
            ("Cost (units)", lambda p: f"{p['cost']:g}" + ("" if p["within_budget"] else " <b>over budget</b>")),
            ("Crew travel (min, one visit each)", lambda p: _f(p["travel_min"], 0)),
            ("Climate gain vs locked", lambda p: _f(p["gain_vs_locked"])),
            ("Conditions vs Proposed", lambda p: _esc(gl(p, "vs_proposed")) if p["name"] != "Proposed plan" else
                                         _esc("vs Current: " + gl(p, "vs_current")) if p.get("vs_current") else "reference"),
            ("Weather sensitivity (distance, past seasons)", lambda p: _esc(wx(p))),
            ("Hard-constraint problems", lambda p: _esc("; ".join(f"{k}: {', '.join(v)}" for k, v in
                                                                 p["constraint_problems"].items()) or "none")),
        ]
        th = "".join(f"<th>{n}{(' (if ' + p['if_unavailable'] + ' is lost)') if p and p.get('if_unavailable') else ''}</th>" for n, p in cols)
        tb = "".join(f"<tr><th>{_esc(lbl)}</th>" + "".join(cell(p, fn) for _, p in cols) + "</tr>" for lbl, fn in rows)
        body = (f"<h2>Why this plan</h2><p>{_esc(res.explanation)}</p>"
                f"<table><tr><th></th>{th}</tr>{tb}</table>")
        ver = "".join(f"<li><b>{_esc(s)}</b>: {_esc('; '.join(v))}</li>" for s, v in res.verify.items())
        rem = "".join(f"<li>{_esc(r.if_unavailable)}{' (locked)' if r.was_locked else ''} lost: {_esc(r.replacement_status)}, "
                      f"gain change {r.gain_change:+.3f}</li>" for r in res.removal.itertuples())
        verify = f"<h2>Still to verify</h2><ul>{ver}</ul><h2>If one site is lost</h2><ul>{rem}</ul>"
    notes = "".join(f"<li>{_esc(n)}</li>" for n in res.notes)
    trace = (f"Traceable to: candidate set {tr['candidate_set_sha']} ({tr['n_candidates']} sites); target {res.target.name}; "
             f"cutoff {rq.planning_date}; data versions {json.dumps(tr['data_versions'])}; constraints "
             f"{json.dumps(tr['constraints'])}; locked {', '.join(tr['locked']) or 'none'}; "
             f"revoked {', '.join(tr['revoked']) or 'none'}.")
    css = ("@page{size:A4;margin:10mm}body{font:10px/1.35 Arial,sans-serif;margin:0;color:#111}h1{font-size:15px;margin:4px 0}"
           "h2{font-size:11px;margin:6px 0 2px}p{margin:2px 0}ul{margin:2px 0 2px 14px;padding:0}table{border-collapse:collapse;width:100%}"
           "th,td{border:1px solid #999;padding:2px 4px;text-align:left;vertical-align:top}.fx{background:#fde68a;border:2px solid #b45309;"
           "padding:3px 6px;font-weight:bold}.meta{color:#444}.bad{color:#b91c1c;font-weight:bold}.small{font-size:8px;color:#444}")
    foot = (f"<p class='small'>{_esc(trace)} Evidence levels: {_esc('; '.join(EVIDENCE_LEVELS))}. A known station or an "
            f"estimated field is never a confirmed host.</p>")
    return (f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><title>{'FICTIONAL ' if fx else ''}Trial plan brief</title>"
            f"<style>{css}</style></head><body>{banner}{head}{body}{verify}"
            f"{('<h2>Notes</h2><ul>' + notes + '</ul>') if notes else ''}{foot}"
            f"{('<div class=\"fx\">' + _esc(FICTIONAL_TEXT) + '</div>') if fx else ''}</body></html>")


def log_decision(priv: Path, res: ToolResult, action: str, reasons: Sequence[str]) -> Path:
    """Append one JSON line to ``decision_log.jsonl`` in the private directory. No location values."""
    rec = {"time_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "action": action,
           "plan_id": res.plan_id, "fictional": res.fictional, "label": FICTIONAL_TAG if res.fictional else "",
           "season": res.request.season, "target": res.target.name, "status": res.status,
           "proposed": (res.plans.get("Proposed plan") or {}).get("sites", []), "locked": res.trace["locked"],
           "revoked": res.trace["revoked"], "reasons": list(reasons),
           "candidate_set_sha": res.trace["candidate_set_sha"], "data_versions": res.trace["data_versions"]}
    return _safe_write(priv / "decision_log.jsonl", json.dumps(rec) + "\n", priv, append=True)


def write_outputs(res: ToolResult, priv: Path, name: str) -> Dict[str, Path]:
    """Write brief, CSV and a log entry under ``<private>/outputs/<name>/``."""
    out = priv / "outputs" / name
    pre = "FICTIONAL_" if res.fictional else ""
    paths = {"brief": _safe_write(out / f"{pre}brief.html", export_brief(res), priv)}
    paths["csv"] = _safe_write(out / f"{pre}plan.csv", export_csv(res), priv)
    reasons = [res.request.reason] if res.request.reason else []
    reasons += [f"status: {res.status}", res.message]
    paths["log"] = log_decision(priv, res, "plan_generated", reasons)
    return paths


def record_decision(priv: Path, res: ToolResult, site_id: str, decision: str, reason: str) -> Path:
    if not reason.strip():
        raise ValidationError(["A decision needs a reason."])
    return log_decision(priv, res, f"{decision}:{site_id}", [reason])


def init_private(priv: Path, name: str = "my_plan") -> Dict[str, Path]:
    """Copy the blank template and the FICTIONAL example into the private directory."""
    out = {}
    for src in sorted(TEMPLATE_DIR.rglob("*")):
        if src.is_file():
            rel = src.relative_to(TEMPLATE_DIR)
            out[str(rel)] = _safe_write(priv / "templates" / rel, src.read_text(encoding="utf-8"), priv)
    return out
