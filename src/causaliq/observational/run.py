"""Local observational study and paired synthetic validation."""

import argparse
import json
import platform
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
from scipy.special import expit

from causaliq.observational.data import BASE, DIGEST, SCENARIOS, lalonde, simulate
from causaliq.observational.graph import identify
from causaliq.observational.matching import Design, evaluate

ROOT = Path("studies/training")
PLAN = {"seed": 4100, "trials": 100, "units": 1000}


def benchmark(name: str, trials: int, seed: int, units: int) -> dict[str, Any]:
    """Measure signed errors relative to each replicate's retained treated effect."""
    records = []
    failed = []
    for s in range(seed, seed + trials):
        observed, truth = simulate(name, s, units)
        try:
            design, r = evaluate(observed)
        except ValueError as exc:
            failed.append({"seed": s, "reason": str(exc)})
            continue
        target = float(truth[design.kept].mean())
        records.append(
            {
                "seed": s,
                "retention": len(design.kept) / len(design.treated),
                "balanced": not r["flags"],
                "full_truth": float(truth[design.treated].mean()),
                "target": target,
                **{k: v - target for k, v in r["retained"].items()},
            }
        )
    if not records:
        raise ValueError("all simulation fits failed")
    summary = {}
    for key in ("crude", "regression", "matching"):
        errors = np.array([r[key] for r in records])
        summary[key] = {
            "bias": float(errors.mean()),
            "rmse": float(np.sqrt(np.mean(errors**2))),
            "mcse": float(errors.std(ddof=1) / np.sqrt(len(errors))),
        }
    return {
        "methods": summary,
        "failures": failed,
        "replicates": records,
        **{
            k: float(np.mean([r[k] for r in records]))
            for k in ("retention", "balanced", "target", "full_truth")
        },
    }


def plot(d: Design, results: dict[str, Any], folder: Path) -> None:
    """Display pre-match overlap and before/after absolute standardized differences."""
    fig, (left, right) = plt.subplots(1, 2, figsize=(11, 4.8), layout="constrained")
    ink, teal = "#283e64", "#00796b"
    for group, color, label in [
        (d.controls, ink, "PSID controls"),
        (d.treated, teal, "Treated"),
    ]:
        left.hist(
            expit(d.logits[group]),
            bins=np.linspace(0, 1, 21),
            weights=np.ones(len(group)) / len(group),
            histtype="stepfilled",
            alpha=0.65,
            color=color,
            label=label,
        )
    left.set(
        title="Propensity overlap before matching",
        xlabel="Estimated probability of training",
        ylabel="Fraction within group",
        xlim=(0, 1),
    )
    left.legend(frameon=False)
    fields = results["balance"]
    labels = {
        "re74": "1974 earnings",
        "re75": "1975 earnings",
        "educ": "Education",
        "married": "Married",
        "age": "Age",
        "nodegree": "No diploma",
        "race_white": "White",
        "race_black": "Black",
        "race_hispan": "Hispanic",
    }
    names = sorted(fields, key=lambda k: abs(fields[k]["before"]))
    for when, color in [("before", ink), ("after", teal)]:
        right.scatter(
            [abs(fields[k][when]) for k in names],
            [labels[k] for k in names],
            s=38,
            label=when.title(),
            color=color,
        )
    right.axvline(0.1, color="#c14d34", linestyle="--", label="0.10 threshold")
    right.set(title="Baseline balance", xlabel="Absolute standardized mean difference")
    right.legend(frameon=False, loc="lower right")
    for ax in (left, right):
        ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(folder / "diagnostics.png", dpi=160)
    plt.close(fig)


def report(result: dict[str, Any]) -> str:
    """Separate descriptive earnings comparisons from known simulation truth."""
    r = result["lalonde"]
    n = r["pairs"]
    lines = [
        "# Job training and 1978 earnings",
        "",
        "**Descriptive comparison only.** The matched sample covers "
        f"{n} of {r['treated']} participants ({n / r['treated']:.1%}). "
        "An external control group leaves selection bias unresolved.",
        "",
        f"{r['outside']} treated participants fell outside the control score range. "
        f"{r['treated'] - n - r['outside']} more had no available match within "
        f"{r['caliper']:.3f} log odds. Remaining balance flags "
        f"above 0.10 were {', '.join(r['flags']) or 'none'}.",
        "",
        "| Treated target | Crude gap | Control regression | Paired gap |",
        "| --- | ---: | ---: | ---: |",
    ]
    for label, key in [(f"All {r['treated']}", "full"), (f"Retained {n}", "retained")]:
        values = r[key]
        match = f"{values['matching']:+,.2f}" if key == "retained" else "Unavailable"
        lines.append(
            f"| {label} | {values['crude']:+,.2f} | {values['regression']:+,.2f} | {match} |"
        )
    lines.extend(
        [
            "",
            "Amounts are nominal US dollars. Crude gaps use all controls. "
            "Regression predicts untreated earnings from controls. "
            "Paired gaps use one distinct comparison per participant. "
            "Matching uncertainty was not validated, so intervals are omitted.",
            "",
            "![Propensity overlap and covariate balance](diagnostics.png)",
            "",
            "## Synthetic validation",
            "",
            "Each error uses the true mean effect among retained treated units. "
            "Entries are bias / RMSE in synthetic outcome units.",
            "",
            "| Scenario | Retained | Balanced | Crude | Regression | Matched | Failed |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for name, item in result["synthetic"].items():
        methods = " | ".join(
            f"{m['bias']:+.3f} / {m['rmse']:.3f}" for m in item["methods"].values()
        )
        lines.append(
            f"| {name} | {item['retention']:.1%} | {item['balanced']:.1%} | "
            f"{methods} | {len(item['failures'])} |"
        )
    lines.extend(
        [
            "",
            "Balanced means all measured absolute standardized differences "
            "were at most 0.10. A hidden common cause can pass this check. "
            "The synthetic regression includes the true nonlinear baseline term. "
            "Its performance does not validate the historical regression.",
        ]
    )
    passed = [
        rep["matching"]
        for rep in result["synthetic"]["hidden"]["replicates"]
        if rep["balanced"]
    ]
    if passed:
        lines.extend(
            [
                "",
                f"Exploratory check — among {len(passed)} hidden-confounder trials "
                f"passing balance checks, mean matching error was {np.mean(passed):+.3f} "
                "synthetic units.",
            ]
        )
    return "\n".join(lines) + "\n"


def main() -> None:
    """Run the frozen study or verify its JSON evidence byte for byte."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--replay", type=Path)
    args = parser.parse_args()
    graphs = {
        "training": identify(BASE),
        "simulation": identify(("x", "z")),
        "hidden": identify(("x", "z"), hidden=True),
    }
    d, r = evaluate(lalonde())
    files = [
        *Path(__file__).parent.glob("*.py"),
        ROOT / "uv.lock",
        Path("configs/protocols/training-plan.json"),
    ]
    evidence = {
        "source": {f.name: sha256(f.read_bytes()).hexdigest() for f in files},
        "python": platform.python_version(),
        "platform": platform.machine(),
        "packages": {
            p: version(p) for p in ("numpy", "scipy", "pandas", "dowhy", "scikit-learn")
        },
        "plan": PLAN,
        "dataset_sha256": DIGEST,
        "graphs": graphs,
        "lalonde": r,
        "synthetic": {name: benchmark(name, **PLAN) for name in SCENARIOS},
    }
    payload = json.dumps(evidence, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.replay and args.replay.read_text() != payload:
        raise ValueError("replay mismatch")
    folder = Path("artifacts/training") / sha256(payload.encode()).hexdigest()
    folder.mkdir(exist_ok=True, parents=True)
    plot(d, r, folder)
    (folder / "results.json").write_text(payload)
    (folder / "report.md").write_text(report(evidence))
    print(report(evidence), folder)


if __name__ == "__main__":
    main()
