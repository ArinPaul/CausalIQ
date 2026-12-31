"""Out-of-fold nuisance predictions and orthogonal scores for a population ATE."""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from numpy.typing import NDArray
from scipy.stats import t as student
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

type Vector = NDArray[np.float64]
SPECS = ("full", "wrong_outcome", "wrong_propensity", "both_wrong", "boosted")


@dataclass(frozen=True)
class Predictions:
    """Each row receives exactly one prediction per nuisance, from other folds."""

    e: Vector
    m0: Vector
    m1: Vector
    fold: NDArray[np.int64]


def crossfit(rows: pd.DataFrame, spec: str, seed: int) -> Predictions:
    """Accept only the complete synthetic study schema. No oracle fields."""
    if (
        spec not in SPECS
        or set(rows) != {"x", "z", "treat", "outcome"}
        or not rows.columns.is_unique
        or not rows.index.is_unique
        or not np.isfinite(rows.to_numpy(float)).all()
        or set(rows.treat) != {0, 1}
        or rows.treat.value_counts().min() < 5
    ):
        raise ValueError("invalid design, nonfinite data, duplicate units or insufficient arms")
    x = rows[["x", "z"]].to_numpy(float)
    y = rows.outcome.to_numpy(float)
    t = rows.treat.to_numpy(int)
    e, m0, m1 = np.full((3, len(y)), np.nan)
    folds = np.full(len(y), -1, dtype=np.int64)
    basis = np.column_stack((x, x[:, 0] ** 2))
    if spec in ("wrong_outcome", "both_wrong"):
        basis = x[:, :1]
    splitter = StratifiedKFold(n_splits=5, shuffle=True, random_state=seed)
    for fold, (train, test) in enumerate(splitter.split(x, t)):
        folds[test] = fold
        options = dict(
            max_iter=30,
            max_leaf_nodes=7,
            min_samples_leaf=20,
            early_stopping=False,
            random_state=seed + fold,
        )
        if spec in ("wrong_propensity", "both_wrong"):
            e[test] = t[train].mean()
        else:
            classifier = (
                HistGradientBoostingClassifier(**options)
                if spec == "boosted"
                else make_pipeline(
                    StandardScaler(), LogisticRegression(alpha=0.0, max_iter=500, tol=1e-9)
                )
            )
            classifier.fit(x[train], t[train])
            e[test] = classifier.predict_proba(x[test])[:, 1]
        for arm, pred in enumerate((m0, m1)):
            subset = train[t[train] == arm]
            features = x if spec == "boosted" else basis
            model = (
                HistGradientBoostingRegressor(**options)
                if spec == "boosted"
                else make_pipeline(StandardScaler(), LinearRegression())
            )
            model.fit(features[subset], y[subset])
            pred[test] = model.predict(features[test])
    if (folds < 0).any() or not np.isfinite(np.column_stack((e, m0, m1))).all():
        raise ValueError("incomplete out-of-fold predictions")
    return Predictions(e, m0, m1, folds)


def scores(y: Vector, t: Vector, p: Predictions, clip: float) -> tuple[Vector, Vector, Vector]:
    """Return outcome, inverse-weighted and augmented scores in outcome units."""
    if not 0 < clip < 0.5 or not (y.shape == t.shape == p.e.shape == p.m0.shape == p.m1.shape):
        raise ValueError("invalid clipping or shapes")
    e = np.clip(p.e, clip, 1 - clip)
    reg = p.m1 - p.m0
    ipw = t * y / e - (1 - t) * y / (1 - e)
    return reg, ipw, reg + t * (y - p.m1) / e - (1 - t) * (y - p.m0) / (1 - e)


def estimate(rows: pd.DataFrame, spec: str, seed: int) -> dict[str, float]:
    """Return diagnostic estimates, intervals and overlap on the same cohort."""
    p = crossfit(rows, spec, seed)
    y, t = rows.outcome.to_numpy(float), rows.treat.to_numpy(float)
    reg, ipw, aug = scores(y, t, p, 0.01)
    _, alt_ipw, alt = scores(y, t, p, 0.05)
    a, b = y[t == 1], y[t == 0]
    va, vb = a.var(ddof=1) / len(a), b.var(ddof=1) / len(b)
    df = (va + vb) ** 2 / (va**2 / (len(a) - 1) + vb**2 / (len(b) - 1)) if va + vb else 1.0
    crude = a.mean() - b.mean()
    half = student.ppf(0.975, df) * np.sqrt(va + vb)
    se = aug.std(ddof=1) / np.sqrt(len(y))
    e = np.clip(p.e, 0.01, 0.99)

    def ess(w: Vector) -> float:
        return float(w.sum() ** 2 / (w @ w))

    n1, n0 = ess(t / e), ess((1 - t) / (1 - e))
    fraction = float(np.mean(p.e != e))
    return {
        "crude": float(crude),
        "crude_low": float(crude - half),
        "crude_high": float(crude + half),
        "regression": float(reg.mean()),
        "ipw": float(ipw.mean()),
        "dml": float(aug.mean()),
        "se": float(se),
        "dml_low": float(aug.mean() - 1.96 * se),
        "dml_high": float(aug.mean() + 1.96 * se),
        "dml_clip05": float(alt.mean()),
        "ipw_clip05": float(alt_ipw.mean()),
        "ess_treated": n1,
        "ess_control": n0,
        "propensity_p01": float(np.quantile(p.e, 0.01)),
        "propensity_p99": float(np.quantile(p.e, 0.99)),
        "clipped": fraction,
        "flag": float(fraction > 0.05 or n1 < 0.1 * len(a) or n0 < 0.1 * len(b)),
    }
