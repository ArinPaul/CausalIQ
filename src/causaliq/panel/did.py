"""Unconditional group-time differences with never-treated controls."""

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from numpy.typing import NDArray
from scipy.stats import t

from causaliq.panel.data import validate

type Vector = NDArray[np.float64]


def demean(x: Vector) -> Vector:
    """Residualize a balanced matrix against county and year indicators."""
    return x - x.mean(axis=0) - x.mean(axis=1, keepdims=True) + x.mean()


@dataclass
class Cell:
    cohort: int
    event: int
    treatment: Vector
    control: Vector
    states: NDArray[np.int64]


def cluster_variance(values: Vector, states: NDArray[np.int64]) -> float:
    """Variance of a county-weighted mean with independent state clusters."""
    _, codes = np.unique(states, return_inverse=True)
    scores = np.bincount(codes, weights=values - values.mean()) / len(values)
    g = len(scores)
    if g < 2:
        raise ValueError("need independent clusters")
    return float(scores @ scores * g / (g - 1))


def summarize(cells: list[Cell], controls: NDArray[np.int64]) -> dict[str, Any]:
    """Combine cohort changes at a common event time, accounting for reused controls."""
    n = sum(len(c.treatment) for c in cells)
    weights = np.array([len(c.treatment) / n for c in cells])
    treated = float(weights @ np.array([c.treatment.mean() for c in cells]))
    combined = weights @ np.stack([c.control for c in cells])
    effect = treated - float(combined.mean())
    clusters = [len(np.unique(c.states)) for c in cells]
    nc = len(np.unique(controls))
    support = min(*clusters, nc)
    se = low = high = None
    if support >= 10 and cells[0].event != -1:
        variance = cluster_variance(combined, controls) + sum(
            w * w * cluster_variance(c.treatment, c.states)
            for w, c in zip(weights, cells, strict=True)
        )
        se = float(np.sqrt(variance))
        margin = float(t.ppf(0.975, support - 1)) * se
        low, high = effect - margin, effect + margin
    return {
        "event": cells[0].event,
        "cohorts": [c.cohort for c in cells],
        "weights": weights.tolist(),
        "counties": n,
        "treated_states": sum(clusters),
        "states_per_cohort": clusters,
        "control_states": nc,
        "control_counties": len(controls),
        "before_after": treated,
        "comparison": float(combined.mean()),
        "did": effect,
        "se": se,
        "low": low,
        "high": high,
    }


def estimate(rows: pd.DataFrame, *, detail: bool = True) -> dict[str, Any]:
    """Estimate cohort, event and placebo contrasts, plus a diagnostic TWFE slope."""
    data = validate(rows)
    years = sorted(int(y) for y in data.year.unique())
    y = data.y.to_numpy(float).reshape(-1, len(years))
    policy = data.exposed.to_numpy(float).reshape(y.shape)
    state = data.state.to_numpy()[:: len(years)]
    first = data["first"].to_numpy()[:: len(years)]
    never = first == 0
    cells: dict[int, list[Cell]] = {}
    for g in sorted(int(x) for x in set(first) if x):
        selected = first == g
        base = years.index(g) - 1
        for j, year in enumerate(years):
            event = year - g
            if not detail and event not in (-2, 0):
                continue
            change = y[:, j] - y[:, base]
            cells.setdefault(event, []).append(
                Cell(g, event, change[selected], change[never], state[selected])
            )
    events = {str(e): summarize(v, state[never]) for e, v in sorted(cells.items())}
    contrasts = (
        [summarize([c], state[never]) for group in cells.values() for c in group]
        if detail
        else []
    )
    residual = demean(policy)
    twfe = float(np.sum(residual * demean(y)) / np.sum(residual**2))
    return {
        "events": events,
        "cells": contrasts,
        "twfe": twfe,
        "placebo": -events["-2"]["did"] if "-2" in events else None,
    }
