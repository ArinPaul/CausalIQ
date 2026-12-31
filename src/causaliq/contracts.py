"""Validated observations for a binary randomized experiment."""

from dataclasses import dataclass
from hashlib import sha256
from json import dumps


@dataclass(frozen=True, slots=True)
class Observation:
    """One assigned customer and their conversion during the outcome window."""

    customer_id: str
    assignment: int
    converted: bool

    def __post_init__(self) -> None:
        if not isinstance(self.customer_id, str) or not self.customer_id.strip():
            raise ValueError("customer_id must be a nonempty string")
        if type(self.assignment) is not int or self.assignment not in (0, 1):
            raise ValueError("assignment must be integer 0 or 1")
        if type(self.converted) is not bool:
            raise ValueError("converted must be a boolean")


@dataclass(frozen=True, slots=True)
class Study:
    """Nonempty immutable study with one observation per customer."""

    observations: tuple[Observation, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.observations, tuple) or not self.observations:
            raise ValueError("expected a nonempty tuple of observations")
        if not all(isinstance(row, Observation) for row in self.observations):
            raise ValueError("invalid observation")
        if len({row.customer_id for row in self.observations}) != len(self.observations):
            raise ValueError("duplicate customer_id")

    @property
    def digest(self) -> str:
        """Identify this fixture independently of row ordering."""
        rows = sorted((r.customer_id, r.assignment, r.converted) for r in self.observations)
        payload = dumps(["binary-v1", rows], separators=(",", ":"))
        return sha256(payload.encode()).hexdigest()
