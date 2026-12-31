"""Two independent arms. All contrasts are treatment minus control."""

from math import asin, ceil, sin, sqrt
from typing import NamedTuple

import numpy as np
from numpy.typing import NDArray
from scipy import stats
from statsmodels.stats.power import NormalIndPower
from statsmodels.stats.proportion import confint_proportions_2indep, proportions_ztest


class Estimate(NamedTuple):
    difference: float
    low: float
    high: float
    p: float
    method: str


def planning(baseline: float, lift: float, available: int) -> tuple[int, float]:
    """Return required per-arm N and detectable absolute lift at 80% power."""
    if not 0 < baseline < baseline + lift < 1 or available < 1:
        raise ValueError("invalid planning assumptions")
    power = NormalIndPower()
    angle = asin(sqrt(baseline))
    effect = 2 * (asin(sqrt(baseline + lift)) - angle)
    # At equal allocation, power depends on Cohen's h times sqrt(n/2).
    # Reuse the same continuous solution to avoid inconsistent solver tolerances.
    continuous = power.solve_power(effect_size=effect, alpha=0.05, power=0.8)
    required = ceil(continuous)
    detectable = effect * sqrt(continuous / available)
    if angle + detectable / 2 > np.pi / 2:
        raise ValueError("no feasible positive lift at this size")
    return required, sin(angle + detectable / 2) ** 2 - baseline


def conversion(c: int, nc: int, t: int, nt: int) -> Estimate:
    """Use a Newcombe risk-difference interval even for sparse tables."""
    if not (nc > 0 and nt > 0 and 0 <= c <= nc and 0 <= t <= nt):
        raise ValueError("invalid counts or empty arm")
    pooled = (c + t) / (nc + nt)
    if min(nc, nt) * min(pooled, 1 - pooled) < 5:
        p = stats.fisher_exact([[t, nt - t], [c, nc - c]]).pvalue
        method = "Fisher exact"
    else:
        _, p = proportions_ztest([t, c], [nt, nc])
        method = "pooled z"
    low, high = confint_proportions_2indep(t, nt, c, nc, method="newcomb", compare="diff")
    return Estimate(t / nt - c / nc, float(low), float(high), float(p), method)


def allocation(sizes: list[int]) -> float:
    """Chi-square goodness of fit against equal allocation."""
    if len(sizes) < 2 or min(sizes) < 0 or sum(sizes) < 5 * len(sizes):
        raise ValueError("insufficient counts for allocation check")
    return float(stats.chisquare(sizes).pvalue)


def spend(
    control: NDArray[np.float64],
    email: NDArray[np.float64],
    seed: int = 2026,
    draws: int = 2000,
) -> dict[str, float | None]:
    """Include zeros. Resample customers independently per arm in bounded batches."""
    for a in (control, email):
        if len(a) < 2 or not np.isfinite(a).all() or min(a) < 0:
            raise ValueError("invalid spend")
    diff = email.mean() - control.mean()
    rng = np.random.default_rng(seed)

    def means(a: NDArray[np.float64]) -> NDArray[np.float64]:
        return np.concatenate(
            [
                rng.choice(a, (min(32, draws - i), len(a))).mean(axis=1)
                for i in range(0, draws, 32)
            ]
        )

    lo, hi = np.quantile(means(email) - means(control), [0.025, 0.975])
    ranks = stats.mannwhitneyu(email, control, method="asymptotic")
    result: dict[str, float | None] = {
        "difference": float(diff),
        "bootstrap_low": float(lo),
        "bootstrap_high": float(hi),
        "rank_p": float(ranks.pvalue),
        "superiority": float(ranks.statistic / (len(control) * len(email))),
        "welch_p": None,
        "welch_low": None,
        "welch_high": None,
    }
    if np.ptp(control) or np.ptp(email):
        test = stats.ttest_ind(email, control, equal_var=False)
        ci = test.confidence_interval()
        result.update(
            welch_p=float(test.pvalue), welch_low=float(ci.low), welch_high=float(ci.high)
        )
    return result
