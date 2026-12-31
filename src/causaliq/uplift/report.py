"""Render from aggregate evidence only. Never read holdout outcomes here."""

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from causaliq.uplift.policy import BASE, Record
from causaliq.uplift.study import ROOT, verify


def chart(r: Record, path: Path) -> None:
    """Show cumulative gains and modeled net contribution over the budget range."""
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.6), layout="constrained")
    full = r["policies"]["all"]["gain"]
    for ax, title in zip(
        axes, ["Incremental purchases", "Projected contribution ($)"], strict=True
    ):
        ax.set(title=title, xlabel="Customers contacted (%)")
        ax.axvline(20, color="#9ca3af", ls=":", lw=1.5)
        ax.axhline(0, color="#ccc", lw=1)
        ax.grid(axis="y", alpha=0.2)
        ax.spines[["top", "right"]].set_visible(False)
    for key, label, color in [
        ("random", "Expected random", "#637083"),
        ("response", "Response", "#bd571b"),
        ("uplift", "Uplift", "#00776e"),
    ]:
        curve = r["curves"].get(key, r["curves"]["uplift"])
        x = np.array(curve["reach"])
        y = x * full if key == "random" else np.array(curve["gain"])
        for ax, v in zip(
            axes, [y, BASE["contribution"] * y - 1000 * BASE["cost"] * x], strict=True
        ):
            ax.plot(
                100 * x, v, label=label, color=color, ls="--" if key == "random" else "-", lw=2
            )
    axes[0].legend(frameon=False)
    fig.suptitle("Historical estimates per 1,000 eligible customers · 20% cap", fontsize=14)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def render(root: Path) -> str:
    """Report the prespecified comparison, diagnostics and secondary contrasts."""
    final = json.loads((root / "final.json").read_text())
    seal = verify(root, final["seal"])
    if (root / "opened").read_text() != final["seal"]:
        raise ValueError("scoring marker mismatch")
    dev = json.loads((root / "development.json").read_text())
    r = final["result"]
    h = r["health"]
    u = r["policies"]["uplift"]
    lo, hi = u["vs_random_ci"]
    lines = [
        "# Who should receive the campaign?",
        "",
        f"**{r['decision']}** · {seal['winner']} selected before final evaluation. "
        f"Projected net advantage over equal-budget random contact per 1,000 eligible "
        f"customers is ${r['vs_random']:,.2f} (paired 95% interval ${lo:,.2f} to ${hi:,.2f}).",
        "",
        f"Final cohort of {r['n']:,} with {r['events']} purchases and {r['contacts']:,} "
        f"available contacts. Assignment counts were {h['control']:,} controls and "
        f"{h['email']:,} assigned email. Allocation p = {h['allocation_p']:.4f}, "
        f"maximum absolute standardized difference {h['max_smd']:.3f}.",
        "",
        "## Frozen decision at 20% reach",
        "",
        "Values per 1,000 eligible customers assume $40 contribution per purchase and "
        "$0.05 per contact. Universal contact exceeds the budget. Intervals condition on "
        "fitted models and rebuild ranks on 2,000 paired customer resamples.",
        "",
        "| Policy | Purchases gained | Net USD | 95% net interval |",
        "| --- | ---: | ---: | ---: |",
    ]
    for name in ("none", "random", "response", "uplift", "all"):
        p = r["policies"][name]
        a, b = p["net_ci"]
        lines.append(f"| {name} | {p['gain']:+.2f} | {p['net']:+.2f} | {a:+.2f} to {b:+.2f} |")
    lines.extend(
        [
            "",
            f"Break-even cost per uplift contact at the assumed contribution "
            f"is ${r['break_even']:.3f}. The estimates are offline projections. "
            "Unsubscribes and long-run customer effects are unknown.",
            "",
            "![Gain and value by contact rate](curves.png)",
            "",
            "## Exploratory ranking checks",
            "",
            "AUUC integrates cumulative incremental purchases per 1,000 over reach "
            "from 0 to 1. Qini subtracts the random diagonal area.",
            "",
        ]
    )
    for name, c in r["curves"].items():
        lines.append(f"- {name} AUUC {c['auuc']:.3f}, Qini {c['qini']:.3f}")
    lines.extend(
        [
            "",
            "| Quintile (highest first) | N | Predicted lift | IPW lift |",
            "| --- | ---: | ---: | ---: |",
        ]
    )
    for i, bn in enumerate(r["bins"], 1):
        lines.append(
            f"| {i} | {bn['n']} | {100 * bn['predicted']:.3f} pp | "
            f"{100 * bn['effect']:.3f} pp |"
        )
    lines.extend(
        [
            "",
            "## Contribution sensitivity",
            "",
            "| Per purchase | Cost per email | Net per 1,000 | Versus random |",
            "| ---: | ---: | ---: | ---: |",
        ]
    )
    for item in r["sensitivity"]:
        lines.append(
            f"| {item['margin']} | {item['cost']:.2f} | {item['net']:+.2f} | "
            f"{item['vs_random']:+.2f} |"
        )
    lines.extend(
        [
            "",
            "## Validation selection",
            "",
            "Incremental purchases per 1,000 at the fixed cap, before final scoring.",
            "",
        ]
    )
    for name, value in seal["validation_gain"].items():
        lines.append(f"- {name} {value:+.3f}")
    lines.extend(
        [
            "",
            "## Synthetic benchmark",
            "",
            "Means over ten seeds. Error columns are probability units. Regret is "
            "purchases missed per 1,000 versus the equal-budget oracle. Response scores "
            "predict purchase probability, so effect errors do not apply.",
            "",
            "| Model | Root PEHE | Calibration error | Regret |",
            "| --- | ---: | ---: | ---: |",
        ]
    )
    for model in ("constant", "S", "T", "forest", "response"):
        metrics = [trial["metrics"][model] for trial in dev["trials"]]
        values = [
            f"{np.mean([m[k] for m in metrics]):.4f}" if k in metrics[0] else "—"
            for k in ("root_pehe", "calibration", "regret")
        ]
        lines.append("| " + model + " | " + " | ".join(values) + " |")
    chart(r, root / "curves.png")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    output = ROOT / "report.md"
    output.write_text(render(ROOT))
    print(output)
