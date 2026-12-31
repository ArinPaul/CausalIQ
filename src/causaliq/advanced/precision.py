"""Covariate adjustment for randomized trials."""

import numpy as np
import pandas as pd
from numpy.typing import NDArray
from statsmodels.regression.linear_model import OLS

type Vector = NDArray[np.float64]


def cuped(rows: pd.DataFrame, baseline: str = "history") -> dict[str, float | str]:
    """Estimate the assignment contrast with HC3 robust uncertainty."""
    if baseline != "history":
        raise ValueError("only pre-campaign history is eligible")
    if not rows.index.is_unique or set(rows.assignment) != {0, 1}:
        raise ValueError("need distinct customers in two arms")
    x, t, y = rows[[baseline, "assignment", "converted"]].to_numpy(dtype=float).T
    if not np.isfinite(np.column_stack((x, t, y))).all() or not np.isin(y, [0, 1]).all():
        raise ValueError("invalid campaign observations")
    raw = OLS(y, np.column_stack((np.ones(len(y)), t))).fit(cov_type="HC3")
    if np.ptp(x) == 0:
        return {"status": "constant baseline, skipped", "raw": float(raw.params[1])}
    design = np.column_stack((np.ones(len(y)), t, x - x.mean()))
    if np.linalg.matrix_rank(design) < 3:
        raise ValueError("baseline perfectly predicts assignment")
    fit = OLS(y, design).fit(cov_type="HC3")
    lo, hi = fit.conf_int()[1]
    return {
        "status": "adjusted",
        "raw": float(raw.params[1]),
        "adjusted": float(fit.params[1]),
        "theta": float(fit.params[2]),
        "low": float(lo),
        "high": float(hi),
        "raw_se": float(raw.bse[1]),
        "adjusted_se": float(fit.bse[1]),
    }


def precision_trial(rng: np.random.Generator, rho: float, trials: int) -> dict[str, float]:
    """Compare unadjusted and pilot-adjusted effects on identical Gaussian trials."""

    def sample() -> tuple[Vector, Vector]:
        x = rng.standard_normal((trials, 1000))
        return x, rho * x + np.sqrt(1 - rho**2) * rng.standard_normal(x.shape)

    xp, yp = sample()
    xp -= xp.mean(axis=1, keepdims=True)
    slope = (xp * yp).sum(axis=1) / (xp * xp).sum(axis=1)
    x, y = sample()
    y[:, 500:] += 0.2
    metrics: dict[str, float] = {}
    for label, values in (("raw", y), ("adjusted", y - slope[:, None] * x)):
        a, b = np.split(values, 2, axis=1)
        error = b.mean(axis=1) - a.mean(axis=1) - 0.2
        se = np.sqrt((a.var(axis=1, ddof=1) + b.var(axis=1, ddof=1)) / 500)
        coverage = float((np.abs(error) <= 1.959964 * se).mean())
        metrics.update(
            {
                label + "_bias": float(error.mean()),
                label + "_variance": float(error.var(ddof=1)),
                label + "_coverage": coverage,
                label + "_coverage_mcse": float(np.sqrt(coverage * (1 - coverage) / trials)),
            }
        )
    metrics["variance_reduction"] = 1 - metrics["adjusted_variance"] / metrics["raw_variance"]
    return metrics
