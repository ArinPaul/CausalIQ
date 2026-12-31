"""Reproducible Phase 3B comparison. No public data is written into the repository."""

import argparse
import json
from hashlib import sha256
from pathlib import Path
from typing import Any

import numpy as np

from causaliq.advanced.bayes import compare
from causaliq.advanced.monitoring import families, monitoring
from causaliq.advanced.precision import cuped, precision_trial
from causaliq.advanced.report import render
from causaliq.experimentation.hillstrom import DIGEST, cohort
from causaliq.experimentation.inference import conversion
from causaliq.experimentation.report import provenance
from causaliq.simulation import partition

PLAN = Path("configs/advanced.json")


def evaluate(plan: dict[str, Any]) -> dict[str, Any]:
    """Verify cohort identity before computing historical or synthetic evidence."""
    if plan["looks"] != 4 or plan["alpha"] != 0.05 or plan["protocol"] != "3B-v1":
        raise ValueError("unsupported protocol")
    rows, _ = cohort()
    if any(partition(f"{DIGEST}:{i}") == "final" for i in rows.index):
        raise PermissionError("final rows cannot be analyzed")
    if sha256(rows.to_csv().encode()).hexdigest() != plan["cohort_sha256"]:
        raise ValueError("Phase 3A development cohort changed")
    streams = np.random.SeedSequence(plan["seed"])

    def stream() -> np.random.Generator:
        return np.random.default_rng(streams.spawn(1)[0])

    c, t = [(int(a.converted.sum()), len(a)) for _, a in rows.groupby("assignment", sort=True)]
    history = {
        "primary": conversion(*c, *t)._asdict(),
        "control": c,
        "email": t,
        "cuped": cuped(rows, plan["baseline"]),
        "bayes": [
            compare(c, t, tuple(prior), stream(), plan["posterior_draws"])
            for prior in plan["priors"]
        ],
    }
    trials = plan["trials"]
    precision = {
        str(rho): precision_trial(stream(), rho, trials) for rho in plan["cuped_correlations"]
    }
    rules, paths = {}, {}
    for name, lift in (("null", 0.0), ("alternative", 0.02)):
        rules[name], paths[name] = monitoring(stream(), trials, plan["per_look_per_arm"], lift)
    metrics = {
        f"{name}-{signals}": families(stream(), trials, plan["family_size"], signals, share)
        for name, share in (("independent", 0.0), ("shared", 0.4))
        for signals in (0, plan["signals"])
    }
    environment = provenance()
    for f in [
        *Path(__file__).parent.glob("*.py"),
        Path("configs/protocols/advanced-plan.json"),
    ]:
        environment["source"]["advanced/" + f.name] = sha256(f.read_bytes()).hexdigest()
    return {
        "plan": plan,
        "archive_sha256": DIGEST,
        "provenance": environment,
        "history": history,
        "precision": precision,
        "monitoring": rules,
        "families": metrics,
        "paths": paths,
    }


def main() -> None:
    """Replay requires the same specification, code, data and numeric results."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--replay", type=Path)
    args = parser.parse_args()
    previous = json.loads(args.replay.read_text()) if args.replay else None
    plan = previous["plan"] if previous else json.loads(PLAN.read_text())
    if plan != json.loads(PLAN.read_text()):
        raise ValueError("restore the matching plan before replay")
    result = evaluate(plan)
    payload = json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n"
    if previous is not None and json.loads(payload) != previous:
        raise ValueError("replay mismatch")
    path = Path("artifacts/advanced") / sha256(payload.encode()).hexdigest()
    path.mkdir(parents=True, exist_ok=True)
    (path / "results.json").write_text(payload)
    (path / "report.md").write_text(render(result))
    print("Verified replay" if previous else "Saved comparison", path)


if __name__ == "__main__":
    main()
