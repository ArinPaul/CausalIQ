# CausalIQ — Causal Inference & Experimentation Platform

[![GitHub Actions](https://github.com/ArinPaul/CausalIQ/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/ArinPaul/CausalIQ/actions/workflows/ci.yml)

**[Launch the live demo](https://arinpaul.github.io/CausalIQ/)** · [Read the case study](#from-experiment-to-targeting-policy) · [Run locally](#quick-start) · [Explore the API](#local-api) · [Reproduce the research](#reproducing-the-studies)

CausalIQ is a Python platform for designing experiments, estimating treatment effects and evaluating decisions under a budget. It combines randomized experiments, observational studies and simulations with known causal effects. The central case study follows a retailer from an A/B test to a decision about whom to email.

**Email increased conversion. Should the retailer pay for personalized targeting?** The experiment found an average increase of 0.722 percentage points. With a budget to contact one in five customers, the targeting model's estimated advantage over random selection was only $5.68 per 1,000 eligible customers. Its paired 95% interval ranged from −$49.11 to +$62.37. The recommendation was to **defer personalized targeting** pending a fresh experiment.

![Local CausalIQ dashboard showing the estimated advantage and paired confidence intervals for two targeting strategies](docs/assets/overview.png)

## Explore the live demo

Choose **Start walkthrough** for a five-minute guided tour, or open a section directly. The demo runs in a browser without a login, installation or running database. It uses saved aggregate results from the research pipelines.

| View | What to try |
| --- | --- |
| [A/B test](https://arinpaul.github.io/CausalIQ/#experiment) | Compare purchases and conversion rates by assignment. Check how many customers a future test would need. |
| [Uplift curves](https://arinpaul.github.io/CausalIQ/#uplift) | Find the 20% contact cap and compare the learned rankings with random selection. |
| [Business impact](https://arinpaul.github.io/CausalIQ/#value) | Change the assumed margin and email cost across nine scenarios. See why cost cancels at equal reach. |
| [Causal methods](https://arinpaul.github.io/CausalIQ/#methods) | Explore residual imbalance, pre-treatment trends and hidden confounding. |
| [Decision](https://arinpaul.github.io/CausalIQ/#decision) | Switch between **Vs random** and **Vs no email**. Each comparison has its own uncertainty interval. |

The [full local application](#quick-start) adds a sample-size calculator, detailed experiment health checks, a study registry, a synthetic A/A trial and a FastAPI service. Model fitting and simulation run through separate command-line jobs.

## Quick start

Install Git, Docker with Compose v2, Make, OpenSSL and Python 3. Start Docker, then run the following commands in a terminal.

```sh
git clone https://github.com/ArinPaul/CausalIQ.git
cd CausalIQ
make launch
```

The first launch downloads dependencies and builds the application image. The startup process generates missing passwords in an ignored `.env`, migrates PostgreSQL, loads six study summaries and generates a seeded synthetic trial. It also checks the HTTP endpoints and exercises seven dashboard sections. You can explore the application without downloading source datasets or training models.

| Service | Local address | Purpose |
| --- | --- | --- |
| Streamlit | [127.0.0.1:18501](http://127.0.0.1:18501) | Explore results, plan an experiment and inspect diagnostic warnings |
| FastAPI | [127.0.0.1:18000/docs](http://127.0.0.1:18000/docs) | Inspect request schemas and try API calls |
| PostgreSQL 17 | `127.0.0.1:55432` | Persist study records and published summaries |
| Disposable PostgreSQL | `127.0.0.1:55433` | Run integration tests under the separate test profile |

Run `make down` to stop the services. The development database volume persists. Keep its original `.env` credentials. For port conflicts, use `API_PORT=18001 DASHBOARD_PORT=18502 make launch` and adjust the browser URLs.

## From experiment to targeting policy

### 1. Estimate the average effect

The [Hillstrom email experiment](portfolio/campaign.json) assigned 64,000 customers to one of three groups. The prespecified comparison uses men's merchandise email and no email. It excludes the other creative and keeps non-openers in their assigned groups. The outcome is a purchase within 14 days.

Of the 42,613 customers in the two relevant groups, 34,145 contributed to development and 8,468 were reserved for final policy evaluation.

| Development assignment | Customers | Purchases | Conversion |
| --- | ---: | ---: | ---: |
| No email | 17,090 | 101 | 0.591% |
| Men's merchandise email | 17,055 | 224 | 1.313% |

The intention-to-treat estimate is the difference in these conversion rates. It equals **+0.722 percentage points**, with a 95% Newcombe confidence interval of **+0.518 to +0.932 points**. That corresponds to roughly seven additional purchases per 1,000 assignments in the development population.

This interpretation assumes valid random assignment, comparable follow-up, independent customers and no spillovers. Assignment counts and baseline balance help flag problems. They cannot establish those assumptions. Unsubscribe data was unavailable, so the study cannot establish the overall safety of a rollout.

[Analysis plan](configs/protocols/experiment-plan.json) · [Aggregate results](portfolio/campaign.json) · [Inference code](src/causaliq/experimentation/inference.py)

### 2. Estimate who benefits

A customer likely to buy after an email may also buy without one. A response model ranks customers by purchase probability under email. An uplift model estimates how much sending the email changes that probability.

For baseline features $X$, the conditional average treatment effect is

$$
\tau(x) = \mathbb{E}[Y(1)-Y(0) \mid X=x].
$$

Only one potential outcome is observed for each customer. Synthetic data lets the platform measure error against a known conditional effect. On the historical experiment, the evaluation instead estimates the value of a targeting policy using randomized assignments.

| Stage | Customers | Role |
| --- | ---: | --- |
| Training | 25,680 | Fit preprocessing and models using pre-campaign features |
| Validation | 8,465 | Compare S-learner, T-learner and causal forest at the fixed 20% budget |
| Final evaluation | 8,468 | Score the frozen T-learner once against the prespecified baseline |

The T-learner fits separate models for email and control and subtracts the predicted probabilities. It won the historical validation comparison. The causal forest performed best on the separate synthetic benchmark, where root PEHE was 0.0369 probability units versus 0.0625 for a constant-effect baseline. Those results answer different questions.

![Uplift and response curves showing incremental purchases per 1,000 eligible customers, a random-selection baseline and the 20% budget](docs/assets/uplift.png)

The Qini coefficient measures signed area relative to the random-selection diagonal. The T-learner's Qini was −0.745 across budgets despite a small positive point estimate at the selected cap. Using the final curve to choose another budget would require a new evaluation sample.

[Frozen targeting plan](configs/protocols/uplift-plan.json) · [Model implementations](src/causaliq/uplift/models.py) · [Study results](portfolio/targeting.json)

### 3. Translate the estimate into a business decision

At the fixed cap, the policy selected 1,693 of 8,468 eligible customers. The evaluator uses the known 50% assignment probability within the two-arm experiment to estimate incremental purchases. Every figure below uses the same denominator of 1,000 eligible customers.

| Comparison | Modeled contribution | 95% bootstrap interval |
| --- | ---: | ---: |
| Random contact vs no email | $31.56 | $3.23 to $61.78 |
| Uplift targeting vs no email | $37.24 | −$19.44 to $103.37 |
| **Uplift targeting vs random contact** | **$5.68** | **−$49.11 to $62.37** |

The base scenario assumes **$40 in contribution per incremental purchase** and **$0.05 per email**. At equal reach, the policies incur the same contact cost. The difference measures the value of choosing recipients. Implementation costs, fatigue and unsubscribe harm remain unmeasured.

The paired comparison resamples the same customers for both policies 2,000 times and rebuilds the cap in each resample. Only 64 purchases occurred in the holdout. The interval allows substantial losses and gains and excludes uncertainty from retraining or a shift in the customer population.

[Policy evaluator](src/causaliq/uplift/policy.py) · [Saved estimates and scenarios](portfolio/targeting.json)

### 4. Size the next experiment

**Would an extra $20 per 1,000 eligible customers justify personalization?** Treat that as an illustrative target until the retailer confirms its incremental costs. At $40 per purchase, it means one extra purchase per 2,000 customers, a **0.05 percentage point** lift.

**Use one randomized email trial to evaluate both policies.** Freeze the model and rank fresh customers before assignment. Within the top fifth and the remaining four fifths, randomize exactly half to email and half to no email. Measure 14-day purchases for everyone. Both candidate policies still contact 20% when deployed.

Why does this help? Random selection sends 4% of all customers an email in the top fifth and 16% in the remainder, in expectation. Targeting moves those 16 percentage points of contact into the top fifth. The policy advantage is therefore **0.16 × (email lift in the top fifth − email lift in the remainder)**. Estimating both lifts from one trial avoids comparing two large groups whose treatment mostly agrees.

| Simulated design | Enrolled | Emails sent | False positive rate | Power at $20 |
| --- | ---: | ---: | ---: | ---: |
| Assign customers to policies, 20% email within each arm | 948,000 | 189,600 | 4.94% | 80.09% |
| Shared trial, 50% email | 193,000 | 96,500 | 4.94% | 77.52% |
| **Shared trial, 50% email** | **210,000** | **105,000** | **5.06%** | **80.65%** |
| Shared trial, 20% email | 410,000 | 82,000 | 5.02% | 81.14% |

**Decision.** If enrollment is scarce and 50% contact is acceptable, plan around 210,000 customers under the base assumptions. If 20% is a hard contact cap, the 410,000-person option uses fewer emails. Confirm the score groups’ baseline rates using independent pilot data before locking enrollment. Prespecify an unsubscribe guardrail and analyze once after follow-up. Both designs test against zero. Demonstrating a gain **above** $20 requires a different design.

<details>
<summary>Simulation assumptions, sensitivity and reproduction</summary>

Run `make policy-trial` after `make setup`. The [simulator](src/causaliq/policy_trial.py) uses only [development counts](portfolio/campaign.json), with 200,000 independent synthetic trials per scenario under each hypothesis, seed 20261 and a two-sided 5% test. Monte Carlo standard error near 80% power is about 0.09 percentage points. The historical holdout stays closed.

- **Base case.** Both score groups have untreated risk 101/17,090 (0.591%). Overall emailed risk is 224/17,055 (1.313%). The alternative raises the top group's emailed risk by 0.25 percentage points relative to that average and lowers the remainder's by 0.0625 points. The null gives equal treatment effects. Neither scenario assumes the historical model will deliver the target.
- **Analysis.** Simulate independent binomial purchase counts conditional on fixed score groups. The shared trial uses a Wald test of the weighted lift difference with four cell-specific variances. With exact 50/50 allocation this estimate equals the paired [inverse-probability contrast](src/causaliq/uplift/policy.py) at fixed ranks. The historical analysis used a bootstrap. The [direct benchmark](src/causaliq/policy_power.py) uses a pooled two-proportion test. Shared sample sizes round up to 10,000 customers.
- **Sensitivity.** Holding both overall rates and the policy gain fixed, changing the top fifth's untreated risk from 0.466% to 0.891% moves power at 193,000 from 81.2% to 69.1%. In the higher-risk case, 210,000 yields 72.7% and 260,000 yields 81.5%. Estimates assume complete follow-up, independent customers, no spillovers and no change in email effects with campaign reach.

[Simulation tests](tests/unit/test_policy_trial.py) · [Direct sizing tests](tests/unit/test_policy_power.py) · Reproduce the direct design with `make policy-power`.

</details>

## Other experiments and causal studies

Each study defines its own population, treatment, comparison and identifying assumptions. The results below illustrate when a method helps and where its assumptions can fail.

| Study | Design and methods | Finding |
| --- | --- | --- |
| [Advanced experimentation](portfolio/advanced.json) | CUPED, Bayesian conversion models, fixed versus sequential monitoring, Holm and Benjamini–Hochberg corrections | In simulations with ten independent null metrics, unadjusted tests produced at least one false positive in 41.8% of trials. Holm reduced that rate to 3.8%. |
| [Job training and earnings](portfolio/training.json) | LaLonde observational data, causal graph, propensity score matching, regression and balance diagnostics | Only 116 of 185 trainees were matched. Marital status and lack of a degree remained imbalanced, limiting causal interpretation. |
| [Minimum wage and employment](portfolio/policy.json) | Staggered difference-in-differences across 500 counties, event-time estimates, placebo comparisons and state-level clustering | A negative placebo raised doubts about parallel trends. There were too few treated states per cohort to report reliable historical intervals. |
| [Double machine learning](portfolio/dml.json) | Cross-fitted estimation, outcome regression, inverse probability weighting and sensitivity to overlap | In simulation, hidden confounding biased DML by +1.677 outcome units even though overlap checks passed. |
| [Synthetic campaigns](src/causaliq/simulation.py) | Null, constant and heterogeneous effects with separate potential outcomes | Known truth supports recovery tests and calibration checks while keeping simulation truth out of estimator inputs. |

## Data sources and assumptions

| Source | Study design | Main limitation |
| --- | --- | --- |
| [Hillstrom email experiment](https://github.com/maks-sh/scikit-uplift/blob/master/sklift/datasets/descr/hillstrom.rst) | Customer-level randomized assignment with two-week follow-up | The historical population may differ from current customers. Unsubscribes are unavailable. |
| [LaLonde via MatchIt](https://kosukeimai.github.io/MatchIt/reference/lalonde.html) | Job trainees compared with external PSID controls | An effect among matched trainees requires conditional exchangeability and overlap. |
| [Callaway and Sant’Anna county panel](https://bcallaway11.github.io/did/reference/mpdta.html) | Five years of county outcomes with staggered treatment | Interpretation depends on parallel untreated trends and no anticipation. |
| [Generated campaigns](src/causaliq/simulation.py) | Known potential outcomes with fixed seeds | Recovery on simulated data only validates the scenarios tested. |

The [study protocols](configs/protocols/) record comparisons, assumptions and decision rules. The original SHA-256 in each JSON file identifies the source protocol. Runners fingerprint the JSON and current code for new analyses. Exact replay of historical runs requires the matching earlier checkout and environment.

## System architecture

```mermaid
flowchart LR
  A[Public datasets and simulations] --> B[Python study runners]
  B --> C[Diagnostics and evaluation]
  B --> D[Local MLflow tracking]
  C --> E[Curated aggregate results]
  E --> F[(PostgreSQL)]
  F --> G[Read-only FastAPI]
  G --> H[Streamlit and Plotly]
  E --> I[Static site build]
  I --> J[GitHub Pages]
```

The two interfaces use the same curated results. The browser demo ships selected aggregate fields in static files. The local dashboard requests study summaries from FastAPI. A restricted PostgreSQL login can read completed summaries through a filtered view. The dashboard receives no database credentials.

| Layer | Technologies | Responsibility |
| --- | --- | --- |
| Data and persistence | Python, Pandas, SQL, PostgreSQL, SQLAlchemy, Alembic | Validate inputs, assign partitions, run migrations and store study records |
| Statistical inference | SciPy, Statsmodels, DoWhy | Estimate effects, quantify uncertainty and document identifying assumptions |
| Machine learning | Scikit-learn, EconML, MLflow | Fit nuisance models and treatment-effect estimators, benchmark policies and track DML runs |
| Local application | FastAPI, Streamlit, Plotly, Docker Compose | Serve results, calculate power and visualize comparisons |
| Public demo and delivery | HTML, CSS, JavaScript, GitHub Actions, GitHub Pages | Validate aggregate calculations, publish the browser demo and package tagged builds |

[Compose services](compose.yaml) · [Database migrations](migrations/versions/) · [Application contract](apps/catalog.py)

## Local API

The API is available after `make launch`. It is unauthenticated and intended for loopback access. The public GitHub Pages site does not expose these endpoints.

| Request | Response |
| --- | --- |
| `GET /health` | Readiness of the published study registry |
| `GET /v1/runs` | Study IDs, titles, evidence types, digests and warnings |
| `GET /v1/runs/{slug}` | One published study with its metrics |
| `GET /v1/design` | Required sample size per arm and minimum detectable absolute lift |

```sh
curl -fsS http://127.0.0.1:18000/health
curl -fsS http://127.0.0.1:18000/v1/runs/campaign
curl -fsS 'http://127.0.0.1:18000/v1/design?baseline=0.01&lift=0.003&available=17055'
```

The planner accepts probabilities and the available sample size **per arm**. With 1% baseline conversion and a target of +0.30 percentage points, it requires 19,744 customers per arm at 80% power and a two-sided 5% significance level. With 17,055 per arm, the detectable lift is about 0.324 percentage points.

Missing and failed studies return HTTP 404. Invalid planning inputs return 422. Database unavailability returns 503. See the [route definitions](apps/api.py) and [API tests](apps/tests/test_api.py).

## Reproducing the studies

The full application can display saved results on a fresh checkout. Recomputing studies requires Python 3.12, uv 0.14.0 and the relevant input files. Run commands from the repository root. Each study environment has a lockfile.

### Start with synthetic data

After `make launch` has created the local credentials and database, run a synthetic pipeline without public data downloads.

```sh
make setup
make demo
make simulate ARGS="--scenario constant --size 10000 --seed 7"
```

Use the manifest path printed by the simulator to replay the run.

```sh
make replay MANIFEST="artifacts/simulations/<run-id>/manifest.json"
```

### Run a specific analysis

| Analysis | Commands | Inputs |
| --- | --- | --- |
| Fixed-horizon experiment | `make hillstrom`, then `make report` | Hillstrom archive |
| A/A calibration | `make calibration` | Generated trials |
| Advanced experimentation | `make advanced` | Hillstrom archive and simulations |
| Matching | `make lalonde`, then `make training` | LaLonde data and simulations |
| Difference-in-differences | `make policy-data`, then `make policy` | County panel and state crosswalk |
| Double ML | `make dml`, then `make dml-ui` | Synthetic data, PostgreSQL and [local MLflow](http://127.0.0.1:5050) |
| Uplift | `make uplift-check` | Synthetic test fixtures |

**The historical targeting holdout has already been evaluated.** Inspect the [saved policy evidence](portfolio/targeting.json) on a new checkout. Use `make uplift-report` only when the original local artifacts are present. A repeat analysis of the same historical sample provides no new independent evidence.

For startup issues, run `docker compose --profile app ps` and `docker compose --profile app logs api dashboard`. Changing the password in `.env` alone does not update credentials stored in an existing database volume. Use `make release` to build and verify the native Docker image archive.

## Testing and delivery

Run the following after local setup. Integration tests use a disposable PostgreSQL database on port 55433. The development volume stays separate.

```sh
make check training-check policy-check uplift-check wheel
docker compose --profile test up -d --wait test-db
make integration dml-check app-check
docker compose --profile test stop test-db
```

The [verified demo deployment](https://github.com/ArinPaul/CausalIQ/actions/runs/52926965443) passed **68 tests** across the core package, database, four isolated study suites and application. Checks include Ruff formatting and linting, strict mypy, migration round trips, leakage controls, read-only permissions, estimator behavior and dashboard rendering.

- **Pushes and pull requests** run the [verification workflow](.github/workflows/ci.yml) with disposable PostgreSQL.
- **Successful pushes to main** retain the wheel and deploy the browser demo to GitHub Pages.
- **Version tags beginning with v** run the Docker walkthrough and produce a compressed Linux image and SHA-256 checksum. See the [v0.1.0 packaging run](https://github.com/ArinPaul/CausalIQ/actions/runs/52922452903).

For offline exploration, run `make site` with Node.js 22 or later and open `dist/site/index.html`. The build validates the conversion contrast, equal-budget comparison, policy curve endpoints and cost scenarios.

## Repository map

| Path | Contents |
| --- | --- |
| [src/causaliq/](src/causaliq/) | Simulation, experiment analysis, observational methods, panel estimation, DML, uplift and storage |
| [studies/](studies/) | Locked research environments and method-specific tests |
| [apps/](apps/) | FastAPI, Streamlit, summary publication, smoke checks and application tests |
| [portfolio/](portfolio/) | Six aggregate study snapshots and source digests |
| [web/](web/) | Public demo, browser interactions and build checks |
| [migrations/](migrations/) | Versioned PostgreSQL schema and permissions |
| [tests/](tests/) | Core unit and integration tests |
| [configs/](configs/) | Experiment settings and versioned study protocols |
| [docs/assets/](docs/assets/) | Dashboard screenshots |

Raw datasets, fitted models, local credentials and generated run directories stay outside version control. Original file paths in aggregate summaries identify research artifacts on the machine that produced them. Use the linked study guides for input provenance, limitations and replay instructions.
