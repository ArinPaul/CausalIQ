"""Reproduce the county case study and its paired simulation checks."""

import argparse
import json
import platform
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np

from causaliq.panel.data import FILES, public, simulate
from causaliq.panel.did import estimate

type Record = dict[str, Any]
# Unconditional post-treatment ATT(g,t) from the did package's Getting Started example.
REFERENCE = {
    (2004, 0): -0.0105,
    (2004, 1): -0.0704,
    (2004, 2): -0.1373,
    (2004, 3): -0.1008,
    (2006, 0): -0.0046,
    (2006, 1): -0.0412,
    (2007, 0): -0.0261,
}


def check_reference(panel: Record) -> None:
    """Verify only comparable post-treatment estimates at published precision."""
    actual = {
        (c["cohorts"][0], c["event"]): round(c["did"], 4)
        for c in panel["cells"]
        if c["event"] >= 0
    }
    if actual != REFERENCE or round(panel["events"]["0"]["did"], 4) != -0.0199:
        raise ValueError("did reference mismatch")


def benchmark(scenario: str, trials: int = 200) -> Record:
    """Measure first-year recovery and report other contrasts on their own scales."""
    runs = []
    for seed in range(5100, 5100 + trials):
        result = estimate(simulate(seed, scenario), detail=False)
        cell = result["events"]["0"]
        runs.append(
            {
                "seed": seed,
                "did": cell["did"],
                "before_after": cell["before_after"],
                "se": cell["se"],
                "covered": cell["low"] <= 0.03 <= cell["high"],
                "placebo": result["placebo"],
                "twfe": result["twfe"],
            }
        )
    error = np.array([r["did"] - 0.03 for r in runs])
    averages = {
        key: float(np.mean([r[key] for r in runs]))
        for key in ("before_after", "did", "se", "covered", "placebo", "twfe")
    }
    return {
        **averages,
        "bias": float(error.mean()),
        "rmse": float(np.sqrt(np.mean(error**2))),
        "bias_mcse": float(error.std(ddof=1) / np.sqrt(trials)),
        "coverage_mcse": float(
            np.sqrt(averages["covered"] * (1 - averages["covered"]) / trials)
        ),
        "runs": runs,
    }


def plot(panel: Record, path: Path) -> None:
    """Pair event-time differences with the actual cohort support."""
    cells = list(panel["events"].values())
    x = [c["event"] for c in cells]
    fig, (top, bottom) = plt.subplots(
        2, 1, figsize=(9, 6), sharex=True, height_ratios=[3, 1], layout="constrained"
    )
    fig.suptitle("Teen employment around state minimum wage increases", fontsize=16)
    top.axhline(0, color="#94a3b8", linewidth=1)
    top.axvline(-0.5, linestyle="--", color="#64748b")
    top.set_title("Compared with never-treated counties · reference year −1", loc="left")
    for c in cells:
        t, y = c["event"], c["did"]
        color = "#11695d" if t >= 0 else "#475569"
        top.vlines(t, 0, y, color=color, alpha=0.65)
        top.scatter(t, y, s=55, color=color)
        top.annotate(
            f"{y:+.3f}" if t != -1 else "Reference",
            (t, y),
            ha="center",
            xytext=(0, 9 if y >= 0 else -17),
            textcoords="offset points",
        )
    top.set(ylabel="Difference in log employment", ylim=(-0.17, 0.06))
    bottom.bar(x, [c["counties"] for c in cells], color="#cbd5e1", width=0.65)
    for c in cells:
        bottom.text(c["event"], c["counties"] + 6, str(c["counties"]), ha="center")
    bottom.set(
        xticks=x,
        xlabel="Years relative to first increase",
        ylabel="Treated counties",
        ylim=(0, 240),
    )
    for ax in (top, bottom):
        ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(path, dpi=160)
    plt.close(fig)


def report(result: Record) -> str:
    """Explain historical estimates without overstating identification."""
    panel = result["panel"]
    primary = panel["events"]["0"]
    placebo = panel["placebo"]
    matched = [
        c
        for c in panel["cells"]
        if c["event"] == 0 and c["cohorts"][0] in panel["events"]["-2"]["cohorts"]
    ]
    same = np.average([c["did"] for c in matched], weights=[c["counties"] for c in matched])
    lines = [
        "# State wage policy and teen employment · 2003–2007",
        "",
        "**The historical pattern does not establish a policy effect.** "
        "A negative difference also appears before adoption. No cohort reaches the "
        "planned ten-state minimum for clustered intervals.",
        "",
        "## Adoption year",
        "",
        f"Treated counties changed by {primary['before_after']:+.4f} log points. "
        f"The same-year comparison changed by {primary['comparison']:+.4f}. "
        f"The county-weighted difference is **{primary['did']:+.4f} log points** "
        f"({np.expm1(primary['did']):+.2%} on a geometric scale).",
        "",
        "| Cohort | Counties | States | Weight | Treated change | Control change | DiD |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for c in panel["cells"]:
        if c["event"] == 0:
            lines.append(
                f"| {c['cohorts'][0]} | {c['counties']} | {c['treated_states']} | "
                f"{c['counties'] / primary['counties']:.1%} | {c['before_after']:+.4f} | "
                f"{c['comparison']:+.4f} | {c['did']:+.4f} |"
            )
    lines.extend(
        [
            "",
            "Every contrast uses the same 309 never-treated counties in 16 states. "
            "Only 2006 and 2007 adopters have two untreated years. For those same "
            f"171 counties the placebo is {placebo:+.4f} and adoption-year DiD is "
            f"{same:+.4f}. Use this comparison as a diagnostic.",
            "",
            f"The two-way fixed effects slope is {panel['twfe']:+.4f}. It combines "
            "different exposure lengths and can use earlier adopters as comparisons.",
            "",
            "![Event time and support](event-study.png)",
            "",
            "The reference year is zero by construction. Later lags cover fewer cohorts. "
            "At years +2 and +3 only the 2004 cohort in a single state contributes.",
            "",
            "## Paired synthetic panels",
            "",
            "Each scenario uses 200 panels. The true first-year effect is +0.030. "
            "Coverage refers to pointwise 95% state-clustered intervals.",
            "",
            "| Scenario | Before/after | DiD | Bias | RMSE | Coverage | Placebo | TWFE |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for name, s in result["simulation"].items():
        lines.append(
            f"| {name} | {s['before_after']:+.4f} | {s['did']:+.4f} | "
            f"{s['bias']:+.4f} | {s['rmse']:.4f} | {s['covered']:.1%} | "
            f"{s['placebo']:+.4f} | {s['twfe']:+.4f} |"
        )
    return "\n".join(lines) + "\n"


def main() -> None:
    """Fail closed on a data, reference or replay mismatch."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--replay", type=Path)
    args = parser.parse_args()
    rows = public()
    panel = estimate(rows)
    check_reference(panel)
    files = [
        *Path(__file__).parent.glob("*.py"),
        Path("configs/protocols/policy-plan.json"),
        Path("studies/policy/uv.lock"),
    ]
    results = {
        "inputs": FILES,
        "source": {f.name: sha256(f.read_bytes()).hexdigest() for f in files},
        "python": platform.python_version(),
        "machine": platform.machine(),
        "versions": {
            k: version(k) for k in ("numpy", "scipy", "pandas", "rdata", "matplotlib")
        },
        "panel": panel,
        "simulation": {s: benchmark(s) for s in ("parallel", "trend", "anticipation")},
    }
    payload = json.dumps(results, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.replay and args.replay.read_text() != payload:
        raise ValueError("policy replay mismatch")
    folder = Path("artifacts/policy") / sha256(payload.encode()).hexdigest()
    folder.mkdir(parents=True, exist_ok=True)
    plot(panel, folder / "event-study.png")
    (folder / "results.json").write_text(payload)
    (folder / "report.md").write_text(report(results))
    print(report(results), folder)


if __name__ == "__main__":
    main()
