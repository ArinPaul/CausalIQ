UV := $(if $(wildcard .tools/bin/uv),.tools/bin/uv,uv)
export UV_CACHE_DIR := $(CURDIR)/.uv-cache
RUN := $(UV) run --locked
DB_RUN := $(RUN) $(if $(wildcard .env),--env-file .env)

.PHONY: setup up migrate demo check integration wheel down
setup:
	$(UV) sync --locked

up:
	docker compose up -d --wait db

migrate:
	$(DB_RUN) alembic upgrade head

demo:
	$(DB_RUN) python -m causaliq.demo

check:
	$(RUN) ruff format --check src migrations tests
	$(RUN) ruff check src migrations tests
	$(RUN) mypy
	$(RUN) pytest -q tests/unit

integration:
	$(DB_RUN) pytest -q tests/integration

wheel:
	$(UV) build --wheel
	$(UV) venv --clear .venv-wheel
	UV_PROJECT_ENVIRONMENT=.venv-wheel $(UV) sync --locked --no-dev --no-install-project
	$(UV) pip install --python .venv-wheel/bin/python --no-deps dist/causaliq-*.whl
	.venv-wheel/bin/python -I -c "from causaliq.demo import FIXTURE; assert len(FIXTURE.observations) == 4"

down:
	docker compose --profile test --profile app down

.PHONY: simulate replay
simulate:
	$(DB_RUN) python -m causaliq.experiment $(ARGS)

replay:
	$(DB_RUN) python -m causaliq.experiment --replay "$(MANIFEST)"

.PHONY: hillstrom report calibration
hillstrom:
	mkdir -p data/raw
	curl --fail --location --proto '=https' https://github.com/maks-sh/scikit-uplift-data/releases/download/hillstrom-v1/hillstorm_no_indices.csv.gz -o data/raw/hillstrom.csv.gz
	$(RUN) python -c "from causaliq.experimentation.hillstrom import cohort; print(cohort()[1])"

report:
	$(DB_RUN) python -m causaliq.experimentation.report $(ARGS)

calibration:
	$(RUN) python -m causaliq.experimentation.validation

.PHONY: advanced
advanced:
	$(RUN) python -m causaliq.advanced.run $(ARGS)

TRAIN := $(UV) run --project studies/training --locked
export MPLCONFIGDIR := $(CURDIR)/.uv-cache/mpl
export MPLBACKEND := Agg

.PHONY: lalonde training training-check
lalonde:
	mkdir -p data/raw
	curl --fail --location --proto '=https' https://vincentarelbundock.github.io/Rdatasets/csv/MatchIt/lalonde.csv -o data/raw/lalonde.csv
	$(TRAIN) python -c "from causaliq.observational.data import lalonde; print(lalonde().shape)"

training:
	$(TRAIN) python -m causaliq.observational.run $(ARGS)

training-check:
	$(RUN) ruff format --check studies/training/tests
	$(RUN) ruff check studies/training/tests
	$(TRAIN) mypy src/causaliq/observational studies/training/tests
	$(TRAIN) pytest -q studies/training/tests

POLICY := $(UV) run --project studies/policy --locked
.PHONY: policy-data policy policy-check
policy-data:
	mkdir -p data/raw
	curl --fail --location --proto '=https' https://raw.githubusercontent.com/bcallaway11/did/master/data/mpdta.rda -o data/raw/mpdta.rda
	curl --fail --location --proto '=https' https://www2.census.gov/geo/docs/reference/codes/files/national_county.txt -o data/raw/counties.txt
	$(POLICY) python -c "from causaliq.panel.data import public; print(public().shape)"

policy:
	$(POLICY) python -m causaliq.panel.run $(ARGS)

policy-check:
	$(RUN) ruff format --check studies/policy/tests
	$(RUN) ruff check studies/policy/tests
	$(POLICY) mypy src/causaliq/panel studies/policy/tests
	$(POLICY) pytest -q studies/policy/tests

DML := $(UV) run --project studies/dml --locked
export MLFLOW_ENABLE_SYSTEM_METRICS_LOGGING := false
export MLFLOW_DISABLE_TELEMETRY := true
export OMP_NUM_THREADS := 1

.PHONY: dml dml-check dml-ui
dml:
	$(DML) $(if $(wildcard .env),--env-file .env) python -m causaliq.dml.run $(ARGS)

dml-check:
	$(RUN) ruff format --check studies/dml/tests
	$(RUN) ruff check studies/dml/tests
	$(DML) $(if $(wildcard .env),--env-file .env) mypy src/causaliq/dml studies/dml/tests
	$(DML) $(if $(wildcard .env),--env-file .env) pytest -q studies/dml/tests

dml-ui:
	$(DML) mlflow ui --backend-store-uri sqlite:///artifacts/dml/mlflow.db --host 127.0.0.1 --port 5050

UPLIFT := $(UV) run --project studies/uplift --locked
.PHONY: uplift-prepare uplift-score uplift-check uplift-report
uplift-prepare:
	$(UPLIFT) python -m causaliq.uplift.study

uplift-score:
	$(UPLIFT) python -m causaliq.uplift.study --score "$(SEAL)"

uplift-check:
	$(RUN) ruff format --check studies/uplift/tests
	$(RUN) ruff check studies/uplift/tests
	$(UPLIFT) mypy src/causaliq/uplift studies/uplift/tests
	$(UPLIFT) pytest -q studies/uplift/tests

uplift-report:
	$(UPLIFT) python -m causaliq.uplift.report

APPS := $(UV) run --project apps --locked
.PHONY: app-check launch platform release
app-check:
	$(RUN) ruff format --check apps/*.py apps/tests
	$(RUN) ruff check apps/*.py apps/tests
	$(APPS) mypy apps/*.py apps/tests
	$(APPS) $(if $(wildcard .env),--env-file .env) python -m pytest -q apps/tests

launch:
	docker build -t causaliq:local .
	$(MAKE) platform

platform:
	@umask 077; touch .env; for key in POSTGRES_PASSWORD READER_PASSWORD; do \
		grep -q "^$$key=" .env || printf '\n%s=%s\n' "$$key" "$$(openssl rand -hex 24)" >> .env; \
	done
	docker compose up -d --wait db
	docker compose --profile app run --rm init
	docker compose --profile app up -d --wait api dashboard
	python3 apps/smoke.py
	docker compose --profile app exec -T dashboard python -m apps.walkthrough

release: launch
	mkdir -p dist
	docker save -o dist/causaliq.tar causaliq:local
	cd dist && gzip -f causaliq.tar && gzip -t causaliq.tar.gz && shasum -a 256 causaliq.tar.gz > SHA256SUMS && shasum -a 256 -c SHA256SUMS

.PHONY: site
site:
	node --check web/demo.js
	node web/build.mjs

.PHONY: policy-power
policy-power:
	$(RUN) python -m causaliq.policy_power

.PHONY: policy-trial
policy-trial:
	$(RUN) python -m causaliq.policy_trial
