"""Typed portfolio contract shared by the publisher and read-only API."""

import json
import os
from pathlib import Path
from typing import Any

from psycopg import sql
from pydantic import BaseModel, Field
from sqlalchemy import Connection, text

from causaliq.experimentation.inference import conversion
from causaliq.simulation import CampaignPlan, generate
from causaliq.storage import database


class Summary(BaseModel):
    id: str
    title: str
    kind: str
    source: str
    digest: str = Field(pattern="^[a-f0-9]{64}$")
    warning: str


class Run(Summary):
    metrics: dict[str, Any]


def demo() -> Run:
    """Run a small synthetic A/A check locally with no public inputs."""
    from hashlib import sha256

    rows = generate(CampaignPlan("null", size=2000, seed=802)).observed
    dev = rows[rows.split != "final"]
    c, t = [(int(g.converted.sum()), len(g)) for _, g in dev.groupby("assignment")]
    return Run(
        id="demo",
        title="Synthetic A/A check",
        kind="Synthetic",
        source="CampaignPlan(null, 2000, seed=802) · development only",
        digest=sha256(dev.to_csv().encode()).hexdigest(),
        warning="A single null trial illustrates sampling noise, not calibration.",
        metrics={"primary": conversion(*c, *t)._asdict(), "control": c, "email": t},
    )


def publish(db: Connection, password: str) -> None:
    """Provision credentials and replace curated records in one transaction."""
    if len(password) < 20 or password == os.getenv("POSTGRES_PASSWORD"):
        raise ValueError("set a separate random reader password")
    driver = db.connection.driver_connection
    if driver is None:
        raise RuntimeError("Publisher requires an active connection")
    with driver.cursor() as cursor:
        cursor.execute(
            sql.SQL("ALTER ROLE causaliq_reader PASSWORD {}").format(sql.Literal(password))
        )
    runs = [
        Run.model_validate(json.loads(p.read_text())) for p in Path("portfolio").glob("*.json")
    ]
    if {r.id for r in runs} != {
        "campaign",
        "advanced",
        "policy",
        "training",
        "dml",
        "targeting",
    }:
        raise ValueError("incomplete portfolio")
    for r in [*runs, demo()]:
        db.execute(
            text("""INSERT INTO portfolio_runs VALUES (:slug,'complete',CAST(:data AS jsonb))
            ON CONFLICT(slug) DO UPDATE SET evidence=EXCLUDED.evidence,status='complete'"""),
            {"slug": r.id, "data": r.model_dump_json()},
        )


if __name__ == "__main__":
    with database().begin() as connection:
        publish(connection, os.environ["READER_PASSWORD"])
