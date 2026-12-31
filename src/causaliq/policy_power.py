"""Prospective sizing for an equal-reach policy trial using development counts only."""

import json
from math import ceil, isfinite, sqrt
from pathlib import Path
from statistics import NormalDist


def per_arm(baseline: float, gain: float, margin: float = 40.0) -> int:
    """Size each policy arm for 80% power against zero at two-sided alpha 0.05.

    Gain is USD per 1,000 eligible customers, margin is USD per incremental purchase.
    Assume independent binary outcomes, equal allocation, complete follow-up and
    identical contact costs. Reject infeasible rates or nonpositive economics.
    Round up to whole thousands so a 20% contact budget is exact.
    """
    if not all(map(isfinite, (baseline, gain, margin))) or margin <= 0:
        raise ValueError("Use finite inputs and a positive margin")
    delta = gain / margin / 1000
    target = baseline + delta
    if not 0 < baseline < target < 1:
        raise ValueError("Both purchase rates must be interior and the gain positive")
    pooled = (baseline + target) / 2
    # The score test pools the rates under H0. Under H1 the rates differ.
    null_sd = sqrt(2 * pooled * (1 - pooled))
    alt_sd = sqrt(baseline * (1 - baseline) + target * (1 - target))
    z = NormalDist().inv_cdf
    required = ((z(0.975) * null_sd + z(0.8) * alt_sd) / delta) ** 2
    return 1000 * ceil(required / 1000)


def main() -> None:
    """Print illustrative scenarios for the frozen 20% cap, without reading final data."""
    data = json.loads(Path("portfolio/campaign.json").read_text())["metrics"]
    control, email = (
        events / n
        for events, n in zip(data["events"], data["control_and_email_n"], strict=True)
    )
    baseline = 0.8 * control + 0.2 * email
    print(f"Random 20% contact policy: {baseline:.4%} expected 14-day conversion")
    print("USD gain per 1,000 |  per arm |    total | total emails")
    for gain in (10, 20, 40):
        n = per_arm(baseline, gain)
        print(f"{gain:18} | {n:8,} | {2 * n:8,} | {2 * n // 5:12,}")


if __name__ == "__main__":
    main()
