"""Local repeated-sampling benchmark, separate from deterministic CI fixtures."""

import json
from math import sqrt
from pathlib import Path
from typing import Any

import numpy as np

from causaliq.experimentation.inference import conversion, planning, spend
from causaliq.experimentation.report import provenance


def benchmark(reps: int = 1000, seed: int = 2026) -> dict[str, Any]:
    """Test null calibration and power under the marginal campaign probabilities."""
    rng = np.random.default_rng(seed)
    n, _ = planning(0.12, 0.02, 4000)
    out: dict[str, Any] = {
        "seed": seed,
        "trials": reps,
        "per_arm": n,
        "provenance": provenance(),
    }
    for name, lift in [("null", 0.0), ("constant", 0.02), ("heterogeneous", 0.01)]:
        trials = [
            conversion(int(rng.binomial(n, 0.12)), n, int(rng.binomial(n, 0.12 + lift)), n)
            for _ in range(reps)
        ]
        error = np.array([e.difference - lift for e in trials])
        out[name] = {"bias": float(error.mean()), "rmse": float(np.sqrt(np.mean(error**2)))}
        for metric, values in [
            ("reject", [e.p < 0.05 for e in trials]),
            ("coverage", [e.low <= lift <= e.high for e in trials]),
        ]:
            rate = sum(values) / reps
            out[name][metric] = rate
            out[name][metric + "_mcse"] = sqrt(rate * (1 - rate) / reps)
    hits = {"welch": 0, "bootstrap": 0}
    for i in range(reps):
        arms = [rng.binomial(1, 0.1, 500) * rng.exponential(50, 500) for _ in range(2)]
        s = spend(arms[0], arms[1], seed=seed + i + 1, draws=399)
        for key in hits:
            lo, hi = s[key + "_low"], s[key + "_high"]
            if lo is None or hi is None:
                raise ValueError("undefined interval")
            hits[key] += int(lo <= 0 <= hi)
    out["skew_null"] = {k: v / reps for k, v in hits.items()}
    return out


if __name__ == "__main__":
    path = Path("artifacts/experiments/calibration.json")
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(json.dumps(benchmark(), indent=2) + "\n")
    print(path.read_text())
