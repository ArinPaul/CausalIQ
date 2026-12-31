# Local development and study commands

Run commands from the repository root.

## Run the four-customer demo

From the repository root, start Docker Desktop. On a fresh checkout use Make, Docker Compose v2, Python 3.12 and uv 0.14.0. If uv is missing, install it locally with `python3.12 -m pip install --target .tools uv==0.14.0`. The Makefile prefers that installation.

```sh
# Generate the development password only once. Keep it with the local volume.
test -f .env || (umask 077 && printf 'POSTGRES_PASSWORD=%s\n' "$(openssl rand -hex 24)" > .env)
make setup
make up migrate demo
```

The demo commits a synthetic snapshot, opens another connection and verifies its content hash. Repeat `make demo` to check idempotence. Expect four rows and one dataset version on a new database. Inspect them directly with

```sh
docker compose exec db psql -U causaliq -c 'SELECT * FROM campaign_units ORDER BY customer_id'
```

## Simulate and replay a campaign

After setup with PostgreSQL running, apply the migrations and generate the default heterogeneous campaign.

```sh
make migrate simulate
# Pass the manifest path printed by the command above
make replay MANIFEST="artifacts/simulations/<run-id>/manifest.json"
```

Replace the example path, including the angle brackets, with the printed path. To vary the study, run `make simulate ARGS="--scenario constant --size 10000 --seed 7"`. Scenario choices are `null`, `constant` and `heterogeneous`. See the [statistical walkthrough](simulation.md) for interpretation and access boundaries.

## Verify and shut down

```sh
make check                                  # Ruff, strict mypy, unit tests, no database
docker compose --profile test up -d --wait test-db
make integration                            # migrations, constraints, rollback and replay
make app-check dml-check                    # disposable database still running
make training-check policy-check uplift-check
make wheel                                  # rebuilds the disposable .venv-wheel environment
make down                                   # removes containers, keeps development volume
```

Development listens on loopback port 55432. Tests use a separate in-memory PostgreSQL service on 55433. Keep both ports free. The local database owner is for development only. Changing the password in the file alone will not rotate an initialized database credential. The wheel contains the Python package. Run migrations from the checkout.

[GitHub Actions](../.github/workflows/ci.yml) runs the checks on pushes and pull requests with an isolated PostgreSQL service. Successful pushes to main retain the wheel as a workflow artifact.

## Run a fixed-horizon A/B test

After `make setup`, run `make hillstrom` once if the local archive is absent. Run `make report` for the Hillstrom decision memo and `make calibration` for the repeated-trial checks. For a PostgreSQL simulation use `make report ARGS="--simulation RUN_ID"` with the manifest directory name. See the [analysis plan](experiment-plan.md) and [walkthrough and validation results](phase-3a.md).

Run `make advanced` for the [Phase 3B comparison and replay](phase-3b.md). It uses the same archive and keeps the original decision rule fixed.

## Compare job training outcomes

Use `make lalonde` once if the local data file is absent. Run `make training-check` for the isolated study tests, then `make training` for the report, balance plot and simulation evidence. See the [Phase 4 walkthrough](phase-4.md) and [prespecified protocol](training-plan.md).

## Study staggered policy adoption

Use `make policy-data` once if inputs are missing. Run `make policy-check` and `make policy` for the [county employment analysis](phase-5.md), event study and synthetic stress tests. The [protocol](policy-plan.md) defines the cohort weights and inference limits.

## Benchmark double machine learning

Run `make up migrate` and `make dml` after setup. Use `make dml-ui` for local MLflow on port 5050. See the [DML walkthrough and replay commands](phase-6.md) and [simulation protocol](dml-plan.md).

## Evaluate customer targeting

The [targeting study](phase-7.md) compared uplift and response ranking at a fixed 20% budget. The one-time historical evaluation is complete. Use `make uplift-report` to view saved aggregate results and `make uplift-check` for synthetic tests. See the [frozen protocol](uplift-plan.md) for assumptions and decision thresholds.
