# System architecture

CausalIQ separates research jobs, local application services and the public demo. The shared interface is a set of [aggregate study summaries](../portfolio/) with source digests. Someone opening the public site does not need access to the machine that produced the estimates.

## Data flow

```mermaid
flowchart TD
  A[Public data adapters] --> C[Study runners]
  B[Seeded simulations] --> C
  C --> D[Estimates and diagnostics]
  C --> E[Local MLflow tracking for DML]
  D --> F[Local research artifacts]
  F --> G[Curated JSON summaries]
  G --> H[Local publisher]
  H --> I[(PostgreSQL)]
  I --> J[Published results view]
  J --> K[FastAPI]
  K --> L[Streamlit and Plotly]
  G --> M[Static site build]
  M --> N[GitHub Pages]
```

## Research and reproducibility

The [Python package](../src/causaliq/) holds the statistical code, dataset adapters and study runners. The [study environments](../studies/) isolate dependencies for matching, policy evaluation, double ML and uplift. Each study uses a lockfile. Runners record input and code identifiers alongside configuration and statistical evidence.

The [simulation pipeline](simulation.md) separates observed assignments and outcomes from potential outcomes used for evaluation. Historical studies read local source archives through their own adapters. The [targeting protocol](uplift-plan.md) separates training, model selection and one-time evaluation. Both interfaces display the saved final result.

The [DML runner](../src/causaliq/dml/run.py) stores benchmark metadata in PostgreSQL and records a separate MLflow ID. A tracking outage can produce a `tracking_failed` status while preserving the statistical evidence. Check the [replay procedure](phase-6.md) before interpreting differences between attempts.

## PostgreSQL schema

| Migration | Relations | Contract |
| --- | --- | --- |
| [0001](../migrations/versions/0001_campaign.py) | `dataset_versions`, `campaign_units` | A digest identifies a positive row count. The composite customer key prevents duplicates within a snapshot. Assignment is binary. |
| [0002](../migrations/versions/0002_simulations.py) | `simulation_runs`, `simulation_units`, `development_units` | Run manifests identify simulations. The development role can select training and validation rows through a filtered view. |
| [0003](../migrations/versions/0003_benchmarks.py) | `benchmark_runs` | Each attempt has a UUID, status, manifest and optional statistics, resource measures, tracking ID and error details. |
| [0004](../migrations/versions/0004_portfolio.py) | `portfolio_runs`, `published_runs` | A slug identifies a summary. The reader role can select completed summaries through a filtered view. |

The [integration suite](../tests/integration/test_postgres.py) exercises migrations, constraints and rollback on a separate disposable PostgreSQL instance. The [API tests](../apps/tests/test_api.py) connect as the reader and verify that table reads and writes are denied.

## Local services

The [Compose configuration](../compose.yaml) uses one PostgreSQL image and one [non-root application image](../Dockerfile). The database uses a persistent volume. The test profile uses a temporary filesystem and a distinct database name and port.

1. The initializer applies migrations, provisions the reader password and runs the [catalog publisher](../apps/catalog.py). Publication validates the six expected study IDs and adds a seeded synthetic A/A trial in a transaction.
2. [FastAPI](../apps/api.py) connects using the reader login. Readiness requires a populated view. Failed or missing records return 404. Database failures return 503.
3. [Streamlit](../apps/dashboard.py) receives the internal API URL. The experiment planner calls the same calculation as the CLI. Planning requests leave the saved summaries unchanged.

HTTP services bind to loopback and have no user authentication. Keep them local. See the [operations guide](phase-8.md) for launch, diagnosis and release commands.

## Public deployment

The [site builder](../web/build.mjs) extracts selected aggregate fields, checks their arithmetic and writes HTML, CSS and two JavaScript files into `dist/site`. The browser handles the baseline switch and scenario selection. The site has no connection to the local database or API.

The [workflow](../.github/workflows/ci.yml) runs verification on pushes and pull requests. A successful push to main enables the deployment job, which has Pages write and identity-token permissions. Version tags separately exercise the packaged application and save the image archive with its checksum.
