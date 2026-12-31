"""Exercise real PostgreSQL constraints inside a rolled-back test transaction."""

import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Connection, inspect, text
from sqlalchemy.exc import IntegrityError, ProgrammingError

from causaliq.cohort import development_inputs, persist
from causaliq.contracts import Study
from causaliq.demo import FIXTURE
from causaliq.experiment import manifest_for, replay, run
from causaliq.simulation import CampaignPlan, generate
from causaliq.storage import database, load, store


def config(connection: Connection) -> Config:
    settings = Config("alembic.ini")
    settings.attributes["connection"] = connection
    return settings


@pytest.fixture
def db() -> Iterator[Connection]:
    engine = database(test=True)
    with engine.connect() as connection:
        if connection.scalar(text("SELECT current_database()")) != "causaliq_test":
            pytest.fail("Integration tests require the disposable test database")
        command.upgrade(config(connection), "head")
        yield connection
        connection.rollback()
    engine.dispose()


def test_migration_round_trip(db: Connection) -> None:
    tables = {
        "campaign_units",
        "dataset_versions",
        "simulation_runs",
        "simulation_units",
        "benchmark_runs",
        "portfolio_runs",
    }
    assert tables <= set(inspect(db).get_table_names())
    command.downgrade(config(db), "base")
    assert tables.isdisjoint(inspect(db).get_table_names())
    command.upgrade(config(db), "head")
    assert tables <= set(inspect(db).get_table_names())


def test_reimport(db: Connection) -> None:
    digest = store(db, FIXTURE)
    assert store(db, Study(FIXTURE.observations[::-1])) == digest
    assert load(db, digest) == FIXTURE
    assert db.scalar(text("SELECT count(*) FROM dataset_versions")) == 1
    assert db.scalar(text("SELECT count(*) FROM campaign_units")) == 4


def test_failed_batch_rolls_back(db: Connection) -> None:
    db.execute(text("ALTER TABLE campaign_units ADD CHECK (customer_id <> 'demo-03')"))
    with pytest.raises(IntegrityError), db.begin_nested():
        store(db, FIXTURE)
    assert db.scalar(text("SELECT count(*) FROM dataset_versions")) == 0
    assert db.scalar(text("SELECT count(*) FROM campaign_units")) == 0


def test_integrity_checks(db: Connection) -> None:
    with pytest.raises(KeyError):
        load(db, "unknown")
    digest = store(db, FIXTURE)
    with pytest.raises(IntegrityError), db.begin_nested():
        db.execute(text("UPDATE campaign_units SET assignment = 2"))
    db.execute(text("UPDATE campaign_units SET converted = NOT converted"))
    with pytest.raises(ValueError, match="integrity"):
        load(db, digest)


def test_simulation_access(db: Connection) -> None:
    plan = CampaignPlan(size=500)
    data = generate(plan)
    persist(db, "test", manifest_for(plan, data), data.observed)
    db.execute(text("SET LOCAL ROLE causaliq_development"))
    visible: list[str] = list(
        db.execute(text("SELECT DISTINCT split FROM development_units")).scalars()
    )
    assert set(visible) == {"train", "validation"}
    for query in ("SELECT * FROM simulation_units", "SELECT * FROM simulation_runs"):
        with pytest.raises(ProgrammingError) as denied, db.begin_nested():
            db.execute(text(query))
        assert getattr(denied.value.orig, "sqlstate", None) == "42501"


def test_replay_and_inputs(tmp_path: Path) -> None:
    engine = database(test=True)
    with engine.begin() as connection:
        assert connection.scalar(text("SELECT current_database()")) == "causaliq_test"
        command.upgrade(config(connection), "head")
    plan = CampaignPlan(size=500, features=("z",))
    path = run(engine, tmp_path, plan)
    assert replay(engine, tmp_path, path) == path
    run_id = path.parent.name
    rows = generate(plan).observed
    for split in ("train", "validation"):
        inputs = development_inputs(engine, run_id, split)
        expected = rows[rows.split == split].reset_index(drop=True)
        assert inputs.features.equals(expected[["z"]])
        assert inputs.assignment.equals(expected.assignment)
        assert inputs.converted.equals(expected.converted)
    with pytest.raises(PermissionError):
        development_inputs(engine, run_id, "final")
    manifest = json.loads(path.read_text())
    manifest["observed_sha256"] = "bad"
    path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="manifest mismatch"):
        replay(engine, tmp_path, path)
    engine.dispose()
