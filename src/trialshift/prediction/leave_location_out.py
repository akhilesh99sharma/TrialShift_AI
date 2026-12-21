"""Leave-location-out validation with a stable physical site ID (task 19.21; Requirement 32.1, 32.2).

Plan A6: each stable physical site is held out in turn. The test partition is every environment
(location-year) of that site. Training and tuning use all other sites; the tune partition is carved
from the non-test location-years with the same train:tune ratio as the original future-like split
(tune_fraction / (train_fraction + tune_fraction)). Hyperparameters are the fixed values in
``configs/prediction.yaml``; nothing is tuned. The tune partition only calibrates the split-conformal
80% interval, exactly as in the original protocol.

Stable physical site ID rule (``derive_site_map``), deterministic and documented:

1. ``normalize_site_code``: strip spaces, drop any suffix after the first ``-`` or ``_`` when the part
   before it ends in a digit (treatment variants such as ``TXH1-Dry``; ``DEMO-L1`` is kept), then drop one trailing lowercase letter that follows a digit
   (repeated or split plantings such as ``IAH1a``, ``IAH1b``). ``IAH1a`` and ``IAH1`` become ``IAH1``.
2. Coordinate merge (detects code renames): the median latitude and longitude of each normalized code
   are computed over its environments that have coordinates and rounded to ``round_decimals`` (default 2,
   about 1.1 km). Two normalized codes are one site when their rounded coordinates are within ``tol_km``
   (default 2.0 km, haversine). Merging is transitive (single linkage), so a chain of near codes is one site.
   A code with no coordinates keeps its normalized code and is never merged by coordinates.
3. The site ID is ``SITE_`` plus the alphabetically smallest normalized code of the cluster.

Limits: G2F environment coordinates are mostly weather-station coordinates, so two different fields served
by one station would merge, and one site with scattered station coordinates may not merge. The report
lists every merge so each can be reviewed.

Leakage: every fold passes ``check_zero_shared_groups``, ``check_duplicate_aggregate``,
``check_zero_shared_sites`` (zero stable sites shared between train/tune and test) and
``check_no_test_derived_in_train``. The fitted-parameter invariance check (two extra fits per model) is
optional (``check_invariance``) because the model code is unchanged from the original run.
No 2024 label is read: a row after 2023 raises.
"""
from __future__ import annotations

import copy
import math
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Mapping, Sequence

import numpy as np
import pandas as pd

from trialshift.prediction import metrics as M
from trialshift.prediction.benchmark import _evaluate
from trialshift.prediction.leakage_checks import (
    CheckResult,
    LeakageCheckFailed,
    TestPartitionGuard,
    check_duplicate_aggregate,
    check_no_test_derived_in_train,
    check_zero_shared_groups,
    run_all,
)
from trialshift.prediction.models import YieldModel, build_models
from trialshift.prediction.benchmark import make_fit_fn
from trialshift.prediction.splits import (
    PARTITIONS,
    PartitionSpec,
    SplitDefinition,
    _cols,
    _counts,
    _expand,
    _link_groups,
    assign_partitions,
    group_series,
)

LAST_TRAIN_YEAR = 2023
SITE_PREFIX = "SITE_"
DEFAULT_TOL_KM = 2.0
DEFAULT_ROUND_DECIMALS = 2
EARTH_RADIUS_KM = 6371.0088
_TRAILING_LETTER = re.compile(r"^(.*\d)[a-z]$")


# --------------------------------------------------------------------------- stable site ID
def normalize_site_code(code: Any) -> str:
    """Rule 1: strip spaces, drop a ``-``/``_`` suffix, then one trailing lowercase letter after a digit."""
    s = str(code).strip().replace(" ", "")
    head = re.split(r"[-_]", s, maxsplit=1)[0]
    if re.search(r"\d[a-z]?$", head):  # only a code that already ends in a digit has a treatment suffix
        s = head
    m = _TRAILING_LETTER.match(s)
    return m.group(1) if m else s


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi, dlam = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlam / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(a)))


@dataclass
class SiteMap:
    """Raw Field_Location code -> stable physical site ID, with the evidence for each merge."""
    mapping: dict[str, str]
    tol_km: float
    round_decimals: int
    merges: list[dict[str, Any]] = field(default_factory=list)

    def site_of(self, code: Any) -> str:
        try:
            return self.mapping[str(code)]
        except KeyError:
            raise KeyError(f"location code {code!r} has no stable site ID") from None

    @property
    def n_codes(self) -> int:
        return len(self.mapping)

    @property
    def sites(self) -> list[str]:
        return sorted(set(self.mapping.values()))

    @property
    def n_sites(self) -> int:
        return len(set(self.mapping.values()))

    def codes_of(self, site: str) -> list[str]:
        return sorted(c for c, s in self.mapping.items() if s == site)

    def report(self) -> dict[str, Any]:
        return {
            "n_raw_codes": self.n_codes, "n_stable_sites": self.n_sites,
            "rule": {"code_normalization": "strip spaces; drop suffix after first '-' or '_'; drop one trailing "
                                           "lowercase letter after a digit",
                     "coordinate_merge": f"median lat/lon per normalized code rounded to {self.round_decimals} "
                                         f"decimals; single-linkage merge within {self.tol_km} km (haversine)",
                     "site_id": f"{SITE_PREFIX}<alphabetically smallest normalized code of the cluster>"},
            "sites": {s: self.codes_of(s) for s in self.sites},
            "sites_with_several_codes": {s: self.codes_of(s) for s in self.sites if len(self.codes_of(s)) > 1},
            "merges": self.merges,
        }


class _UF:
    def __init__(self, items: Sequence[str]) -> None:
        self.p = {i: i for i in items}

    def find(self, x: str) -> str:
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[max(ra, rb)] = min(ra, rb)


def derive_site_map(codes: Sequence[Any], coords: pd.DataFrame | None = None, *,
                    tol_km: float = DEFAULT_TOL_KM, round_decimals: int = DEFAULT_ROUND_DECIMALS,
                    code_col: str = "location", lat_col: str = "lat", lon_col: str = "lon") -> SiteMap:
    """Build the stable-site map for every raw code in ``codes``.

    ``coords`` holds one row per environment (code, lat, lon); rows with a missing coordinate are ignored.
    Deterministic: independent of row order.
    """
    raw = sorted({str(c) for c in codes})
    if not raw:
        raise ValueError("no location codes given")
    norm = {c: normalize_site_code(c) for c in raw}
    ncodes = sorted(set(norm.values()))
    uf = _UF(ncodes)
    merges: list[dict[str, Any]] = []
    centers: dict[str, tuple[float, float]] = {}
    if coords is not None and len(coords):
        cc = coords[[code_col, lat_col, lon_col]].copy()
        cc[code_col] = cc[code_col].astype(str).map(lambda c: norm.get(c, normalize_site_code(c)))
        cc[lat_col] = pd.to_numeric(cc[lat_col], errors="coerce")
        cc[lon_col] = pd.to_numeric(cc[lon_col], errors="coerce")
        cc = cc.dropna(subset=[lat_col, lon_col])
        cc = cc[cc[code_col].isin(ncodes)]
        med = cc.groupby(code_col)[[lat_col, lon_col]].median().round(round_decimals)
        centers = {k: (float(r[lat_col]), float(r[lon_col])) for k, r in med.iterrows()}
        keys = sorted(centers)
        for i, a in enumerate(keys):
            for b in keys[i + 1:]:
                d = haversine_km(*centers[a], *centers[b])
                if d <= tol_km and uf.find(a) != uf.find(b):
                    uf.union(a, b)
                    merges.append({"codes": [a, b], "distance_km": round(d, 3), "reason": "coordinates"})
    for c in raw:
        if norm[c] != c:
            merges.append({"codes": [c, norm[c]], "distance_km": None, "reason": "code_normalization"})
    mapping = {c: f"{SITE_PREFIX}{uf.find(norm[c])}" for c in raw}
    return SiteMap(mapping, float(tol_km), int(round_decimals), merges)


def coords_for_codes(frame: pd.DataFrame, env_table: pd.DataFrame, cfg: Mapping[str, Any], *,
                     env_id_col: str, lat_col: str = "lat", lon_col: str = "lon") -> pd.DataFrame:
    """One row per environment present in ``frame``: raw code, lat, lon (NaN when unknown).

    ``env_table`` is the environment table the loader uses (real: ``Env``, ``lat``, ``lon``;
    DEMO: ``location_year``, ``lat``, ``lon``).
    """
    cols = _cols(cfg["split"])
    envs = frame[[cols["location_year"], cols["location"]]].drop_duplicates()
    envs.columns = [env_id_col, "location"]
    t = env_table[[env_id_col, lat_col, lon_col]].rename(columns={lat_col: "lat", lon_col: "lon"})
    return envs.merge(t.drop_duplicates(env_id_col), on=env_id_col, how="left")


# --------------------------------------------------------------------------- leakage: sites
def group_site_lookup(frame: pd.DataFrame, cfg: Mapping[str, Any], site_map: SiteMap) -> dict[str, str]:
    """location-year group id -> stable site ID. A group that maps to two sites raises."""
    cols = _cols(cfg["split"])
    groups = group_series(frame, "location_year", cols)
    sites = frame[cols["location"]].map(site_map.site_of)
    pairs = pd.DataFrame({"g": groups.to_numpy(), "s": sites.to_numpy()}).drop_duplicates()
    dup = pairs[pairs["g"].duplicated(keep=False)]
    if len(dup):
        raise ValueError(f"location-year(s) {sorted(dup['g'].unique())[:5]} map to more than one stable site")
    return dict(zip(pairs["g"], pairs["s"]))


def check_zero_shared_sites(sd: SplitDefinition, group_site: Mapping[str, str]) -> CheckResult:
    """No stable site may appear in the test partition and in train or tune."""
    name = "zero_shared_sites"
    sites = {p: {group_site[g] for g in sd.primary.groups(p)} for p in PARTITIONS}
    shared = {f"{a}/test": sorted(sites[a] & sites["test"]) for a in ("train", "tune")}
    bad = {k: v for k, v in shared.items() if v}
    return CheckResult(name, not bad, f"sites shared with test: {bad}" if bad else "no stable site shared with test",
                       {"n_test_sites": len(sites["test"]), "n_train_sites": len(sites["train"]),
                        "n_tune_sites": len(sites["tune"])})


# --------------------------------------------------------------------------- folds
@dataclass
class Fold:
    site: str
    codes: list[str]
    sd: SplitDefinition
    n_test_envs: int


def build_fold(frame: pd.DataFrame, cfg: Mapping[str, Any], site_map: SiteMap, site: str,
               fold_index: int, *, now: datetime | None = None) -> Fold | str:
    """Fold that holds out ``site``. Returns a skip reason (str) when train or tune cannot be formed."""
    split_cfg = cfg["split"]
    cols = _cols(split_cfg)
    train_f, tune_f = split_cfg["train_fraction"], split_cfg["tune_fraction"]
    seed = int(cfg["seeds"]["split"])
    groups = group_series(frame, "location_year", cols)
    gsite = group_site_lookup(frame, cfg, site_map)
    uf = _link_groups(frame, groups, cols)
    members: dict[str, list[str]] = {}
    for g in sorted(groups.unique()):
        members.setdefault(uf.find(g), []).append(g)
    test_units = sorted({uf.find(g) for g, s in gsite.items() if s == site})
    if not test_units:
        return f"site {site} has no environments"
    rest = sorted(u for u in members if u not in set(test_units))
    if len(rest) < 2:
        return f"site {site}: fewer than 2 location-years remain for train and tune"
    n_tune = min(len(rest) - 1, max(1, round(tune_f / (train_f + tune_f) * len(rest))))
    order = list(np.random.default_rng(seed + 1000 + fold_index).permutation(rest))
    tune_u, train_u = order[:n_tune], order[n_tune:]
    te, tu, tr = _expand(test_units, members), _expand(tune_u, members), _expand(train_u, members)
    created = (now or datetime.now(timezone.utc)).isoformat()
    primary = PartitionSpec(tr, tu, te, _counts(groups, tr), _counts(groups, tu), _counts(groups, te))
    sd = SplitDefinition(
        split_id=f"lloo-{site}-s{seed}", group_key_type="location_year", seed=seed, created_at=created,
        primary=primary, columns=cols,
        fractions={"train": train_f, "tune": tune_f, "test": split_cfg["test_fraction"]})
    return Fold(site, site_map.codes_of(site), sd, len(te))


def fold_leakage_checks(frame: pd.DataFrame, fold: Fold, group_site: Mapping[str, str],
                        check_cols: Sequence[str]) -> list[CheckResult]:
    sd = fold.sd
    part = assign_partitions(frame, sd, "primary")
    X = frame[list(check_cols)]
    return [
        check_zero_shared_groups(sd),
        check_zero_shared_sites(sd, group_site),
        check_duplicate_aggregate(frame, sd, "primary"),
        check_no_test_derived_in_train(X[part == "train"], X[part == "test"]),
    ]


def projected_fits(n_sites: int, n_models: int, check_invariance: bool = False) -> int:
    """Model fits for the full run: one fit per site and model, plus two per model when invariance is on."""
    return int(n_sites * n_models * (3 if check_invariance else 1))


# --------------------------------------------------------------------------- metrics
def _hybrid_spearman(frame: pd.DataFrame, idx: pd.Index, pred: pd.Series, y: pd.Series, hy: str) -> float | None:
    d = pd.DataFrame({"h": frame.loc[idx, hy].to_numpy(), "y": y.loc[idx].to_numpy(float),
                      "p": pred.loc[idx].to_numpy(float)}).groupby("h").mean()
    if len(d) < 3 or d["p"].nunique() < 2 or d["y"].nunique() < 2:
        return None
    r = d["y"].rank().corr(d["p"].rank())
    return None if pd.isna(r) else float(r)


@dataclass
class LeaveLocationOutResult:
    site_map: SiteMap
    fold_metrics: pd.DataFrame        # one row per (site fold, model): environment-level aggregates
    env_metrics: pd.DataFrame         # one row per (site fold, model, held-out environment): MAE only
    leakage: dict[str, list[dict[str, Any]]]
    skipped_folds: list[dict[str, str]]
    skipped_models: list[dict[str, str]]
    n_fits: int

    def summary(self) -> dict[str, Any]:
        return {"n_raw_codes": self.site_map.n_codes, "n_stable_sites": self.site_map.n_sites,
                "n_folds": int(self.fold_metrics["site"].nunique()) if len(self.fold_metrics) else 0,
                "n_fits": self.n_fits, "n_skipped_folds": len(self.skipped_folds),
                "all_leakage_checks_passed": all(r["passed"] for v in self.leakage.values() for r in v)}


def run_leave_location_out(
    frame: pd.DataFrame,
    genotype: pd.DataFrame | None,
    env_cols: list[str],
    cfg: Mapping[str, Any],
    site_map: SiteMap,
    *,
    models: Sequence[YieldModel] | None = None,
    sites: Sequence[str] | None = None,
    check_invariance: bool = False,
    say: Callable[[str], None] | None = None,
    collect: Callable[..., None] | None = None,
) -> LeaveLocationOutResult:
    """Hold out each stable site in turn and score every model on that site's environments.

    A leakage failure on any fold raises ``LeakageCheckFailed`` and no metric of that fold is kept.
    """
    cols = _cols(cfg["split"])
    year_col, hy, ly = cols["year"], cols["hybrid"], cols["location_year"]
    target = cfg["target"]
    if pd.to_numeric(frame[year_col], errors="coerce").max() > LAST_TRAIN_YEAR:
        raise RuntimeError(f"rows after {LAST_TRAIN_YEAR} present; the 2024 labels must not be read")
    skipped_models: list[dict[str, str]] = []
    if models is None:
        models, skipped_models = build_models(dict(cfg), frame, env_cols, genotype, target)
    baseline_names = [m.name for m in models if m.role == "baseline"]
    check_cols = [ly, hy, cols["plot"], *env_cols]
    gsite = group_site_lookup(frame, cfg, site_map)
    present = sorted(set(gsite.values()))
    todo = list(sites) if sites is not None else present
    unknown = sorted(set(todo) - set(present))
    if unknown:
        raise KeyError(f"sites not present in the data: {unknown}")
    fold_rows: list[dict[str, Any]] = []
    env_rows: list[dict[str, Any]] = []
    leakage: dict[str, list[dict[str, Any]]] = {}
    skipped_folds: list[dict[str, str]] = []
    n_fits = 0
    for site in todo:
        fold = build_fold(frame, cfg, site_map, site, present.index(site))
        if isinstance(fold, str):
            skipped_folds.append({"site": site, "reason": fold})
            continue
        results = fold_leakage_checks(frame, fold, gsite, check_cols)
        leakage[site] = [r.to_dict() for r in results]
        failed = [r.name for r in results if not r.passed]
        if failed:
            raise LeakageCheckFailed(failed, results)
        part = assign_partitions(frame, fold.sd, "primary")
        tr_i, tu_i, te_i = (frame.index[part == k] for k in ("train", "tune", "test"))
        y_all = frame[target]
        per_model: dict[str, tuple[dict[str, Any], pd.DataFrame]] = {}
        for model in models:
            m = copy.deepcopy(model).fit(frame, genotype, tr_i)
            n_fits += 1
            half = M.fit_conformal_halfwidth(frame.loc[tu_i, target].to_numpy(), m.predict(frame, genotype, tu_i))
            guard = TestPartitionGuard(f"{site}:{model.name}")
            guard.freeze_tuning()
            pred = guard.read_test(lambda: pd.Series(m.predict(frame, genotype, te_i), index=te_i))
            if collect is not None:
                collect(f"lloo:{site}", fold.sd, te_i, model.name, pred, float(half))
            if check_invariance:
                fit_fn = make_fit_fn(model, frame, genotype, env_cols, target, hy, tr_i, te_i)
                run_all(_Notes(), fold.sd, frame, frame.loc[tr_i, check_cols], y_all.loc[tr_i],
                        frame.loc[te_i, check_cols], y_all.loc[te_i], fit_fn=fit_fn, model_id=f"{site}:{model.name}")
                n_fits += 2
            ev, erows, _ = _evaluate(frame, te_i, pred, y_all, half, ly)
            ev["spearman_hybrid_mean"] = _hybrid_spearman(frame, te_i, pred, y_all, hy)
            per_model[model.name] = (ev, pd.DataFrame(erows))
        base = next((per_model[b][1].set_index("env")["mae"] for b in baseline_names if b in per_model), None)
        for model in models:
            ev, edf = per_model[model.name]
            wins = compared = None
            if base is not None and model.role != "baseline":
                j = edf.set_index("env")["mae"].to_frame("m").join(base.rename("b"), how="inner")
                compared, wins = int(len(j)), int((j["m"] < j["b"]).sum())
            fold_rows.append({
                "site": site, "n_site_codes": len(fold.codes), "site_codes": "|".join(fold.codes),
                "model": model.name, "role": model.role, "n_train": int(len(tr_i)), "n_tune": int(len(tu_i)),
                "n_train_envs": len(fold.sd.primary.train_groups), "n_tune_envs": len(fold.sd.primary.tune_groups),
                **ev, "env_wins_vs_baseline": wins, "env_compared_vs_baseline": compared,
                "leakage_checks_passed": True})
            for r in edf.to_dict("records"):
                env_rows.append({"site": site, "model": model.name, "env": r["env"], "n_records": r["n"],
                                 "mae": r["mae"]})
        if say:
            say(f"fold {site}: {fold.n_test_envs} test envs; leakage checks passed")
    return LeaveLocationOutResult(site_map, pd.DataFrame(fold_rows), pd.DataFrame(env_rows), leakage,
                                  skipped_folds, skipped_models, n_fits)


class _Notes:
    """Minimal stand-in for RunRecord used only for the optional invariance check."""
    def __init__(self) -> None:
        self.notes: dict[str, Any] = {}


__all__ = [
    "SiteMap", "Fold", "LeaveLocationOutResult", "normalize_site_code", "derive_site_map", "coords_for_codes",
    "haversine_km", "group_site_lookup", "check_zero_shared_sites", "build_fold", "fold_leakage_checks",
    "projected_fits", "run_leave_location_out", "SITE_PREFIX", "DEFAULT_TOL_KM",
]
