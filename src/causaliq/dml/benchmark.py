"""Paired Monte Carlo evaluation with a known population effect, outside model fitting."""

from hashlib import sha256
from time import perf_counter
from typing import Any

import numpy as np
from threadpoolctl import threadpool_limits

from causaliq.dml.estimation import SPECS, estimate
from causaliq.observational.data import SCENARIOS, simulate

type Record = dict[str, Any]
PLAN = {"start": 6100, "trials": 100, "n": 1000, "truth": 1.5}
METHODS = ("crude", "regression", "ipw", "dml", "dml_clip05", "ipw_clip05")


def summarize(fits: list[Record], truth: float) -> Record:
    """Compute Monte Carlo uncertainty across independent replicates."""
    if not fits:
        raise ValueError("no valid fits")
    result: Record = {}
    for method in METHODS:
        errors = np.array([fit[method] - truth for fit in fits])
        metric = {
            "bias": float(errors.mean()),
            "rmse": float(np.sqrt(np.mean(errors**2))),
            "bias_mcse": float(errors.std(ddof=1) / np.sqrt(len(errors)))
            if len(errors) > 1
            else None,
        }
        if method in ("dml", "crude"):
            coverage = float(
                np.mean([f[method + "_low"] <= truth <= f[method + "_high"] for f in fits])
            )
            metric.update(
                coverage=coverage,
                coverage_mcse=float(np.sqrt(coverage * (1 - coverage) / len(fits))),
            )
        result[method] = metric
    for key in (
        "se",
        "clipped",
        "flag",
        "ess_treated",
        "ess_control",
        "propensity_p01",
        "propensity_p99",
    ):
        result[key] = float(np.mean([f[key] for f in fits]))
    result["clip_shift"] = float(np.mean([abs(f["dml_clip05"] - f["dml"]) for f in fits]))
    return result


def benchmark(start: int, trials: int, n: int, truth: float) -> tuple[Record, Record]:
    """Share inputs and fold seeds across methods. Separate timing from replay evidence."""
    result: Record = {}
    times: Record = {}
    with threadpool_limits(limits=1):
        for scenario in SCENARIOS:
            inputs = [simulate(scenario, s, n)[0] for s in range(start, start + trials)]
            digest = sha256()
            for frame in inputs:
                digest.update(frame.to_csv(index=False).encode())
            for spec in SPECS if scenario == "observed" else ("full",):
                key = f"{scenario}-{spec}"
                begin = perf_counter()
                errors = []
                fits = []
                for seed, frame in enumerate(inputs, start):
                    try:
                        fit = estimate(frame, spec, seed)
                    except (ValueError, FloatingPointError, np.linalg.LinAlgError) as exc:
                        errors.append({"seed": seed, "error": str(exc)})
                        continue
                    fits.append({"seed": seed, **fit})
                times[key] = perf_counter() - begin
                result[key] = {
                    "input_sha256": digest.hexdigest(),
                    "failures": errors,
                    "summary": summarize(fits, truth),
                    "fits": fits,
                }
                print(key, len(fits), "fits", round(times[key], 2), "seconds", flush=True)
    return result, times
