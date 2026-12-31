"""Persist synthetic cohorts and restrict the data passed to model code."""

from __future__ import annotations

from typing import NamedTuple

import pandas as pd
from sqlalchemy import Connection, Engine, text

from causaliq.simulation import CampaignPlan, counts


class Inputs(NamedTuple):
    """Baseline matrix, treatment indicator and observed outcome for one split."""

    features: pd.DataFrame
    assignment: pd.Series[int]
    converted: pd.Series[bool]


def development_inputs(engine: Engine, run_id: str, split: str = "train") -> Inputs:
    """Supply only allowlisted features from one development partition."""
    if split not in ("train", "validation"):
        raise PermissionError("final evaluation is sealed")
    with engine.begin() as db:
        features = db.scalar(
            text("""
            SELECT manifest->'plan'->'features' FROM simulation_runs WHERE run_id=:id
        """),
            {"id": run_id},
        )
        if features is None:
            raise KeyError(run_id)
        columns = CampaignPlan(features=tuple(features)).features
        db.execute(text("SET LOCAL ROLE causaliq_development"))
        rows = pd.read_sql(
            text("""
            SELECT x, z, assignment, converted FROM development_units
            WHERE run_id=:id AND split=:split ORDER BY customer_id
        """),
            db,
            params={"id": run_id, "split": split},
        )
    return Inputs(rows[list(columns)], rows["assignment"], rows["converted"])


def persist(db: Connection, run_id: str, manifest: str, rows: pd.DataFrame) -> None:
    """Load in one transaction and verify SQL counts and values, including on replay."""
    expected = counts(rows)
    inserted = db.scalar(
        text("""
        INSERT INTO simulation_runs VALUES (:id, CAST(:manifest AS jsonb))
        ON CONFLICT DO NOTHING RETURNING run_id
    """),
        {"id": run_id, "manifest": manifest},
    )
    if inserted is not None:
        db.execute(
            text("""
            INSERT INTO simulation_units
            (run_id,customer_id,split,x,z,assignment,converted)
            VALUES (:id,:customer_id,:split,:x,:z,:assignment,:converted)
        """),
            [
                dict(id=run_id, customer_id=i, split=s, x=x, z=z, assignment=t, converted=y)
                for i, s, x, z, t, y in rows.itertuples(index=False, name=None)
            ],
        )
    elif not db.scalar(
        text("""
        SELECT manifest=CAST(:manifest AS jsonb) FROM simulation_runs WHERE run_id=:id
    """),
        {"id": run_id, "manifest": manifest},
    ):
        raise ValueError("stored manifest differs")
    grouped = db.execute(
        text("""
        SELECT split, assignment, count(*) FROM simulation_units
        WHERE run_id=:id GROUP BY split, assignment
    """),
        {"id": run_id},
    )
    if {(s, t): n for s, t, n in grouped} != expected:
        raise ValueError("PostgreSQL and pandas arm counts differ")
    stored = pd.read_sql(
        text("""
        SELECT customer_id,split,x,z,assignment,converted FROM simulation_units
        WHERE run_id=:id ORDER BY customer_id
    """),
        db,
        params={"id": run_id},
    )
    if not stored.equals(rows):
        raise ValueError("stored cohort differs from generated rows")
