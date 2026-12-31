"""Scheduled monitoring and separate fixed-horizon endpoint families."""

import numpy as np
from numpy.typing import NDArray
from scipy.stats import fisher_exact, norm


def look_p(day: int, n: int, c: int, t: int, batch: int) -> float:
    """Exact two-sided p-value after each complete 14-day wave."""
    if day not in (14, 28, 42, 56) or n != batch * (day // 14) or batch <= 0:
        raise ValueError("unscheduled or immature look")
    if not (0 <= c <= n and 0 <= t <= n):
        raise ValueError("invalid cumulative counts")
    return float(fisher_exact([[t, n - t], [c, n - c]]).pvalue)


def summary(values: NDArray[np.float64]) -> dict[str, float]:
    """Summarize independent trial-level measurements."""
    return {
        "mean": float(values.mean()),
        "mcse": float(values.std(ddof=1) / np.sqrt(len(values))),
    }


def first_crossing(path: list[float], threshold: float) -> tuple[bool, int]:
    """Return rejection and 1-based stopping look. No rejection uses the full sample."""
    for i, p in enumerate(path, 1):
        if p <= threshold:
            return True, i
    return False, len(path)


def monitoring(
    rng: np.random.Generator, trials: int, batch: int, lift: float
) -> tuple[dict[str, dict[str, dict[str, float]]], list[list[float]]]:
    """Score the same potential paths under fixed, naive and alpha-spending rules."""
    events = rng.binomial(batch, [0.12, 0.12 + lift], size=(trials, 4, 2)).cumsum(axis=1)
    paths = [
        [look_p(14 * i, batch * i, int(c), int(t), batch) for i, (c, t) in enumerate(trial, 1)]
        for trial in events
    ]
    results = {}
    for name, threshold in (("fixed", 0.05), ("naive", 0.05), ("bonferroni", 0.0125)):
        stops = [
            (p[-1] <= threshold, 4) if name == "fixed" else first_crossing(p, threshold)
            for p in paths
        ]
        results[name] = {
            "rejection": summary(np.array([float(r) for r, _ in stops])),
            "customers": summary(np.array([float(2 * batch * i) for _, i in stops])),
        }
    return results, paths


def adjusted(p: NDArray[np.float64]) -> dict[str, NDArray[np.float64]]:
    """Adjust one complete endpoint family, preserving its original order."""
    if p.ndim != 1 or not p.size or not np.isfinite(p).all() or (p < 0).any() or (p > 1).any():
        raise ValueError("expected a complete probability vector")
    order = np.argsort(p)
    restore = np.argsort(order)
    ranked = p[order]
    # Step-down Holm and step-up BH enforce monotonic adjusted values.
    holm = np.maximum.accumulate(ranked * np.arange(p.size, 0, -1))
    scaled = ranked * p.size / np.arange(1, p.size + 1)
    bh = np.minimum.accumulate(scaled[::-1])[::-1]
    return {
        "raw": p,
        "bonferroni": np.minimum(p * p.size, 1.0),
        "holm": np.minimum(holm[restore], 1.0),
        "fdr_bh": np.minimum(bh[restore], 1.0),
    }


def families(
    rng: np.random.Generator, trials: int, size: int, signals: int, shared: float
) -> dict[str, dict[str, dict[str, float]]]:
    """Simulate correlated binary metrics by sharing uniforms within customers."""
    n = 2000
    truth = np.arange(size) < signals

    def totals(rates: NDArray[np.float64]) -> NDArray[np.int64]:
        # Multinomial bins implement shared U < .12 and U < .16 without large arrays.
        k = int(n * shared)
        bins = rng.multinomial(k, [0.12, 0.04, 0.84], size=trials)
        common = bins[:, 0, None] + bins[:, 1, None] * (rates > 0.12)
        return common + rng.binomial(n - k, rates, size=(trials, size))

    c = totals(np.full(size, 0.12))
    t = totals(0.12 + 0.04 * truth)
    pooled = (c + t) / (2 * n)
    p = 2 * norm.sf(np.abs(t - c) / np.sqrt(2 * n * pooled * (1 - pooled)))
    decisions = [adjusted(row) for row in p]
    results = {}
    for method in decisions[0]:
        rejected = np.stack([d[method] for d in decisions]) <= 0.05
        false = rejected[:, ~truth].sum(axis=1)
        metrics = {
            "fwer": summary((false > 0).astype(float)),
            "fdr": summary(false / np.maximum(1, rejected.sum(axis=1))),
        }
        if signals:
            metrics["sensitivity"] = summary(rejected[:, truth].mean(axis=1))
        results[method] = metrics
    return results
