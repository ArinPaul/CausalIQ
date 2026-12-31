# CausalIQ — Causal Inference & Experimentation Platform

**[Open the interactive demo](https://arinpaul.github.io/CausalIQ/)** · [Five-minute walkthrough](docs/phase-10.md)

Choose **Start walkthrough** to explore the A/B test, uplift curves and nine cost scenarios. The public demo runs in your browser using saved aggregate results. No installation or login required.

Should a retailer personalize its next mailing? The [randomized experiment](docs/phase-3a.md) measured a **0.722 percentage point increase** in 14-day conversion. Choosing whom to contact is a separate decision. At a 20% budget, the [frozen targeting policy](docs/phase-7.md) had a modeled advantage of **$5.68 per 1,000 eligible customers** over random selection. The paired 95% interval ran from −$49.11 to +$62.37. **Defer the targeted pilot.**

[Case study](docs/case-study.md) · [Architecture](docs/architecture.md) · [Evaluation protocol](docs/evaluation.md) · [Reproduction guide](docs/phase-8.md)

![Executive overview comparing targeted and random mailing policies with paired 95% intervals](docs/assets/overview.png)

## Run the full platform locally

Start Docker Desktop and run this from the repository root with Make, OpenSSL and Python 3 available.

```sh
make launch
```

Open the [dashboard](http://127.0.0.1:18501) or [FastAPI docs](http://127.0.0.1:18000/docs). Start with the Executive Overview, inspect the A/B Testing Lab and try the Experiment Designer. The [Phase 8 walkthrough](docs/phase-8.md) includes a case study, synthetic reproduction, validation commands and image packaging.

The launch builds one local image, generates missing passwords in ignored `.env`, migrates PostgreSQL, loads six curated summaries and generates one synthetic A/A study. No raw downloads or model training are required. Use `make down` to stop the services while keeping the database.

## How it works

```mermaid
flowchart LR
  A[Randomized experiments] --> B[Python study runners]
  C[Observational and synthetic studies] --> B
  B --> D[Estimates and diagnostics]
  B --> E[Local MLflow tracking]
  D --> F[(PostgreSQL)]
  F --> G[Read-only FastAPI]
  G --> H[Streamlit and Plotly]
```

Training and evaluation run outside HTTP requests. The dashboard consumes six curated study summaries and one seeded synthetic trial. The API login can only read completed summaries from the project tables. Raw records, trained models and database credentials stay local.

| Area | Review the analysis |
| --- | --- |
| Experimentation | [Power, conversion and health checks](docs/phase-3a.md) · [CUPED, Bayesian decisions, stopping and multiplicity](docs/phase-3b.md) |
| Observational inference | [Matching and residual imbalance](docs/phase-4.md) · [Difference-in-differences and placebo tests](docs/phase-5.md) |
| Causal ML | [Cross-fitted double ML](docs/phase-6.md) · [Causal forests and policy evaluation](docs/phase-7.md) |

## Reproduce and contribute

Use the [development guide](docs/development.md) for study commands, disposable PostgreSQL tests, Ruff, mypy and wheel validation. The [GitHub Actions workflow](.github/workflows/ci.yml) runs checks on pushes and pull requests. Version tags also exercise the Docker demo and package its image with a checksum.

## Review guide

| Document | What to review |
| --- | --- |
| [Project proposal](docs/proposal.md) | User decisions, scope, portfolio evidence and milestones |
| [Architecture](docs/architecture.md) | PostgreSQL schema, execution flow, repository layout and delivery |
| [Dataset strategy](docs/datasets.md) | Public sources, simulations, access and leakage controls |
| [Evaluation protocol](docs/evaluation.md) | Estimands, comparisons, uncertainty and business decisions |
| [Roadmap and draft GitHub issues](docs/roadmap.md) | Dependencies, scope and acceptance criteria |
| [Contributor instructions](AGENTS.md) | Engineering and scientific standards |
