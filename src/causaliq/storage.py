"""PostgreSQL persistence for binary campaign snapshots."""

import os
from dataclasses import asdict

from sqlalchemy import URL, Connection, Engine, create_engine, text

from causaliq.contracts import Observation, Study


def database(*, test: bool = False) -> Engine:
    """Connect only to the local development or disposable test service."""
    return create_engine(
        URL.create(
            "postgresql+psycopg",
            username="causaliq",
            password=os.environ["POSTGRES_PASSWORD"],
            host="127.0.0.1" if test else os.getenv("CAUSALIQ_DB_HOST", "127.0.0.1"),
            port=55433 if test else int(os.getenv("CAUSALIQ_DB_PORT", "55432")),
            database="causaliq_test" if test else "causaliq",
        ),
        hide_parameters=True,
    )


def store(connection: Connection, study: Study) -> str:
    """Insert a snapshot once within the caller's transaction. Return its digest."""
    digest = study.digest
    inserted = connection.scalar(
        text("""
            INSERT INTO dataset_versions (digest, row_count)
            VALUES (:digest, :count)
            ON CONFLICT (digest) DO NOTHING
            RETURNING digest
        """),
        {"digest": digest, "count": len(study.observations)},
    )
    if inserted is not None:
        connection.execute(
            text("""
                INSERT INTO campaign_units (digest, customer_id, assignment, converted)
                VALUES (:digest, :customer_id, :assignment, :converted)
            """),
            [{"digest": digest, **asdict(row)} for row in study.observations],
        )
    return digest


def load(connection: Connection, digest: str) -> Study:
    """Read a snapshot and reject missing or inconsistent data."""
    count = connection.scalar(
        text("SELECT row_count FROM dataset_versions WHERE digest = :digest"),
        {"digest": digest},
    )
    if count is None:
        raise KeyError(digest)
    rows = connection.execute(
        text("""
            SELECT customer_id, assignment, converted FROM campaign_units
            WHERE digest = :digest ORDER BY customer_id
        """),
        {"digest": digest},
    )
    study = Study(
        tuple(Observation(row.customer_id, row.assignment, row.converted) for row in rows)
    )
    if len(study.observations) != count or study.digest != digest:
        raise ValueError("snapshot integrity check failed")
    return study
