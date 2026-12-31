"""Reproducible DML experiments with PostgreSQL and local MLflow tracking."""

import argparse
import json
import platform
import resource
import sys
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from mlflow import MlflowClient
from sqlalchemy import Engine, text

from causaliq.dml.benchmark import METHODS, PLAN, Record, benchmark
from causaliq.storage import database


def manifest(plan: Record) -> Record:
    """Record the exact generator, methods and environment used for replay."""
    source = Path(__file__).parent
    files = [
        *source.glob("*.py"),
        source.parent / "observational/data.py",
        Path("studies/dml/uv.lock"),
        Path("configs/protocols/dml-plan.json"),
    ]
    return {
        "plan": plan,
        "source": {str(f.name): sha256(f.read_bytes()).hexdigest() for f in files},
        "python": platform.python_version(),
        "machine": platform.machine(),
        "versions": {
            p: version(p) for p in ("numpy", "pandas", "scikit-learn", "mlflow", "scipy")
        },
    }


def report(results: Record, plan: Record) -> str:
    """Show diagnostics even when a stress case is unsuitable for inference."""
    lines = [
        "# Population treatment effects · synthetic validation",
        "",
        f"True ATE {plan['truth']} outcome units. {plan['trials']} paired draws of "
        f"{plan['n']} individuals per setting. Five-fold cross-fitting.",
        "",
        "## Estimation error",
        "",
        "Cells show signed bias / RMSE. Coverage uses nominal 95% intervals.",
        "",
        "| Setting | Crude | Regression | IPW | DML | Crude coverage | DML coverage | Failed |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for key, r in results.items():
        m = r["summary"]
        entries = " | ".join(f"{m[k]['bias']:+.3f} / {m[k]['rmse']:.3f}" for k in METHODS[:4])
        lines.append(
            f"| {key} | {entries} | {m['crude']['coverage']:.0%} | "
            f"{m['dml']['coverage']:.0%} | {len(r['failures'])} |"
        )
    lines.extend(
        [
            "",
            "## Overlap",
            "",
            "Averages across replicates. Shift is the absolute change in DML when "
            "probability clipping moves from 1% to 5%. ESS is effective sample size.",
            "",
            "| Setting | P01 | P99 | Clipped | Control ESS | Treated ESS | Shift | Flagged |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for key, r in results.items():
        m = r["summary"]
        lines.append(
            f"| {key} | {m['propensity_p01']:.3f} | {m['propensity_p99']:.3f} | "
            f"{m['clipped']:.2%} | {m['ess_control']:.0f} | {m['ess_treated']:.0f} | "
            f"{m['clip_shift']:.4f} | {m['flag']:.1%} |"
        )
    lines.extend(
        [
            "",
            "No causal recommendation for hidden confounding or flagged overlap. "
            "The restricted propensity predicts a constant within each fold and can "
            "hide weak support. Coverage under misspecification is diagnostic. "
            "Only simulation results are shown.",
        ]
    )
    return "\n".join(lines) + "\n"


def track(root: Path, folder: Path, plan: Record, summary: Record, resources: Record) -> str:
    """Keep metadata in local SQLite and artifacts on disk without a remote service."""
    client = MlflowClient(tracking_uri=f"sqlite:///{root.resolve()}/mlflow.db")
    name = "CausalIQ-DML"
    existing = client.get_experiment_by_name(name)
    experiment = (
        existing.experiment_id
        if existing
        else client.create_experiment(name, (root.resolve() / "mlartifacts").as_uri())
    )
    key = client.create_run(experiment, tags={"postgres_run_id": folder.name}).info.run_id
    try:
        for param, value in plan.items():
            client.log_param(key, param, str(value))
        client.log_metric(key, "compute_seconds", resources["compute_seconds"])
        client.log_metric(key, "peak_rss_mib", resources["peak_rss_mib"])
        for label, r in summary.items():
            metrics = {"failures": r["failure_count"], "seconds": resources["seconds"][label]}
            for k, v in r["summary"].items():
                if isinstance(v, dict):
                    metrics.update({f"{k}.{field}": num for field, num in v.items()})
                else:
                    metrics[k] = v
            for field, num in metrics.items():
                if num is not None:
                    client.log_metric(key, f"{label}.{field}", float(num))
        client.log_artifacts(key, str(folder))
        client.set_terminated(key)
    except Exception:
        client.set_terminated(key, status="FAILED")
        raise
    return str(key)


def run(engine: Engine, root: Path, plan: Record, previous: Path | None = None) -> Path:
    """Record a new attempt. Numeric evidence must match independently of run IDs and time."""
    meta = manifest(plan)
    attempt = str(uuid4())
    folder = root / attempt
    folder.mkdir(parents=True)
    with engine.begin() as db:
        db.execute(
            text("""INSERT INTO benchmark_runs(run_id,study,status,manifest)
                       VALUES (:id,'dml','running',CAST(:manifest AS jsonb))"""),
            {"id": attempt, "manifest": json.dumps(meta)},
        )
    stage = "failed"
    try:
        start = perf_counter()
        results, times = benchmark(**plan)
        resources = {
            "seconds": times,
            "compute_seconds": perf_counter() - start,
            "peak_rss_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            / (1024**2 if sys.platform == "darwin" else 1024),
        }
        evidence = {"manifest": meta, "results": results}
        payload = json.dumps(evidence, sort_keys=True, allow_nan=False, indent=2) + "\n"
        if previous and previous.read_text() != payload:
            raise ValueError("replay mismatch")
        digest = sha256(payload.encode()).hexdigest()
        summary = {
            k: {"summary": v["summary"], "failure_count": len(v["failures"])}
            for k, v in results.items()
        }
        (folder / "results.json").write_text(payload)
        (folder / "report.md").write_text(report(results, plan))
        (folder / "resources.json").write_text(json.dumps(resources, indent=2))
        with engine.begin() as db:
            db.execute(
                text("""UPDATE benchmark_runs SET digest=:digest,
                 summary=CAST(:summary AS jsonb),resources=CAST(:resources AS jsonb)
                 WHERE run_id=:id"""),
                {
                    "id": attempt,
                    "digest": digest,
                    "summary": json.dumps(summary),
                    "resources": json.dumps(resources),
                },
            )
        stage = "tracking_failed"
        key = track(root, folder, plan, summary, resources)
        with engine.begin() as db:
            db.execute(
                text("""UPDATE benchmark_runs SET status='complete',mlflow_id=:key,
                      finished_at=now() WHERE run_id=:id"""),
                {"key": key, "id": attempt},
            )
    except Exception as exc:
        with engine.begin() as db:
            db.execute(
                text("""UPDATE benchmark_runs SET status=:stage,error=:error,
                      finished_at=now() WHERE run_id=:id"""),
                {"stage": stage, "error": type(exc).__name__, "id": attempt},
            )
        raise
    print(folder, key, digest)
    return folder


def main() -> None:
    """Run the prespecified experiment or replay its recorded inputs."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--replay", type=Path)
    args = parser.parse_args()
    if args.replay and json.loads(args.replay.read_text())["manifest"] != manifest(PLAN):
        raise ValueError("restore matching plan, code and environment")
    run(database(), Path("artifacts/dml"), PLAN, args.replay)


if __name__ == "__main__":
    main()
