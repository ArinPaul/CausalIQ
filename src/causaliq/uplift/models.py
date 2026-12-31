"""Fit models on baseline covariates and emit scores without evaluation labels."""

from hashlib import sha256
from time import perf_counter

import numpy as np
import pandas as pd
from econml.grf import CausalForest
from numpy.typing import NDArray
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.preprocessing import OneHotEncoder

from causaliq.experimentation.hillstrom import BASELINE

type Vector = NDArray[np.float64]
type Scores = dict[str, Vector]
CANDIDATES = ("S", "T", "forest")


def tie_keys(ids: pd.Index) -> NDArray[np.uint64]:
    """Independent of assignment, outcomes and model scores."""
    return np.array(
        [int.from_bytes(sha256(f"tie-v1:{i}".encode()).digest()[:8], "big") for i in ids],
        dtype=np.uint64,
    )


def predict(
    train: pd.DataFrame, features: pd.DataFrame, seed: int = 7100
) -> tuple[Scores, dict[str, float]]:
    """Shared train-only encoding, separate potential-outcome and response scores."""
    names = ["x", "z"] if "x" in train else BASELINE
    if (
        set(features) != set(names)
        or set(train) != {*names, "assignment", "converted"}
        or not train.index.is_unique
        or not features.index.is_unique
        or not train.index.intersection(features.index).empty
        or not features.columns.is_unique
        or not train.columns.is_unique
        or train.isna().any().any()
        or features.isna().any().any()
        or set(train.assignment) != {0, 1}
        or not train.converted.isin([0, 1]).all()
    ):
        raise ValueError("invalid feature, overlap, arm or missing value")
    categories = [] if "x" in names else ["history_segment", "zip_code", "channel"]
    encoder = ColumnTransformer(
        [("category", OneHotEncoder(handle_unknown="ignore", sparse_output=False), categories)],
        remainder="passthrough",
    )
    x = encoder.fit_transform(train[names])
    test = encoder.transform(features[names])
    t = train.assignment.to_numpy(int)
    y = train.converted.to_numpy(float)
    options = {"n_estimators": 100, "random_state": seed, "n_jobs": 1}

    def leaf(n: int) -> int:
        return max(20, int(np.ceil(n * 0.01)))

    scores = {"constant": np.full(len(test), y[t == 1].mean() - y[t == 0].mean())}
    start = perf_counter()
    s = RandomForestRegressor(**options, min_samples_leaf=leaf(len(x))).fit(
        np.column_stack((x, t)), y
    )
    scores["S"] = s.predict(np.c_[test, np.ones(len(test))]) - s.predict(
        np.c_[test, np.zeros(len(test))]
    )
    times = {"S": perf_counter() - start}
    start = perf_counter()
    surfaces = []
    for arm in (0, 1):
        mask = t == arm
        model = RandomForestRegressor(**options, min_samples_leaf=leaf(int(mask.sum())))
        surfaces.append(model.fit(x[mask], y[mask]).predict(test))
    scores["T"] = surfaces[1] - surfaces[0]
    scores["response"] = surfaces[1]
    times["T"] = perf_counter() - start
    start = perf_counter()
    forest = CausalForest(
        **options, min_samples_leaf=leaf(len(x)), honest=True, inference=False
    )
    scores["forest"] = forest.fit(x, t.reshape(-1, 1), y).predict(test).ravel()
    times["forest"] = perf_counter() - start
    if not all(np.isfinite(v).all() for v in scores.values()):
        raise ValueError("nonfinite model scores")
    return scores, times


def synthetic(seed: int) -> tuple[pd.DataFrame, pd.DataFrame, Vector]:
    """Nonlinear effect modification with a high-response group harmed by email."""
    rng = np.random.default_rng(seed)
    x = rng.standard_normal(9000)
    z, t = rng.integers(2, size=(2, 9000))
    effect = np.where(z == 1, -0.04, np.where(abs(x) > 0.8, 0.12, 0.01))
    y = rng.random(9000) < 0.10 + 0.08 * z + 0.03 * (x > 0) + t * effect
    rows = pd.DataFrame({"x": x, "z": z, "assignment": t, "converted": y})
    return rows.iloc[:6000], rows.iloc[6000:][["x", "z"]], effect[6000:]
