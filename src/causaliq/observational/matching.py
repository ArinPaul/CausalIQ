"""Outcome-blind propensity design, then target-aligned earnings comparisons."""

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from numpy.typing import NDArray
from scipy.special import expit
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.preprocessing import StandardScaler

from causaliq.observational.data import BASE

type Index = NDArray[np.int64]
type Vector = NDArray[np.float64]


@dataclass(frozen=True)
class Design:
    """Positional indices refer to the original validated customer order."""

    treated: Index
    controls: Index
    kept: Index
    matched: Index
    logits: Vector
    caliper: float
    outside: int
    baseline: pd.DataFrame
    regression: pd.DataFrame


def pair(scores: Vector, treated: Index, controls: Index, width: float) -> tuple[Index, Index]:
    """Greedy 1:1 logit matching without replacement, restricted to control support."""
    available = np.ones(len(controls), dtype=bool)
    left, right = [], []
    values = scores[controls]
    lower, upper = values.min(), values.max()
    for i in treated[np.argsort(-scores[treated], kind="stable")]:
        if not lower <= scores[i] <= upper:
            continue
        distances = np.where(available, np.abs(values - scores[i]), np.inf)
        j = int(distances.argmin())
        if distances[j] <= width:
            left.append(i)
            right.append(controls[j])
            available[j] = False
    return np.asarray(left, dtype=np.int64), np.asarray(right, dtype=np.int64)


def design(frame: pd.DataFrame) -> Design:
    """Reject all fields outside the two prespecified baseline schemas."""
    fields = BASE if "race" in frame else ("x", "z")
    if (
        set(frame) != {*fields, "treat"}
        or not frame.index.is_unique
        or not frame.columns.is_unique
        or frame.isna().any().any()
        or set(frame.treat) != {0, 1}
    ):
        raise ValueError("invalid unit, arm or baseline schema")
    x = pd.get_dummies(frame[list(fields)], dtype=float).astype(float)
    scores = x.drop(columns=["race_white"]) if "race" in frame else x.copy()
    t = np.flatnonzero(frame.treat.to_numpy() == 1)
    c = np.flatnonzero(frame.treat.to_numpy() == 0)
    if min(len(t), len(c)) < 2 or not np.isfinite(x.to_numpy()).all():
        raise ValueError("insufficient or invalid baseline observations")
    matrix = StandardScaler().fit_transform(scores)
    if np.linalg.matrix_rank(matrix) < matrix.shape[1]:
        raise ValueError("redundant baseline columns")
    fit = LogisticRegression(alpha=0.0, max_iter=1000, tol=1e-9).fit(matrix, frame.treat)
    if fit.n_iter_.max() >= 1000:
        raise ValueError("propensity model failed to converge")
    logits = fit.decision_function(matrix)
    pooled = np.sqrt(
        ((len(t) - 1) * logits[t].var(ddof=1) + (len(c) - 1) * logits[c].var(ddof=1))
        / (len(t) + len(c) - 2)
    )
    width = float(0.2 * pooled)
    kept, matched = pair(logits, t, c, width)
    if len(kept) < 2:
        raise ValueError("insufficient matches")
    outside = int(((logits[t] < logits[c].min()) | (logits[t] > logits[c].max())).sum())
    if "x" in x:
        x["x_squared"] = x.x**2
        scores["x_squared"] = x.x_squared
    return Design(t, c, kept, matched, logits, width, outside, x, scores)


def balance(d: Design) -> dict[str, dict[str, float | None]]:
    """Signed SMD uses the fixed original pooled SD. Undefined ratios remain null."""
    x = d.baseline.to_numpy()
    denom = np.sqrt((x[d.treated].var(axis=0, ddof=1) + x[d.controls].var(axis=0, ddof=1)) / 2)
    if (denom == 0).any():
        raise ValueError("no within-arm variability")
    result: dict[str, dict[str, float | None]] = {str(k): {} for k in d.baseline}
    for label, t, c in (("before", d.treated, d.controls), ("after", d.kept, d.matched)):
        diff = (x[t].mean(axis=0) - x[c].mean(axis=0)) / denom
        vt, vc = x[t].var(axis=0, ddof=1), x[c].var(axis=0, ddof=1)
        for i, field in enumerate(result.values()):
            field[label] = float(diff[i])
            field[label + "_variance_ratio"] = float(vt[i] / vc[i]) if vc[i] > 0 else None
    return result


def evaluate(rows: pd.DataFrame) -> tuple[Design, dict[str, Any]]:
    """Compare retained treated means with all controls, regression and paired controls."""
    d = design(rows.drop(columns="outcome"))
    y = rows.outcome.to_numpy(float)
    if not np.isfinite(y).all():
        raise ValueError("invalid outcome")
    x = d.regression.to_numpy()
    model = LinearRegression().fit(x[d.controls], y[d.controls])

    def baselines(target: Index) -> dict[str, float]:
        return {
            "crude": float(y[target].mean() - y[d.controls].mean()),
            "regression": float((y[target] - model.predict(x[target])).mean()),
        }

    probs = expit(d.logits)
    stats = balance(d)
    return d, {
        "treated": len(d.treated),
        "controls": len(d.controls),
        "pairs": len(d.kept),
        "outside": d.outside,
        "caliper": d.caliper,
        "control_range": [float(probs[d.controls].min()), float(probs[d.controls].max())],
        "full": baselines(d.treated),
        "retained": {**baselines(d.kept), "matching": float((y[d.kept] - y[d.matched]).mean())},
        "balance": stats,
        "flags": [k for k, v in stats.items() if abs(v["after"] or 0) > 0.10],
    }
