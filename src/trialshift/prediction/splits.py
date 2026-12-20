"""Grouped train/tune/test splits (Requirements 9.1-9.4, 10.1, 10.2).

``make_grouped_split`` assigns whole groups (location-years or years) to exactly one of
train / tune / test, so no group is shared between partitions. Records that are duplicate
plots (identical hybrid, location, year, plot) or aggregates derived from them are forced
into the same partition by merging the groups they link. When at least ``min_years``
distinct years exist, a second "future_like" partition holds out the most recent whole
year(s) as test. The definition is written, timestamped, to ``outputs/prediction/`` and a
config echo is written next to it before any metric can be computed.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

SPLIT_FILENAME = "split_definition.json"
ECHO_FILENAME = "split_config_echo.json"
TASKS_FILENAME = "task_definitions.json"
PARTITIONS = ("train", "tune", "test")

DEFAULT_COLUMNS = {
    "hybrid": "hybrid",
    "location": "location",
    "year": "year",
    "plot": "plot",
    "location_year": "location_year",
    "aggregate_source": "source_record_id",
    "record_id": "record_id",
}


class MissingSplitDefinitionError(Exception):
    """Raised when evaluation is requested but a definition is missing.

    ``missing`` lists which definitions are absent ("split_definition", "task_definitions").
    """

    def __init__(self, missing: list[str], outputs_dir: Path | str = "") -> None:
        self.missing = list(missing)
        super().__init__(
            f"cannot evaluate: missing definition(s) {', '.join(self.missing)} "
            f"under {outputs_dir}; no evaluation metrics were written"
        )


@dataclass
class PartitionSpec:
    """Group ids and record counts of one partitioning (primary or future-like)."""

    train_groups: list[str]
    tune_groups: list[str]
    test_groups: list[str]
    n_train: int
    n_tune: int
    n_test: int
    holdout_years: list[int] = field(default_factory=list)

    def groups(self, part: str) -> list[str]:
        return getattr(self, f"{part}_groups")


@dataclass
class SplitDefinition:
    split_id: str
    group_key_type: str
    seed: int
    created_at: str
    primary: PartitionSpec
    future_like: PartitionSpec | None = None
    future_like_skipped_reason: str | None = None
    columns: dict[str, str] = field(default_factory=dict)
    fractions: dict[str, float] = field(default_factory=dict)

    # Flat accessors matching the design's SPLIT_DEFINITION entity.
    @property
    def n_train(self) -> int:
        return self.primary.n_train

    @property
    def n_tune(self) -> int:
        return self.primary.n_tune

    @property
    def n_test(self) -> int:
        return self.primary.n_test

    def spec(self, partition: str = "primary") -> PartitionSpec:
        if partition == "primary":
            return self.primary
        if partition == "future_like":
            if self.future_like is None:
                raise ValueError(f"future_like partition unavailable: {self.future_like_skipped_reason}")
            return self.future_like
        raise ValueError(f"unknown partition '{partition}'")

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d.update(n_train=self.n_train, n_tune=self.n_tune, n_test=self.n_test)
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "SplitDefinition":
        fl = d.get("future_like")
        return cls(
            split_id=d["split_id"],
            group_key_type=d["group_key_type"],
            seed=d["seed"],
            created_at=d["created_at"],
            primary=PartitionSpec(**d["primary"]),
            future_like=PartitionSpec(**fl) if fl else None,
            future_like_skipped_reason=d.get("future_like_skipped_reason"),
            columns=d.get("columns", {}),
            fractions=d.get("fractions", {}),
        )


# --------------------------------------------------------------------------- helpers

def _cols(cfg: dict) -> dict[str, str]:
    return {**DEFAULT_COLUMNS, **(cfg.get("columns") or {})}


def group_series(frame: pd.DataFrame, group_key: str, columns: dict[str, str]) -> pd.Series:
    """Group id per record as strings. location_year is built from location+year if absent."""
    if group_key == "year":
        return frame[columns["year"]].astype(int).astype(str)
    if group_key == "location_year":
        col = columns["location_year"]
        if col in frame.columns:
            return frame[col].astype(str)
        return frame[columns["location"]].astype(str) + "_" + frame[columns["year"]].astype(int).astype(str)
    raise ValueError(f"unsupported group_key '{group_key}'")


class _UnionFind:
    def __init__(self, items: list[str]) -> None:
        self.parent = {i: i for i in items}

    def find(self, x: str) -> str:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[max(ra, rb)] = min(ra, rb)


def _link_groups(frame: pd.DataFrame, groups: pd.Series, columns: dict[str, str]) -> _UnionFind:
    """Merge groups that contain duplicate plots or an aggregate and its source record."""
    uf = _UnionFind(sorted(groups.unique()))
    dup_cols = [columns[k] for k in ("hybrid", "location", "year", "plot")]
    if all(c in frame.columns for c in dup_cols):
        keys = frame[dup_cols].astype(str).agg("|".join, axis=1)
        for _, idx in keys.groupby(keys).groups.items():
            gs = groups.loc[idx].unique()
            for g in gs[1:]:
                uf.union(gs[0], g)
    src, rid = columns["aggregate_source"], columns["record_id"]
    if src in frame.columns and rid in frame.columns:
        id_to_group = dict(zip(frame[rid].astype(str), groups))
        for s, g in zip(frame[src], groups):
            if pd.notna(s) and str(s) in id_to_group:
                uf.union(g, id_to_group[str(s)])
    return uf


def _counts(groups: pd.Series, spec_groups: list[str]) -> int:
    return int(groups.isin(spec_groups).sum())


def _fractions(cfg_split: dict) -> tuple[float, float, float]:
    return cfg_split["train_fraction"], cfg_split["tune_fraction"], cfg_split["test_fraction"]


def _sizes(n: int, tune_f: float, test_f: float) -> tuple[int, int, int]:
    n_test = max(1, round(test_f * n))
    n_tune = max(1, round(tune_f * n))
    n_train = n - n_test - n_tune
    if n_train < 1:
        raise ValueError(f"need at least 3 independent groups to form train/tune/test, got {n}")
    return n_train, n_tune, n_test


def _expand(units: list[str], members: dict[str, list[str]]) -> list[str]:
    return sorted(g for u in units for g in members[u])


# --------------------------------------------------------------------------- main API

def make_grouped_split(
    frame: pd.DataFrame,
    group_key: str,
    cfg: dict,
    outputs_dir: Path | str | None = None,
    now: datetime | None = None,
) -> SplitDefinition:
    """Build the grouped split. ``cfg`` is the loaded ``prediction`` config.

    Writes ``<outputs_dir>/split_definition.json`` (timestamped) and a config echo when
    ``outputs_dir`` is given.
    """
    if frame.empty:
        raise ValueError("cannot split an empty frame")
    split_cfg = cfg["split"]
    columns = _cols(split_cfg)
    seed = int(cfg["seeds"]["split"])
    train_f, tune_f, test_f = _fractions(split_cfg)

    groups = group_series(frame, group_key, columns)
    uf = _link_groups(frame, groups, columns)
    members: dict[str, list[str]] = {}
    for g in sorted(groups.unique()):
        members.setdefault(uf.find(g), []).append(g)
    units = sorted(members)

    n_train, n_tune, n_test = _sizes(len(units), tune_f, test_f)
    order = list(np.random.default_rng(seed).permutation(units))
    test_u = order[:n_test]
    tune_u = order[n_test:n_test + n_tune]
    train_u = order[n_test + n_tune:]
    tr, tu, te = (_expand(u, members) for u in (train_u, tune_u, test_u))
    primary = PartitionSpec(tr, tu, te, _counts(groups, tr), _counts(groups, tu), _counts(groups, te))

    future, reason = _future_like(frame, groups, uf, members, columns, split_cfg, tune_f, train_f, seed)

    created = (now or datetime.now(timezone.utc)).isoformat()
    split_id = f"split-{created.replace(':', '').replace('+', 'Z').replace('-', '')[:20]}-s{seed}"
    sd = SplitDefinition(
        split_id=split_id, group_key_type=group_key, seed=seed, created_at=created,
        primary=primary, future_like=future, future_like_skipped_reason=reason,
        columns=columns, fractions={"train": train_f, "tune": tune_f, "test": test_f},
    )
    assert_zero_shared_groups(sd)
    if outputs_dir is not None:
        write_split_definition(sd, outputs_dir, split_cfg)
    return sd


def _future_like(frame, groups, uf, members, columns, split_cfg, tune_f, train_f, seed):
    fl = split_cfg.get("future_like_holdout") or {}
    if not fl.get("enabled", True):
        return None, "future_like_holdout disabled in config"
    min_years = int(fl.get("min_years", 3))
    n_years = int(fl.get("n_years", 1))
    years = sorted(frame[columns["year"]].astype(int).unique())
    if len(years) < min_years:
        return None, f"only {len(years)} year(s) present; at least {min_years} required"
    hold = years[-n_years:]
    year_of = frame[columns["year"]].astype(int)
    test_groups = set(groups[year_of.isin(hold)])
    # Linked groups must travel together: pull in every linked group.
    test_units = {uf.find(g) for g in test_groups}
    rest_units = sorted(u for u in members if u not in test_units)
    if len(rest_units) < 2:
        return None, "too few groups outside the held-out years to form train and tune"
    n_tune = min(len(rest_units) - 1, max(1, round(tune_f / (train_f + tune_f) * len(rest_units))))
    order = list(np.random.default_rng(seed + 1).permutation(rest_units))
    tune_u, train_u = order[:n_tune], order[n_tune:]
    te = _expand(sorted(test_units), members)
    tu, tr = _expand(tune_u, members), _expand(train_u, members)
    return PartitionSpec(tr, tu, te, _counts(groups, tr), _counts(groups, tu), _counts(groups, te),
                         holdout_years=[int(y) for y in hold]), None


def assert_zero_shared_groups(sd: SplitDefinition) -> None:
    for spec in (sd.primary, sd.future_like):
        if spec is None:
            continue
        sets = {p: set(spec.groups(p)) for p in PARTITIONS}
        for a, b in (("train", "tune"), ("train", "test"), ("tune", "test")):
            shared = sets[a] & sets[b]
            if shared:
                raise AssertionError(f"groups shared between {a} and {b}: {sorted(shared)[:5]}")


def assign_partitions(frame: pd.DataFrame, sd: SplitDefinition, partition: str = "primary") -> pd.Series:
    """Partition label ('train'|'tune'|'test') for every record; every record gets exactly one."""
    spec = sd.spec(partition)
    groups = group_series(frame, sd.group_key_type, sd.columns or DEFAULT_COLUMNS)
    lookup = {g: p for p in PARTITIONS for g in spec.groups(p)}
    out = groups.map(lookup)
    if out.isna().any():
        raise ValueError(f"{int(out.isna().sum())} record(s) belong to groups absent from the split definition")
    return out.rename("partition")


def duplicate_aggregate_violations(frame: pd.DataFrame, sd: SplitDefinition, partition: str = "primary") -> int:
    """Number of duplicate-plot / aggregate links that cross partitions (must be 0)."""
    columns = sd.columns or DEFAULT_COLUMNS
    part = assign_partitions(frame, sd, partition)
    bad = 0
    dup_cols = [columns[k] for k in ("hybrid", "location", "year", "plot")]
    if all(c in frame.columns for c in dup_cols):
        keys = frame[dup_cols].astype(str).agg("|".join, axis=1)
        bad += int((part.groupby(keys).nunique() > 1).sum())
    src, rid = columns["aggregate_source"], columns["record_id"]
    if src in frame.columns and rid in frame.columns:
        id_to_part = dict(zip(frame[rid].astype(str), part))
        for s, p in zip(frame[src], part):
            if pd.notna(s) and str(s) in id_to_part and id_to_part[str(s)] != p:
                bad += 1
    return bad


# --------------------------------------------------------------------------- persistence

def write_split_definition(sd: SplitDefinition, outputs_dir: Path | str, split_cfg: dict | None = None) -> Path:
    """Write the timestamped definition and a config echo; returns the definition path."""
    out = Path(outputs_dir)
    out.mkdir(parents=True, exist_ok=True)
    path = out / SPLIT_FILENAME
    path.write_text(json.dumps(sd.to_dict(), indent=2, sort_keys=True), encoding="utf-8")
    echo = {
        "split_id": sd.split_id,
        "created_at": sd.created_at,
        "seed": sd.seed,
        "group_key": sd.group_key_type,
        "split_config": split_cfg or {},
    }
    (out / ECHO_FILENAME).write_text(json.dumps(echo, indent=2, sort_keys=True), encoding="utf-8")
    return path


def load_split_definition(outputs_dir: Path | str) -> SplitDefinition:
    path = Path(outputs_dir) / SPLIT_FILENAME
    if not path.is_file():
        raise MissingSplitDefinitionError(["split_definition"], outputs_dir)
    return SplitDefinition.from_dict(json.loads(path.read_text(encoding="utf-8")))


def require_definitions(outputs_dir: Path | str, need_tasks: bool = True) -> SplitDefinition:
    """Guard to call before any evaluation; raises naming every missing definition."""
    out = Path(outputs_dir)
    missing = []
    if not (out / SPLIT_FILENAME).is_file():
        missing.append("split_definition")
    if need_tasks and not (out / TASKS_FILENAME).is_file():
        missing.append("task_definitions")
    if missing:
        raise MissingSplitDefinitionError(missing, out)
    return load_split_definition(out)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


__all__ = [
    "MissingSplitDefinitionError", "PartitionSpec", "SplitDefinition", "make_grouped_split",
    "assign_partitions", "assert_zero_shared_groups", "duplicate_aggregate_violations",
    "write_split_definition", "load_split_definition", "require_definitions", "group_series",
    "SPLIT_FILENAME", "TASKS_FILENAME", "ECHO_FILENAME", "math",
]
