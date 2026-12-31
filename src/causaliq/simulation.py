"""Randomized campaign generator. Only the simulation runner handles both outputs."""

from dataclasses import dataclass
from hashlib import sha256
from typing import NamedTuple

import numpy as np
import pandas as pd

EFFECTS = {"null": (0.0, 0.0), "constant": (0.02, 0.02), "heterogeneous": (-0.02, 0.04)}
PARTITIONS = ("train", "validation", "final")
SALT = "campaign-v1"


@dataclass(frozen=True, slots=True)
class CampaignPlan:
    """Population risk difference for all simulated customers assigned email vs none."""

    scenario: str = "heterogeneous"
    size: int = 10000
    seed: int = 42
    design: str = "randomized"
    unit: str = "customer"
    outcome: str = "conversion_14d"
    estimand: str = "assignment_ate"
    features: tuple[str, ...] = ("x", "z")

    def __post_init__(self) -> None:
        if (self.design, self.unit, self.outcome, self.estimand) != (
            "randomized",
            "customer",
            "conversion_14d",
            "assignment_ate",
        ):
            raise ValueError("unsupported campaign design or estimand")
        if self.scenario not in EFFECTS:
            raise ValueError("unknown scenario")
        if type(self.size) is not int or self.size < 6:
            raise ValueError("need at least six customers for three two-arm partitions")
        if type(self.seed) is not int or not 0 <= self.seed < 2**64:
            raise ValueError("seed must be an unsigned 64-bit integer")
        if self.features not in (("x",), ("z",), ("x", "z"), ("z", "x")):
            raise ValueError("only distinct baseline features x and z are allowed")

    @property
    def population_ate(self) -> float:
        """Average over equally probable baseline groups, in probability units."""
        low, high = EFFECTS[self.scenario]
        return (low + high) / 2


class Simulation(NamedTuple):
    observed: pd.DataFrame
    truth: pd.DataFrame


def partition(customer_id: str) -> str:
    """Assign a stable 60/20/20 bucket without using outcomes or row order."""
    key = sha256(f"{SALT}:{customer_id}".encode()).digest()
    bucket = int.from_bytes(key[:8], "big") % 100
    return "train" if bucket < 60 else "validation" if bucket < 80 else "final"


def generate(plan: CampaignPlan) -> Simulation:
    """Draw independent features, assignment and potential outcomes using PCG64."""
    x_rng, z_rng, arm_rng, control_rng, email_rng = (
        np.random.Generator(np.random.PCG64(child))
        for child in np.random.SeedSequence(plan.seed).spawn(5)
    )
    n = plan.size
    ids = [f"customer-{i:012d}" for i in range(n)]
    z = z_rng.integers(2, size=n)
    assignment = arm_rng.integers(2, size=n)
    effect = np.asarray(EFFECTS[plan.scenario])[z]
    p0 = 0.10 + 0.04 * z
    p1 = p0 + effect
    y0 = control_rng.random(n) < p0
    y1 = email_rng.random(n) < p1
    observed = pd.DataFrame(
        {
            "customer_id": ids,
            "split": [partition(i) for i in ids],
            "x": x_rng.standard_normal(n),
            "z": z,
            "assignment": assignment,
            "converted": np.where(assignment == 1, y1, y0),
        }
    )
    truth = pd.DataFrame(
        {
            "customer_id": ids,
            "p0": p0,
            "p1": p1,
            "effect": effect,
            "y0": y0,
            "y1": y1,
        }
    )
    return Simulation(observed, truth)


def counts(rows: pd.DataFrame) -> dict[tuple[str, int], int]:
    """Reject duplicate units, inconsistent splits and missing treatment arms."""
    if not rows.customer_id.is_unique:
        raise ValueError("customer crosses partitions or occurs twice")
    if not rows.customer_id.map(partition).equals(rows.split):
        raise ValueError("incorrect customer partition")
    groups = rows.groupby(["split", "assignment"]).size()
    result = {
        (str(s), int(t)): int(n)
        for s, t, n in groups.reset_index().itertuples(index=False, name=None)
    }
    if set(result) != {(s, t) for s in PARTITIONS for t in (0, 1)} or sum(
        result.values()
    ) != len(rows):
        raise ValueError("every partition must contain both arms")
    return result
