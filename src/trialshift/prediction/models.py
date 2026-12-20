"""Yield-prediction models and ablations (Requirements 9.9, 10.3, 10.5, 11.1-11.4, 11.14).

Models (all fitted on a task's training index only):

* baseline ``ridge`` (default; ``baseline_model`` in config) on environment features, or
  ``training_mean``;
* ML alternatives: ``genomic_ridge`` (ridge on environment + genotype PCs) and ``hgb``
  (``HistGradientBoostingRegressor`` on environment + genotype PCs);
* ablations by feature masking: ``<model>_env_only`` and ``<model>_genotype_only``.

Genotype reduction (centered TruncatedSVD of the hybrid x SNP matrix) is fitted on the
training hybrids inside ``fit``; its method and parameters are returned as data by
``genotype_reduction_record`` so the caller can write them to the Decision_Log before
any test evaluation. Models whose inputs are unavailable are skipped with a reason.
Memory: SVD runs at hybrid level (not plot level); features are float32.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Sequence

import numpy as np
import pandas as pd
from sklearn.decomposition import TruncatedSVD
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge

LABEL_RETROSPECTIVE = "uses Retrospective_Features"
LABEL_PRE_PLANTING = "uses only information available before planting"

BASELINES = ("ridge", "training_mean")


def feature_information_label(env_cols_used: Sequence[str], retrospective_cols: Sequence[str]) -> str:
    """Retrospective label when any realized growing-season weather covariate is used."""
    if set(env_cols_used) & set(retrospective_cols):
        return LABEL_RETROSPECTIVE
    return LABEL_PRE_PLANTING


def genotype_reduction_record(
    cfg: dict, n_snps: int | None, n_train_hybrids: int | None, split_id: str | None = None
) -> dict[str, Any]:
    """Decision_Log payload describing the genotype reduction (to be written before test evaluation)."""
    m = cfg.get("models", {})
    red = m.get("genotype_reduction", {})
    n_req = int(red.get("n_components", 50))  # noqa: param (fallback; value lives in configs/prediction.yaml)
    n_eff = n_req
    if n_snps is not None and n_train_hybrids is not None:
        n_eff = max(1, min(n_req, n_snps - 1, n_train_hybrids - 1))
    return {
        "decision": "genotype_reduction",
        "method": red.get("method", "truncated_svd"),
        "n_components_requested": n_req,
        "n_components_effective": n_eff,
        "centering": "SNP means from training hybrids; missing genotypes imputed with them",
        "fitted_on": "training partition hybrids only, refit inside each training fold",
        "seed": cfg.get("seeds", {}).get("model"),
        "n_snps": n_snps,
        "n_train_hybrids": n_train_hybrids,
        "split_id": split_id,
        "recorded_before_test_evaluation": True,
    }


class GenotypeReducer:
    """Centered TruncatedSVD fitted on training hybrids' SNP matrix."""

    def __init__(self, n_components: int, seed: int) -> None:
        self.n_components, self.seed = n_components, seed

    def fit(self, geno: pd.DataFrame) -> "GenotypeReducer":
        x = geno.to_numpy(dtype=np.float32, copy=True)
        self.mean_ = np.nanmean(x, axis=0)
        self.mean_ = np.where(np.isnan(self.mean_), 0.0, self.mean_).astype(np.float32)
        self.columns_ = list(geno.columns)
        n = max(1, min(self.n_components, x.shape[0] - 1, x.shape[1] - 1))
        self.svd_ = TruncatedSVD(n_components=n, random_state=self.seed)
        self.svd_.fit(self._center(x))
        self.n_components_ = n
        self.explained_variance_ratio_sum_ = float(self.svd_.explained_variance_ratio_.sum())
        return self

    def _center(self, x: np.ndarray) -> np.ndarray:
        x = np.where(np.isnan(x), self.mean_, x)
        return (x - self.mean_).astype(np.float32)

    def transform(self, geno: pd.DataFrame) -> pd.DataFrame:
        x = geno.reindex(columns=self.columns_).to_numpy(dtype=np.float32)
        pcs = self.svd_.transform(self._center(x)).astype(np.float32)
        return pd.DataFrame(pcs, index=geno.index, columns=[f"gPC{i + 1}" for i in range(pcs.shape[1])])


@dataclass
class YieldModel:
    name: str
    kind: str  # training_mean | ridge | hgb
    feature_groups: tuple[str, ...]  # subset of ("env", "genotype")
    env_cols: list[str]
    retrospective_cols: list[str]
    hybrid_col: str
    target_col: str
    seed: int
    params: dict[str, Any] = field(default_factory=dict)
    n_components: int = 50  # noqa: param (fallback; value lives in configs/prediction.yaml)
    role: str = "ml"  # baseline | ml | ablation
    ablation_of: str | None = None

    @property
    def uses_env(self) -> bool:
        return "env" in self.feature_groups

    @property
    def uses_genotype(self) -> bool:
        return "genotype" in self.feature_groups

    @property
    def feature_information_label(self) -> str:
        used = self.env_cols if self.uses_env else []
        return feature_information_label(used, self.retrospective_cols)

    def describe(self) -> dict[str, Any]:
        return {
            "name": self.name, "kind": self.kind, "role": self.role, "ablation_of": self.ablation_of,
            "feature_groups": list(self.feature_groups),
            "env_columns": list(self.env_cols) if self.uses_env else [],
            "feature_information_label": self.feature_information_label,
            "params": dict(self.params),
            "genotype_reduction": ({"method": "truncated_svd", "n_components": self.n_components}
                                   if self.uses_genotype else None),
        }

    # ------------------------------------------------------------------ features
    def _pcs_for(self, rows: pd.DataFrame, geno: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
        hy = rows[self.hybrid_col]
        known = hy.isin(self._pc_table.index).to_numpy()
        pcs = np.zeros((len(rows), self._pc_table.shape[1]), dtype=np.float32)  # 0 = training mean
        if known.any():
            pcs[known] = self._pc_table.reindex(hy[known]).to_numpy(dtype=np.float32)
        return pcs, known

    def _matrix(self, rows: pd.DataFrame, geno: pd.DataFrame | None) -> tuple[np.ndarray, np.ndarray]:
        parts, known = [], np.ones(len(rows), dtype=bool)
        if self.uses_env:
            e = rows[self.env_cols].to_numpy(dtype=np.float32)
            e = np.where(np.isnan(e), self._env_median, e)
            parts.append((e - self._env_mean) / self._env_std)
        if self.uses_genotype:
            pcs, known = self._pcs_for(rows, geno)
            parts.append(pcs)
        return np.hstack(parts).astype(np.float32), known

    # ------------------------------------------------------------------ fit/predict
    def fit(self, frame: pd.DataFrame, genotype: pd.DataFrame | None, train_index: Sequence) -> "YieldModel":
        train = frame.loc[list(train_index)]
        y_all = train[self.target_col].to_numpy(dtype=np.float64)
        ok = ~np.isnan(y_all)
        train, y = train[ok], y_all[ok]
        if len(train) == 0:
            raise ValueError("no training records with a non-missing target")
        self.n_missing_genotype_train_ = 0
        if self.kind == "training_mean":
            self.mean_ = float(y.mean())
            return self
        if self.uses_env:
            e = train[self.env_cols].to_numpy(dtype=np.float32)
            self._env_median = np.nan_to_num(np.nanmedian(e, axis=0), nan=0.0).astype(np.float32)
            e = np.where(np.isnan(e), self._env_median, e)
            self._env_mean = e.mean(axis=0)
            std = e.std(axis=0)
            self._env_std = np.where(std > 0, std, 1.0).astype(np.float32)
        if self.uses_genotype:
            hy = train[self.hybrid_col]
            hy_u = pd.Index(hy.unique())
            g = genotype.reindex(hy_u.intersection(genotype.index))
            if len(g) < 2:
                raise ValueError("fewer than 2 training hybrids with genotype data")
            self.reducer_ = GenotypeReducer(self.n_components, self.seed).fit(g)
            self._pc_table = self.reducer_.transform(genotype)  # all hybrids, projected with train-fitted SVD
            has = hy.isin(genotype.index).to_numpy()
            self.n_missing_genotype_train_ = int((~has).sum())
            train, y = train[has], y[has]
        x, _ = self._matrix(train, genotype)
        if self.kind == "ridge":
            self.est_ = Ridge(alpha=float(self.params.get("alpha", 1.0))).fit(x, y)
        elif self.kind == "hgb":
            p = {k: v for k, v in self.params.items()}
            self.est_ = HistGradientBoostingRegressor(random_state=self.seed, **p).fit(x, y)
        else:
            raise ValueError(f"unknown model kind {self.kind!r}")
        return self

    def predict(self, frame: pd.DataFrame, genotype: pd.DataFrame | None, index: Sequence) -> np.ndarray:
        rows = frame.loc[list(index)]
        if self.kind == "training_mean":
            return np.full(len(rows), self.mean_)
        x, known = self._matrix(rows, genotype)
        self.n_missing_genotype_predict_ = int((~known).sum())
        return self.est_.predict(x)


def _seed(cfg: dict) -> int:
    return int(cfg.get("seeds", {}).get("model", 0))


def build_models(
    cfg: dict,
    frame: pd.DataFrame,
    env_cols: Sequence[str],
    genotype: pd.DataFrame | None,
    target_col: str = "yield",
) -> tuple[list[YieldModel], list[dict[str, str]]]:
    """Build the baseline, ML alternatives and ablations; skip those whose inputs are missing.

    Returns ``(models, skipped)`` where each skipped entry has ``model``, ``reason`` and
    ``status == "not evaluated"``.
    """
    m = cfg.get("models", {})
    cols = cfg.get("split", {}).get("columns", {})
    hybrid_col = cols.get("hybrid", "hybrid")
    retro = list(m.get("retrospective_feature_columns", []))
    seed = _seed(cfg)
    n_comp = int(m.get("genotype_reduction", {}).get("n_components", 50))  # noqa: param (fallback; value lives in configs/prediction.yaml)
    env = [c for c in env_cols if c in frame.columns and pd.api.types.is_numeric_dtype(frame[c])
           and not frame[c].isna().all()]
    env_missing = [c for c in env_cols if c not in env]

    skipped: list[dict[str, str]] = []

    def skip(name: str, reason: str) -> None:
        skipped.append({"model": name, "reason": reason, "status": "not evaluated"})

    env_reason = None
    if not env:
        env_reason = ("no usable numeric environment columns"
                      + (f" (unavailable: {env_missing})" if env_missing else ""))
    geno_reason = None
    if genotype is None or genotype.shape[0] == 0 or genotype.shape[1] == 0:
        geno_reason = "genotype matrix unavailable"
    elif hybrid_col not in frame.columns:
        geno_reason = f"hybrid column '{hybrid_col}' missing from records"
    elif not frame[hybrid_col].isin(genotype.index).any():
        geno_reason = "no record's hybrid appears in the genotype matrix"
    if target_col not in frame.columns:
        reason = f"target column '{target_col}' missing"
        for n in ("baseline", "genomic_ridge", "hgb"):
            skip(n, reason)
        return [], skipped

    def mk(name, kind, groups, params, role, ablation_of=None):
        return YieldModel(name=name, kind=kind, feature_groups=groups, env_cols=env, retrospective_cols=retro,
                          hybrid_col=hybrid_col, target_col=target_col, seed=seed, params=params,
                          n_components=n_comp, role=role, ablation_of=ablation_of)

    models: list[YieldModel] = []
    base = cfg.get("baseline_model", "ridge")
    if base not in BASELINES:
        raise ValueError(f"baseline_model must be one of {BASELINES}, got {base!r}")
    if base == "training_mean":
        models.append(mk("training_mean", "training_mean", (), {}, "baseline"))
    elif env_reason:
        skip("ridge", env_reason)
    else:
        models.append(mk("ridge", "ridge", ("env",), {"alpha": float(m.get("ridge_alpha", 1.0))}, "baseline"))

    hgb_params = {k: v for k, v in dict(m.get("hist_gradient_boosting", {})).items()}
    specs = [
        ("genomic_ridge", "ridge", {"alpha": float(m.get("genomic_ridge_alpha", 1.0))}),
        ("hgb", "hgb", hgb_params),
    ]
    for name, kind, params in specs:
        if env_reason or geno_reason:
            skip(name, "; ".join(r for r in (env_reason, geno_reason) if r))
        else:
            models.append(mk(name, kind, ("env", "genotype"), params, "ml"))
        if env_reason:
            skip(f"{name}_env_only", env_reason)
        else:
            models.append(mk(f"{name}_env_only", kind, ("env",), params, "ablation", name))
        if geno_reason:
            skip(f"{name}_genotype_only", geno_reason)
        else:
            models.append(mk(f"{name}_genotype_only", kind, ("genotype",), params, "ablation", name))
    return models, skipped
