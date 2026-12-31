"""Prospective power for a fixed 20% targeting rule versus uniform random contact."""

import json
from hashlib import sha256
from math import ceil
from pathlib import Path
from statistics import NormalDist
from typing import NamedTuple

import numpy as np
from numpy.typing import NDArray

type Vector = NDArray[np.float64]
Q = 0.2
DELTA = 20 / (1000 * 40)
Z = NormalDist().inv_cdf(0.975)
REPS = 200_000
SEED = 20261


class Design(NamedTuple):
    """Total eligible customers and the experimental fraction emailed (0 denotes direct)."""

    n: int
    share: float
    shift: float = 0.0


def risks(control: float, email: float, delta: float, shift: float) -> Vector:
    """Top and remaining risk pairs (untreated, treated), preserving both marginal rates.

    Shift is the top stratum's untreated risk minus the population untreated risk.
    Delta is the policy advantage per eligible customer, not per email.
    """
    base = np.array([control, email])
    top_offset = np.array([shift, shift + delta / Q])
    p = np.concatenate((base + top_offset, base - Q / (1 - Q) * top_offset))
    if not np.all((0 < p) & (p < 1)):
        raise ValueError("Infeasible purchase probabilities")
    return p


def fractions(share: float) -> Vector:
    """Joint probabilities in the same order as risks, for a stratified email trial."""
    if not 0 < share < 1:
        raise ValueError("Email probability must be interior")
    return np.outer([Q, 1 - Q], [1 - share, share]).ravel()


def planned_total(p: Vector, share: float) -> int:
    """Approximate two-sided Wald design for 80% power, rounded up to 10,000."""
    variance = (Q * (1 - Q)) ** 2 * float(np.sum(p * (1 - p) / fractions(share)))
    required = (Z + NormalDist().inv_cdf(0.8)) ** 2 * variance / DELTA**2
    return 10_000 * ceil(required / 10_000)


def shared(
    rng: np.random.Generator, p: Vector, design: Design, reps: int
) -> tuple[Vector, Vector]:
    """Simulate four independent binomial counts for fixed ranks and exact cell sizes."""
    sizes = np.rint(design.n * fractions(design.share)).astype(np.int64)
    if min(sizes) <= 1 or not np.allclose(
        sizes / design.n, fractions(design.share), rtol=0, atol=1e-12
    ):
        raise ValueError("Need exact allocation with at least two customers per cell")
    rates = rng.binomial(sizes, p, size=(reps, 4)) / sizes
    top0, top1, other0, other1 = rates.T
    diff = Q * (1 - Q) * ((top1 - top0) - (other1 - other0))
    se = Q * (1 - Q) * np.sqrt(np.sum(rates * (1 - rates) / (sizes - 1), axis=1))
    return diff, se


def direct(rng: np.random.Generator, p: Vector, n: int, reps: int) -> tuple[Vector, Vector]:
    """Simulate the two-policy benchmark with exact reach and a pooled score test."""
    if n % 10 or n < 10:
        raise ValueError("Two equal arms must each split exactly into fifths")
    arm = n // 2
    cap = arm // 5
    # Randomly emailing cap customers without replacement induces overlap with the top fifth.
    overlap = rng.hypergeometric(cap, arm - cap, cap, size=reps)
    top0, top1, other0, other1 = p
    targeted = rng.binomial(cap, top1, size=reps) + rng.binomial(arm - cap, other0, size=reps)
    random = (
        rng.binomial(overlap, top1)
        + rng.binomial(cap - overlap, top0)
        + rng.binomial(cap - overlap, other1)
        + rng.binomial(arm - 2 * cap + overlap, other0)
    )
    pooled = (targeted + random) / n
    return (targeted - random) / arm, np.sqrt(2 * pooled * (1 - pooled) / arm)


def simulate(
    design: Design, p: Vector, rng: np.random.Generator, reps: int
) -> tuple[float, float]:
    """Return two-sided rejection frequency and mean modeled gain in USD per 1,000."""
    if design.share == 0:
        diff, se = direct(rng, p, design.n, reps)
    else:
        diff, se = shared(rng, p, design, reps)
    return float(np.mean(np.abs(diff) > Z * se)), float(diff.mean() * 40000)


def main() -> None:
    """Run a fixed scenario grid using development data only. No historical scores needed."""
    data = Path("portfolio/campaign.json").read_bytes()
    metrics = json.loads(data)["metrics"]
    c, t = (
        k / n for k, n in zip(metrics["events"], metrics["control_and_email_n"], strict=True)
    )
    print(f"Development SHA256 {sha256(data).hexdigest()} | numpy {np.__version__}")
    print(f"{REPS:,} draws per scenario and hypothesis | seed {SEED}")
    alt = risks(c, t, DELTA, 0)
    designs = [
        Design(948000, 0),
        Design(193000, 0.5),
        Design(planned_total(alt, 0.5), 0.5),
        Design(planned_total(alt, 0.2), 0.2),
        Design(193000, 0.5, -0.00125),
        Design(193000, 0.5, 0.003),
        Design(210000, 0.5, 0.003),
        Design(planned_total(risks(c, t, DELTA, 0.003), 0.5), 0.5, 0.003),
    ]
    print("Design | Enrolled | Emails | Top baseline | Null rejection | Power | Mean gain")
    for i, d in enumerate(designs):
        rng = np.random.default_rng([SEED, i])
        null, _ = simulate(d, risks(c, t, 0, d.shift), rng, REPS)
        power, mean = simulate(d, risks(c, t, DELTA, d.shift), rng, REPS)
        label = f"{d.share:.0%}" if d.share else "Direct"
        print(
            f"{label:6} | {d.n:8,} | {round(d.n * (d.share or Q)):6,} | {c + d.shift:.3%} | "
            f"{null:.3%} | {power:.3%} | ${mean:.3f}"
        )


if __name__ == "__main__":
    main()
