"""Campaign policies evaluated by randomized assignment, never by actual exposure."""

from typing import Any

import numpy as np
import pandas as pd
from numpy.typing import NDArray
from scipy.stats import chisquare

from causaliq.uplift.models import CANDIDATES, Scores, Vector, tie_keys

type Record = dict[str, Any]
type Keys = NDArray[np.uint64]
BASE = {"contribution": 40.0, "cost": 0.05, "budget": 0.20, "draws": 2000, "seed": 7200}


def gain(t: Vector, y: Vector) -> Vector:
    """Unbiased randomized contrast at e=0.5, positive for treated conversions."""
    if t.shape != y.shape or t.ndim != 1 or set(t) != {0, 1} or not np.isin(y, [0, 1]).all():
        raise ValueError("need two randomized arms and binary conversion")
    return 2 * (2 * t - 1) * y


def order(score: Vector, keys: Keys) -> NDArray[np.int64]:
    """Rank descending with an outcome-independent secondary key."""
    if score.shape != keys.shape or not np.isfinite(score).all():
        raise ValueError("invalid score")
    return np.lexsort((keys, -score))


def size(n: int) -> int:
    return int(n * BASE["budget"])


def ranked_gain(score: Vector, keys: Keys, contrast: Vector) -> float:
    """Incremental conversions per 1,000 eligible customers under the cap."""
    top = order(score, keys)[: size(len(keys))]
    return float(contrast[top].sum() * 1000 / len(keys))


def select(scores: Scores, keys: Keys, contrast: Vector) -> tuple[str, dict[str, float]]:
    """Identical reach and positive margin make conversion gain the decision criterion."""
    values = {k: ranked_gain(scores[k], keys, contrast) for k in CANDIDATES}
    return max(CANDIDATES, key=lambda k: values[k]), values


def bins(score: Vector, keys: Keys, contrast: Vector) -> list[Record]:
    """Rank quintiles, highest first. Observed contrasts are noisy group averages."""
    return [
        {
            "n": len(ix),
            "predicted": float(score[ix].mean()),
            "effect": float(contrast[ix].mean()),
        }
        for ix in np.array_split(order(score, keys), 5)
    ]


def synthetic_metrics(scores: Scores, keys: Keys, truth: Vector) -> Record:
    """Root PEHE and calibration apply only to models predicting causal effects."""
    oracle = ranked_gain(truth, keys, truth)
    metrics: Record = {}
    for name, s in scores.items():
        value = ranked_gain(s, keys, truth)
        m = {"gain": value, "regret": oracle - value}
        if name != "response":
            m["root_pehe"] = float(np.sqrt(np.mean((s - truth) ** 2)))
            m["calibration"] = float(
                np.mean([abs(b["predicted"] - b["effect"]) for b in bins(s, keys, truth)])
            )
        metrics[name] = m
    return metrics


def diagnostics(features: pd.DataFrame, t: Vector) -> Record:
    """Check final randomization using only baseline features and assignment."""
    x = pd.get_dummies(features, dtype=float).astype(float)
    a, b = x[t == 0], x[t == 1]
    if min(len(a), len(b)) < 5 or not np.isfinite(x.to_numpy()).all():
        raise ValueError("insufficient or incomplete arms")
    scale = np.sqrt((a.var() + b.var()) / 2)
    diff = abs(a.mean() - b.mean())
    if ((scale == 0) & (diff != 0)).any():
        raise ValueError("complete separation")
    largest = float((diff / scale.where(scale > 0, 1)).max())
    p = float(chisquare([len(a), len(b)]).pvalue)
    return {
        "control": len(a),
        "email": len(b),
        "allocation_p": p,
        "max_smd": largest,
        "passed": p >= 0.001 and largest <= 0.1,
    }


def bootstrap(scores: Scores, keys: Keys, contrast: Vector, draws: int) -> Record:
    """Resample customers jointly. Duplicate customers retain their original score."""
    n = len(keys)
    rng = np.random.default_rng(int(BASE["seed"]))
    k = size(n)
    # Repeated draws of a unit have identical outcomes. Apply their multiplicities
    # in locked rank order, including a partial last multiplicity at the budget.
    rankings = {name: order(s, keys) for name, s in scores.items()}
    values = {name: np.zeros(draws) for name in [*scores, "random", "all", "none"]}
    for j in range(draws):
        freq = np.bincount(rng.integers(n, size=n), minlength=n)
        values["all"][j] = np.sum(freq * contrast) * 1000 / n
        values["random"][j] = values["all"][j] * k / n
        for name, index in rankings.items():
            counts = freq[index]
            cumulative = counts.cumsum()
            end = int(cumulative.searchsorted(k))
            amount = np.sum(counts[: end + 1] * contrast[index[: end + 1]])
            values[name][j] = (amount - (cumulative[end] - k) * contrast[index[end]]) * 1000 / n
    net = {
        key: v * BASE["contribution"]
        - 1000 * BASE["cost"] * (1 if key == "all" else 0 if key == "none" else k / n)
        for key, v in values.items()
    }

    def interval(v: Vector) -> list[float]:
        return [float(x) for x in np.quantile(v, [0.025, 0.975])]

    return {
        key: {
            "net_ci": interval(v),
            "vs_random_ci": interval(v - net["random"]),
            "gain_ci": interval(values[key]),
        }
        for key, v in net.items()
    }


def evaluate(
    features: pd.DataFrame, t: Vector, y: Vector, scores: Scores, draws: int = 2000
) -> Record:
    """Score the locked challenger and response ranker against policy baselines."""
    contrast = gain(t, y)
    n = len(features)
    if n != len(t) or not features.index.is_unique or set(scores) != {"uplift", "response"}:
        raise ValueError("invalid evaluation cohort")
    health = diagnostics(features, t)
    keys = tie_keys(features.index)
    rate = size(n) / n
    intervals = bootstrap(scores, keys, contrast, draws)
    full = float(1000 * contrast.mean())
    gains = {
        "none": 0.0,
        "all": full,
        "random": full * rate,
        **{key: ranked_gain(s, keys, contrast) for key, s in scores.items()},
    }
    policies: Record = {}
    for name, g in gains.items():
        reach = 0.0 if name == "none" else 1.0 if name == "all" else rate
        policies[name] = {
            "reach": reach,
            "gain": g,
            "net": g * BASE["contribution"] - 1000 * reach * BASE["cost"],
            **intervals[name],
        }
    curves: Record = {}
    for name, s in scores.items():
        ranked = contrast[order(s, keys)]
        cumulative = np.r_[0.0, np.cumsum(ranked)] * 1000 / n
        area = float(np.trapezoid(cumulative, dx=1 / n))
        ix = np.linspace(0, n, 101).astype(int)
        curves[name] = {
            "auuc": area,
            "qini": area - full / 2,
            "reach": (ix / n).tolist(),
            "gain": cumulative[ix].tolist(),
        }
    u = policies["uplift"]
    delta = u["gain"] - gains["random"]
    sensitivity = [
        {"margin": m, "cost": c, "net": m * u["gain"] - 1000 * rate * c, "vs_random": m * delta}
        for m in (20, 40, 80)
        for c in (0.01, 0.05, 0.20)
    ]
    passed = health["passed"] and min(u["net_ci"][0], u["vs_random_ci"][0]) > 0
    return {
        "decision": "Pilot" if passed else "Defer",
        "health": health,
        "policies": policies,
        "events": int(y.sum()),
        "n": n,
        "contacts": size(n),
        "curves": curves,
        "vs_random": BASE["contribution"] * delta,
        "sensitivity": sensitivity,
        "break_even": u["gain"] * BASE["contribution"] / (1000 * rate),
        "bins": bins(scores["uplift"], keys, contrast),
    }
