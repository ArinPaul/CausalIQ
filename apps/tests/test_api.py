"""Verify publication through the real reader login on disposable PostgreSQL."""

import json
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import ProgrammingError

from apps.api import create_app
from apps.catalog import demo, publish
from causaliq.storage import database


def test_contract() -> None:
    owner = database(test=True)
    password = "ephemeral-reader-password"
    with owner.begin() as db:
        assert db.scalar(text("SELECT current_database()")) == "causaliq_test"
        config = Config("alembic.ini")
        config.attributes["connection"] = db
        command.upgrade(config, "head")
        publish(db, password)
        db.execute(
            text(
                "INSERT INTO portfolio_runs"
                " VALUES ('broken','failed','{}') ON CONFLICT DO NOTHING"
            )
        )
    reader = create_engine(owner.url.set(username="causaliq_reader", password=password))
    with TestClient(create_app(reader)) as client:
        assert client.get("/health").status_code == 200
        index = client.get("/v1/runs").json()
        assert len(index) == 7 and all("metrics" not in row for row in index)
        for path in Path("portfolio").glob("*.json"):
            assert client.get("/v1/runs/" + path.stem).json() == json.loads(path.read_text())
        assert client.get("/v1/runs/demo").json() == demo().model_dump(mode="json")
        for slug in ("broken", "missing", "' OR true --"):
            assert client.get("/v1/runs/" + slug).status_code == 404
        assert client.post("/v1/runs").status_code == 405
    for statement in (
        "SELECT * FROM portfolio_runs",
        "DELETE FROM published_runs",
        "UPDATE portfolio_runs SET status='failed'",
        "SELECT * FROM campaign_units",
    ):
        with pytest.raises(ProgrammingError, match="permission denied"), reader.begin() as db:
            db.execute(text(statement))
    reader.dispose()
    owner.dispose()


def test_planner() -> None:
    saved = json.loads(Path("portfolio/campaign.json").read_text())["metrics"]
    with TestClient(create_app()) as client:
        result = client.get("/v1/design?baseline=.01&lift=.003&available=17055").json()
        assert result["per_arm"] == saved["required_per_arm"]
        assert result["mde"] == pytest.approx(saved["detectable_lift"])
        assert client.get("/v1/design?baseline=.99&lift=.1&available=10").status_code == 422
