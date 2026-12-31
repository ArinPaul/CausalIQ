"""Maintainer-only export of selected aggregate evidence, never shipped as raw data."""

import json
from hashlib import sha256
from pathlib import Path
from typing import Any

type Record = dict[str, Any]


def export(key: str, title: str, kind: str, pattern: str, warning: str) -> None:
    """Project the frozen study onto aggregate fields and retain its provenance."""
    (path,) = Path("artifacts").glob(pattern)
    d = json.loads(path.read_text())
    body: Record = {}
    if key == "campaign":
        body = {
            k: d[k]
            for k in (
                "primary",
                "control_and_email_n",
                "events",
                "allocation_p",
                "absolute_smd",
                "missing_by_arm",
                "issues",
                "decision",
                "guardrail",
                "spend",
                "visit_rates",
                "baseline_assumed",
                "minimum_lift",
                "required_per_arm",
                "detectable_lift",
            )
        }
    if key == "advanced":
        body = {k: d[k] for k in ("monitoring", "history", "precision", "families")}
    if key == "training":
        body = d["lalonde"]
    if key == "policy":
        body = {k: d["panel"][k] for k in ("events", "placebo", "twfe")}
    if key == "dml":
        body = {k: v["summary"] for k, v in d["results"].items()}
    if key == "targeting":
        body = {**d["result"], "winner": d["winner"], "seal": d["seal"]}
    if not body:
        raise ValueError(key)
    data = {
        "id": key,
        "title": title,
        "kind": kind,
        "source": str(path),
        "digest": sha256(path.read_bytes()).hexdigest(),
        "warning": warning,
        "metrics": body,
    }
    Path(f"portfolio/{key}.json").write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    export(
        "campaign",
        "Email conversion",
        "Randomized",
        "experiments/9a51*/results.json",
        "Unsubscribe data is unavailable. Consider a follow-up pilot only.",
    )
    export(
        "advanced",
        "Experiment sensitivity",
        "Mixed",
        "advanced/7434*/results.json",
        "Stopping and multiplicity results come from simulations.",
    )
    export(
        "training",
        "Training and earnings",
        "Observational",
        "training/5f69*/results.json",
        "Two baseline imbalances remain. Treat earnings gaps as descriptive.",
    )
    export(
        "policy",
        "Teen employment",
        "Panel",
        "policy/5372*/results.json",
        "Few treated states and a negative placebo limit causal interpretation.",
    )
    export(
        "dml",
        "Double machine learning",
        "Synthetic",
        "dml/5c73*/results.json",
        "Synthetic outcomes only. Unobserved confounding invalidates identification.",
    )
    export(
        "targeting",
        "Email targeting",
        "Randomized",
        "uplift/final.json",
        "The paired interval includes zero. The holdout has already been used.",
    )
