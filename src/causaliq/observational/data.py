"""Observed inputs and evaluator-only simulation effects."""

from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd
from numpy.typing import NDArray
from scipy.special import expit

DIGEST = "a49703ca0233ba0a27fa9cda959a38a07f6825def0f7743cf2380ce4e57dd3ef"
BASE = ("age", "educ", "race", "married", "nodegree", "re74", "re75")
SCENARIOS = {"observed": (0.5, 0.0), "weak_overlap": (3.0, 0.0), "hidden": (0.5, 1.0)}


def lalonde(path: Path = Path("data/raw/lalonde.csv")) -> pd.DataFrame:
    """Require the MatchIt variant with PSID controls and stable source row names."""
    if sha256(path.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("unexpected LaLonde source")
    rows = pd.read_csv(path, index_col="rownames")
    if (
        tuple(rows.columns) != ("treat", *BASE, "re78")
        or not rows.index.is_unique
        or rows.isna().any().any()
        or rows.treat.value_counts().to_dict() != {0: 429, 1: 185}
        or set(rows.race) != {"black", "hispan", "white"}
        or not rows[["married", "nodegree"]].isin([0, 1]).all().all()
    ):
        raise ValueError("invalid MatchIt cohort")
    return rows.rename(columns={"re78": "outcome"})


def simulate(
    scenario: str, seed: int, n: int = 1000
) -> tuple[pd.DataFrame, NDArray[np.float64]]:
    """Return observable fields and a separate vector of individual effects."""
    a, b = SCENARIOS[scenario]
    rng = np.random.default_rng(seed)
    x, u, noise = rng.standard_normal((3, n))
    z = rng.integers(2, size=n)
    t = rng.binomial(1, expit(a * x + z - 0.5 + b * u))
    effect = 1.0 + z.astype(np.float64)
    y = 2 * x + x**2 + z + noise + 2 * b * u + t * effect
    return pd.DataFrame({"x": x, "z": z, "treat": t, "outcome": y}), effect
