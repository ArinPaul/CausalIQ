"""Run or replay a synthetic experiment from a canonical manifest."""

import argparse
import json
import platform
from dataclasses import asdict
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path

from sqlalchemy import Engine

from causaliq.cohort import persist
from causaliq.simulation import EFFECTS, SALT, CampaignPlan, Simulation, counts, generate
from causaliq.storage import database


def manifest_for(plan: CampaignPlan, data: Simulation) -> str:
    """Fingerprint the simulator source even in a checkout without Git commits."""
    source = Path(__file__).parent
    packages = ("causaliq", "numpy", "pandas", "sqlalchemy", "psycopg")
    info = {
        "plan": asdict(plan),
        "generator": "campaign-v1",
        "streams": ["x", "z", "assignment", "y0", "y1"],
        "rng": "PCG64/SeedSequence.spawn",
        "split_salt": SALT,
        "source_sha256": {
            name: sha256((source / name).read_bytes()).hexdigest()
            for name in ("simulation.py", "cohort.py", "experiment.py")
        },
        "environment": {
            "python": platform.python_version(),
            "system": platform.system(),
            "machine": platform.machine(),
            **{p: version(p) for p in packages},
        },
        "observed_sha256": sha256(data.observed.to_csv(index=False).encode()).hexdigest(),
        "truth_sha256": sha256(data.truth.to_csv(index=False).encode()).hexdigest(),
    }
    return json.dumps(info, sort_keys=True, indent=2) + "\n"


def run(engine: Engine, root: Path, plan: CampaignPlan, expected: str | None = None) -> Path:
    """Verify a replay before writing. Publish the manifest after database validation."""
    data = generate(plan)
    manifest = manifest_for(plan, data)
    if expected is not None and json.loads(expected) != json.loads(manifest):
        raise ValueError("manifest mismatch: check source, environment and data digests")
    run_id = sha256(manifest.encode()).hexdigest()
    with engine.begin() as db:
        persist(db, run_id, manifest, data.observed)
    folder = root / run_id
    private = folder / "evaluation"
    private.mkdir(mode=0o700, parents=True, exist_ok=True)
    truth = private / "truth.csv"
    if truth.exists():
        if sha256(truth.read_bytes()).hexdigest() != json.loads(manifest)["truth_sha256"]:
            raise ValueError("stored truth checksum mismatch")
    else:
        data.truth.to_csv(truth, index=False)
    path = folder / "manifest.json"
    path.write_text(manifest)
    print("Verified PostgreSQL and pandas counts", counts(data.observed))
    print(f"Population ATE {plan.population_ate:+.2%} in absolute probability units")
    return path


def replay(engine: Engine, root: Path, path: Path) -> Path:
    """Reconstruct the plan and require exact agreement with recorded provenance."""
    expected = path.read_text()
    fields = json.loads(expected)["plan"]
    fields["features"] = tuple(fields["features"])
    return run(engine, root, CampaignPlan(**fields), expected)


def main() -> None:
    """Generate a local campaign or verify an existing manifest."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", type=Path)
    parser.add_argument("--scenario", choices=EFFECTS)
    parser.add_argument("--size", type=int)
    parser.add_argument("--seed", type=int)
    args = parser.parse_args()
    root = Path("artifacts/simulations")
    options = {k: v for k, v in vars(args).items() if v is not None and k != "replay"}
    if args.replay:
        if options:
            parser.error("replay does not accept plan overrides")
        path = replay(database(), root, args.replay)
    else:
        path = run(database(), root, CampaignPlan(**options))
    print(path)


if __name__ == "__main__":
    main()
