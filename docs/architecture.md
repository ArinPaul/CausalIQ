# System architecture

## Local modular monolith

One Python package owns analysis. A command-line runner coordinates work. PostgreSQL is the system of record for observations, study definitions and results. Batch computation stays outside HTTP requests.

```mermaid
flowchart LR
  A[Local source or simulator] --> B[Validate and stage]
  B --> C[(PostgreSQL)]
  C --> D[SQL cohort and split views]
  D --> E[Python runner]
  E --> F[Estimators and diagnostics]
  F --> G[Evaluation and report]
  H[Private simulation truth] --> G
  G --> L[Curated aggregates]
  L --> C
  G --> I[Local artifacts and MLflow]
  C --> J[FastAPI read role]
  J --> K[Streamlit and Plotly]
```

### Proposed repository layout

Phase 1 implements the Python package, Compose services, migration 0001, automated checks and fixture demo. The tree below describes the intended final structure. Keep contracts and storage as single modules until additional designs warrant subpackages.

The current demo validates four immutable observations in Python, hashes a canonical ordering and inserts metadata plus rows in one SQLAlchemy transaction. PostgreSQL enforces the composite customer key and binary assignment. A unique digest prevents duplicate imports. Reads verify both count and digest. This small fixture uses parameterized batch inserts. Staging, COPY, parser provenance and the broader run schema below are future work.

```text
AGENTS.md                  README.md
docs/                      proposal, protocol, roadmap, later decision records
pyproject.toml             package, tool settings and dependency groups
uv.lock                    pinned environment
compose.yaml               local PostgreSQL, API and dashboard profiles
Dockerfile                 release image
.env.example               names and development defaults only
migrations/                Alembic schema revisions
sql/                       cohort queries and quality checks
configs/                   versioned study definitions
src/causaliq/
  contracts/               typed study, dataset and result schemas
  storage/                 SQLAlchemy, psycopg, transactions and bulk loads
  datasets/                source adapters and simulators
  design/                  eligibility, feature roles and split assignment
  experimentation/         power, health checks, fixed and sequential tests, CUPED, Bayesian inference and multiplicity
  estimators/              matching, panel and ML methods
  evaluation/              diagnostics, simulation scoring and policy value
  runs/                    orchestration, manifests and tracking
  cli/                     batch entry point
apps/api.py                read-only FastAPI routes
apps/dashboard.py          Streamlit views and Plotly charts
portfolio/                 aggregate snapshots with source hashes
tests/                     unit, integration, statistical and end-to-end suites
.github/workflows/         checks and release packaging
data/   artifacts/         ignored local files
```

### Database contracts

| Relation | Grain and invariant |
| --- | --- |
| dataset_versions | One immutable source revision per content hash and parser version. Record provenance, schema, terms and row counts |
| campaign_units | One row per version and customer key. Store assignment, baseline attributes and separate outcome fields with domain checks |
| training_units | One row per version and participant. Keep earnings in documented units |
| county_periods | One row per version, county and year. Preserve first treatment year and state mapping |
| studies and splits | Immutable analysis specification and one partition per study and independent unit. Link to the source revision |
| runs | Unique attempt ID, study, code and environment hashes, seeds, status, timestamps, failure reason and optional MLflow ID |
| estimates and diagnostics | Run, contrast, population, metric, unit, estimate, interval method and bounds where supported, diagnostic severity |
| artifacts | Run, artifact type, local relative path and checksum. Exclude raw records from served reports |

Use foreign keys and uniqueness constraints. Index version and unit joins plus run lookups. Inspect SQL plans before adding more indexes. Load with COPY into staging, validate counts, keys and domains, then promote in one transaction. Repeated imports of the same revision return the existing version. Preserve failed import details without partially visible data.

### Phase 2 simulation storage

Migration 0002 separates synthetic campaigns from the four-row smoke fixture. The simulator stores canonical JSON in simulation_runs and observed records in simulation_units keyed by run and customer. Development reads use a filtered view under a restricted role. [Simulation and replay](simulation.md) documents this boundary. A simulation ID identifies reproducible content. Later analysis attempts will have separate IDs, allowing multiple estimators to consume the same cohort.

### Experiment contracts

- **Phase 3A** adds a versioned plan to each randomized study. Store the allocation, analysis population, metric definitions, guardrails, minimum detectable effect, power, significance level and outcome horizon. The CLI and later dashboard share the same calculation functions.
- **Phase 3B** adds the covariate and adjustment rule, prior and loss function, hypothesis families and monitoring schedule where applicable. Changes create a new plan revision. Store each scheduled look under a unique run and look number with mature counts, boundary, statistic and decision. Enforce ordered, idempotent replay and prevent further decisions after stopping.
- Keep confidence and credible intervals distinguishable in the result schema. Persist raw and adjusted p-values with their family and method. Link simulation reports to their scenario, seed and baseline.

### Execution and failure handling

1. Validate a study definition containing design, eligibility, estimand, outcome, horizon, feature allowlist, split, methods and decision thresholds. Reject incompatible combinations such as a panel estimator on customer rows.
2. Create a pending attempt. Resolve immutable inputs, record a manifest and transition to running. Use explicit ordered queries and bounded Pandas extracts. Fit transformations inside folds. Keep each estimator callable with in-memory data and a typed specification.
3. Return estimates, target population, units, effective sample counts, uncertainty and diagnostics. Block recommendations on invalid designs. Persist the reason if an estimator fails.
4. Write files to a temporary run directory, verify hashes and finalize paths before committing results and success status together. Readers see successful runs only. Reconcile orphaned files and stale attempts after interruptions. Retry under a new attempt ID.
5. Add MLflow for ML comparisons with local tracking and artifact storage. Link by run ID. PostgreSQL remains authoritative for published summaries. Flag tracking failures and allow replay from the manifest.

### Runtime and delivery

Keep the study environments separate from the locked [application environment](../apps/pyproject.toml). One non-root image runs the initializer, FastAPI and Streamlit as separate Compose services. Application startup never fits an estimator or reads a private study directory.

The initializer alone receives both database credentials. It upgrades Alembic, provisions the reader password, validates the snapshot envelopes and upserts the six studies plus a generated A/A result in a transaction. The owner also runs local research jobs. Migration 0004 creates a cluster role in the dedicated PostgreSQL instance. The role has SELECT on a filtered view and no grants on source tables. The dashboard receives only the internal API address. The local HTTP services have no authentication and bind to loopback.

The versioned API provides study summaries, diagnostics and the same power calculation used by the CLI. Missing and failed records share a 404 response. Planner requests never mutate stored evidence. See [runtime checks and release process](phase-8.md).
