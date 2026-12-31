"""Render an aggregate-only comparison from the saved experiment evidence."""

from typing import Any


def render(result: dict[str, Any]) -> str:
    """Keep historical effects and synthetic operating characteristics distinct."""
    h = result["history"]
    plan = result["plan"]
    adj = h["cuped"]
    lines = [
        "# Advanced experimentation · Phase 3B",
        "",
        "**Keep the original pilot recommendation.** The historical study lacks unsubscribe "
        "data. The following sensitivity analyses do not authorize a rollout.",
        "",
        "## Historical campaign",
        "",
        "Men’s merchandise email versus no email, 14-day conversion. "
        "All differences below are absolute percentage points. Final rows are excluded.",
        "",
        "| Analysis | Lift | 95% interval | Interval type |",
        "| --- | ---: | ---: | --- |",
    ]

    def effect(name: str, mean: float, r: dict[str, Any], kind: str) -> str:
        return (
            f"| {name} | {100 * mean:.3f} | {100 * r['low']:.3f} to "
            f"{100 * r['high']:.3f} | {kind} |"
        )

    primary = h["primary"]
    lines.append(effect("Phase 3A", primary["difference"], primary, "Newcombe confidence"))
    if adj["status"] == "adjusted":
        lines.append(effect("CUPED", adj["adjusted"], adj, "HC3 confidence"))
    for prior, r in zip(plan["priors"], h["bayes"], strict=True):
        lines.append(
            effect(f"Beta({prior[0]}, {prior[1]})", r["mean"], r, "Posterior credible")
        )
    if adj["status"] == "adjusted":
        lines.extend(
            [
                "",
                f"Estimated variance reduction from prior spend was "
                f"{1 - (adj['adjusted_se'] / adj['raw_se']) ** 2:.2%} using squared "
                "robust standard errors. This is a single-sample estimate.",
            ]
        )
    lines.extend(
        [
            "",
            "### Posterior decision sensitivity",
            "",
            "Loss is expected purchases forgone per 1,000 versus choosing the better arm. "
            "It excludes message costs, customer fatigue and later outcomes.",
            "",
            "| Prior | P(lift > 0) | P(harm) | Loss if no email | Loss if email |",
            "| --- | ---: | ---: | ---: | ---: |",
        ]
    )
    for prior, r in zip(plan["priors"], h["bayes"], strict=True):
        lines.append(
            f"| Beta({prior[0]}, {prior[1]}) | {r['probability_positive']:.13f} | "
            f"{r['probability_harm']:.3g} | {r['loss_control']:.3f} | "
            f"{r['loss_email']:.3g} |"
        )
    lines.extend(
        [
            "",
            "## Simulation benchmarks",
            "",
            f"{plan['trials']:,} independent trials per setting, seed {plan['seed']}. "
            "Monte Carlo standard errors and four look p-values are in results.json.",
            "",
            "### Does a baseline improve precision?",
            "",
            "Continuous outcomes with a true effect of 0.2. Bias is in outcome units.",
            "",
            "| Correlation | Raw bias | Adjusted bias | Raw coverage | Adjusted coverage | "
            "Variance reduction |",
            "| ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for rho, m in result["precision"].items():
        lines.append(
            f"| {rho} | {m['raw_bias']:+.4f} | {m['adjusted_bias']:+.4f} | "
            f"{m['raw_coverage']:.1%} | {m['adjusted_coverage']:.1%} | "
            f"{m['variance_reduction']:.2%} |"
        )
    lines.extend(
        [
            "",
            "### What does early stopping cost?",
            "",
            "Fisher tests at four mature waves. Power assumes a rise from 12% to 14%. "
            "Fixed-horizon confidence intervals are invalid after early stopping.",
            "",
            "| Rule | False alarms | Power | Mean N under null | Mean N with lift |",
            "| --- | ---: | ---: | ---: | ---: |",
        ]
    )
    for rule in ("fixed", "naive", "bonferroni"):
        a, b = [result["monitoring"][k][rule] for k in ("null", "alternative")]
        lines.append(
            f"| {rule} | {a['rejection']['mean']:.1%} | {b['rejection']['mean']:.1%} "
            f"| {a['customers']['mean']:,.0f} | {b['customers']['mean']:,.0f} |"
        )
    lines.extend(
        [
            "",
            "### What happens when ten metrics are tested?",
            "",
            "FWER is the probability of any false rejection. FDR averages the fraction of "
            "discoveries that are false. Sensitivity is the true effect detection rate. "
            "Shared trials correlate metrics within customers.",
            "",
            "| Dependence | Signals | Method | FWER | FDR | Sensitivity |",
            "| --- | ---: | --- | ---: | ---: | ---: |",
        ]
    )
    for case, methods in result["families"].items():
        name, signals = case.split("-")
        for method, m in methods.items():
            power = f"{m['sensitivity']['mean']:.1%}" if "sensitivity" in m else "—"
            lines.append(
                f"| {name} | {signals} | {method} | {m['fwer']['mean']:.1%} | "
                f"{m['fdr']['mean']:.1%} | {power} |"
            )
    return "\n".join(lines) + "\n"
