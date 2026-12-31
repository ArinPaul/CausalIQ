"""Exercise real local tracking with a disposable PostgreSQL database."""

from hashlib import sha256
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from mlflow import MlflowClient
from sqlalchemy import text

from causaliq.dml import run as runner
from causaliq.dml.benchmark import PLAN
from causaliq.storage import database


def test_tracking_and_recovery(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    engine = database(test=True)
    with engine.begin() as db:
        assert db.scalar(text("SELECT current_database()")) == "causaliq_test"
        config = Config("alembic.ini")
        config.attributes["connection"] = db
        command.upgrade(config, "head")
    plan = {**PLAN, "trials": 2, "n": 200}
    folder = runner.run(engine, tmp_path, plan)
    with engine.connect() as db:
        record = db.execute(
            text("SELECT * FROM benchmark_runs WHERE run_id=:id"), {"id": folder.name}
        ).one()
    assert record.status == "complete"
    assert record.digest == sha256((folder / "results.json").read_bytes()).hexdigest()
    client = MlflowClient(tracking_uri=f"sqlite:///{tmp_path.resolve()}/mlflow.db")
    tracked = client.get_run(record.mlflow_id)
    assert tracked.info.status == "FINISHED"
    assert tracked.data.tags["postgres_run_id"] == folder.name
    assert tracked.data.metrics["observed-full.dml.bias"] == pytest.approx(
        record.summary["observed-full"]["summary"]["dml"]["bias"]
    )
    assert "report.md" in {a.path for a in client.list_artifacts(record.mlflow_id)}

    def unavailable(*args: object) -> None:
        raise RuntimeError("simulated tracking outage")

    monkeypatch.setattr(runner, "track", unavailable)
    with pytest.raises(RuntimeError, match="outage"):
        runner.run(engine, tmp_path, plan, folder / "results.json")
    other = next(f for f in tmp_path.iterdir() if f != folder and (f / "results.json").exists())
    with engine.connect() as db:
        failed = db.execute(
            text("SELECT * FROM benchmark_runs WHERE run_id=:id"), {"id": other.name}
        ).one()
    assert failed.status == "tracking_failed" and failed.digest == record.digest
    engine.dispose()
