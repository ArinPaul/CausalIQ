"""Produce a fixed-horizon decision memo and machine-readable evidence."""

import argparse
import json
import platform
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from causaliq.cohort import development_inputs
from causaliq.experimentation.hillstrom import BASELINE, DIGEST, cohort
from causaliq.experimentation.inference import allocation, conversion, planning, spend
from causaliq.storage import database


def analyse(rows: pd.DataFrame, source: dict[str, int] | None = None) -> dict[str, Any]:
    """Check assignment and baseline balance before making a recommendation."""
    features = BASELINE if source else [k for k in ("x", "z") if k in rows]
    baseline, lift = (0.01, 0.003) if source else (0.12, 0.02)
    if not rows.index.is_unique or not rows.assignment.isin([0, 1]).all():
        raise ValueError("invalid assignment or duplicate customer")
    arms = [rows[rows.assignment == t] for t in (0, 1)]
    sizes = [len(a) for a in arms]
    if min(sizes) < 2:
        raise ValueError("insufficient arm size")
    needed, mde = planning(baseline, lift, min(sizes))
    checks = {"development": allocation(sizes)}
    if source:
        checks["full_source"] = allocation(list(source.values()))
    issues = [f"{name} allocation mismatch" for name, p in checks.items() if p < 0.001]
    missing = [{k: int(v) for k, v in a.isna().sum().items() if v} for a in arms]
    result: dict[str, Any] = {
        "control_and_email_n": sizes,
        "source_counts": source,
        "allocation_p": checks,
        "missing_by_arm": missing,
        "issues": issues,
        "baseline_assumed": baseline,
        "minimum_lift": lift,
        "required_per_arm": needed,
        "detectable_lift": mde,
        "decision": "Hold for investigation",
        "guardrail": "Unsubscribes unavailable. No rollout decision.",
    }
    if any(missing):
        issues.append("missing data")
        return result
    if not rows.converted.isin([0, 1]).all():
        raise ValueError("invalid conversion")
    x = pd.get_dummies(rows[features], dtype=float).astype(float)
    if not np.isfinite(x.to_numpy()).all():
        raise ValueError("invalid baseline")
    a, b = x[rows.assignment == 0], x[rows.assignment == 1]
    gap = (b.mean() - a.mean()).abs()
    scale = np.sqrt((a.var() + b.var()) / 2)
    smd = gap / scale.where(scale > 0, 1)
    if ((scale == 0) & (gap > 0)).any():
        raise ValueError("complete baseline separation")
    result["absolute_smd"] = smd.to_dict()
    if smd.max() > 0.10:
        issues.append("baseline imbalance")
    c, t = [int(a.converted.sum()) for a in arms]
    estimate = conversion(c, sizes[0], t, sizes[1])
    result.update(events=[c, t], primary=estimate._asdict())
    if not issues:
        result["decision"] = (
            "Consider a follow-up pilot"
            if estimate.p < 0.05 and estimate.low > lift
            else "Defer expansion. Worthwhile lift has not been established."
        )
    if source:
        if not rows.visit.isin([0, 1]).all():
            raise ValueError("invalid visit")
        result["visit_rates"] = [float(a.visit.mean()) for a in arms]
        result["mean_spend"] = [float(a.spend.mean()) for a in arms]
        result["spend"] = spend(arms[0].spend.to_numpy(float), arms[1].spend.to_numpy(float))
        revenue = 1000 * result["spend"]["difference"]
        result["projection"] = [
            {
                "cost_each": cost,
                "revenue": revenue,
                "contribution": 0.4 * revenue - 1000 * cost,
                "roi": 0.4 * revenue / (1000 * cost) - 1,
            }
            for cost in (0.01, 0.05)
        ]
    return result


def memo(r: dict[str, Any]) -> str:
    """Render risk differences as percentage points and projections as assumptions."""
    nc, nt = r["control_and_email_n"]
    lines = [
        "# " + r["study"],
        "",
        "**" + r["decision"] + "**",
        "",
        r["guardrail"],
        "",
        "## Design and data quality",
        "",
        f"14-day conversion by assignment, fixed horizon. {nc:,} controls and "
        f"{nt:,} assigned email. The final holdout is excluded.",
        "",
        *[
            f"- Equal allocation, {label.replace('_', ' ')} (p = {p:.4g})"
            for label, p in r["allocation_p"].items()
        ],
        "- Diagnostic flags — " + (", ".join(r["issues"]) or "none"),
        "- Missing values in control and email — "
        + " and ".join(str(sum(x.values())) for x in r["missing_by_arm"]),
        "",
        f"Planning at {r['baseline_assumed']:.1%} baseline and 80% power requires "
        f"{r['required_per_arm']:,} per arm for {100 * r['minimum_lift']:.2f} points. "
        f"Detectable lift here is {100 * r['detectable_lift']:.3f} points.",
    ]
    if "primary" in r:
        e = r["primary"]
        rates = [k / n for k, n in zip(r["events"], r["control_and_email_n"], strict=True)]
        lines.extend(
            [
                "",
                "## Primary result",
                "",
                "| Arm | Customers | Purchases | Conversion |",
                "| --- | ---: | ---: | ---: |",
                f"| Control | {nc:,} | {r['events'][0]} | {rates[0]:.3%} |",
                f"| Email | {nt:,} | {r['events'][1]} | {rates[1]:.3%} |",
                "",
                f"Lift {100 * e['difference']:+.3f} percentage points "
                f"(95% Newcombe CI {100 * e['low']:.3f} to {100 * e['high']:.3f}), "
                f"{1000 * e['difference']:+.2f} per 1,000. "
                f"Two-sided {e['method']} p = {e['p']:.5g}.",
                f"Maximum absolute standardized baseline difference "
                f"{max(r['absolute_smd'].values()):.4f}.",
            ]
        )
    if "spend" in r:
        s = r["spend"]
        lines.extend(
            [
                "",
                "## Exploratory outcomes",
                "",
                f"Visits {r['visit_rates'][0]:.2%} vs {r['visit_rates'][1]:.2%}. "
                f"Mean spend ${r['mean_spend'][0]:.3f} vs ${r['mean_spend'][1]:.3f}.",
                f"Spend difference ${s['difference']:.3f} "
                f"(95% customer bootstrap CI {s['bootstrap_low']:.3f} to "
                f"{s['bootstrap_high']:.3f}). Welch p = {s['welch_p']}.",
                f"Rank superiority {s['superiority']:.3%} including half of ties "
                f"(Mann–Whitney p = {s['rank_p']:.4g}).",
                "",
                "Per 1,000 recipients at an assumed 40% margin, before fixed costs. "
                "These projections use historical point estimates and exclude rollout risks.",
                "",
            ]
        )
        for item in r["projection"]:
            lines.append(
                f"- ${item['cost_each']:.2f} per email gives projected incremental "
                f"revenue ${item['revenue']:.2f}, net contribution "
                f"${item['contribution']:.2f} and ROI {item['roi']:.1%}."
            )
    return "\n".join(lines) + "\n"


def provenance() -> dict[str, Any]:
    """Record source and runtime even before the first repository commit."""
    files = [
        *Path(__file__).parent.glob("*.py"),
        Path("configs/protocols/experiment-plan.json"),
        Path("uv.lock"),
        Path(__file__).parents[1] / "simulation.py",
        Path(__file__).parents[1] / "cohort.py",
    ]
    return {
        "source": {f.name: sha256(f.read_bytes()).hexdigest() for f in files},
        "python": platform.python_version(),
        "packages": {p: version(p) for p in ("numpy", "pandas", "scipy", "statsmodels")},
    }


def main() -> None:
    """Use either a restricted PostgreSQL simulation or the pinned local archive."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--simulation")
    args = parser.parse_args()
    if args.simulation:
        engine = database()
        parts = [
            development_inputs(engine, args.simulation, s) for s in ("train", "validation")
        ]
        rows = pd.concat(
            [p.features.assign(assignment=p.assignment, converted=p.converted) for p in parts],
            ignore_index=True,
        )
        result = analyse(rows)
        result.update(study="Synthetic email vs control", run_id=args.simulation)
    else:
        rows, sizes = cohort()
        result = analyse(rows, sizes)
        result.update(
            study="Hillstrom 2008 · Men's merchandise email vs no email",
            archive_sha256=DIGEST,
            bootstrap_seed=2026,
            bootstrap_draws=2000,
        )
    result.update(
        provenance=provenance(), cohort_sha256=sha256(rows.to_csv().encode()).hexdigest()
    )
    payload = json.dumps(result, indent=2, sort_keys=True, allow_nan=False)
    folder = Path("artifacts/experiments") / sha256(payload.encode()).hexdigest()
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "results.json").write_text(payload + "\n")
    (folder / "report.md").write_text(memo(result))
    print(memo(result), folder)


if __name__ == "__main__":
    main()
