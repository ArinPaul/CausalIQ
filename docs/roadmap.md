# Development roadmap and GitHub issue drafts

Phase 0 was approved. The IDs below are local planning references. Each row is a proposed GitHub issue, grouped by milestone. Use the title, dependency and acceptance test as the issue body when a repository is available. Label by phase and area. Link the closing pull request and validation evidence.

## Phase 1 · Reproducible PostgreSQL foundation

**Locally verified · hosted CI pending.** Deliver a local package that can store, validate and retrieve a tiny synthetic study fixture. Exclude public downloads, statistical estimators, dashboards and ML training.

| ID | Issue title | Depends on | Acceptance test |
| --- | --- | --- | --- |
| CIQ-01 | Initialize Git and typed Python package | Review | A fresh locked install on the Mac imports the package. README includes setup and verification commands. Ruff, mypy and pytest run locally |
| CIQ-02 | Add PostgreSQL Compose service and migrations | 01 | A clean disposable database becomes healthy, migrates to head and passes a rollback and reapply test. Document start, stop and data persistence |
| CIQ-03 | Validate and persist a minimal study fixture | 02 | Typed validation rejects invalid assignment and duplicate IDs. A deterministic fixture survives a SQL round trip. Reimport is idempotent. Failed batches leave no partial rows |
| CIQ-04 | Automate checks and wheel delivery | 01–03 | GitHub Actions runs formatting, lint, typing, unit tests and isolated PostgreSQL integration tests. Build and install the wheel in a clean environment. Retain passing main artifacts |

**Exit review** — show the local commands, database row counts, rollback evidence, test results and CI status. If no remote is connected, distinguish local checks from pending hosted verification. Document dependency decisions and any Mac-specific setup. Stop for review before Phase 2.

### Phase 1 validation record

On macOS arm64 with Python 3.12.15 and PostgreSQL 17, the [local commands](../README.md) passed formatting, linting, strict typing, six unit tests and four integration tests. Migration 0001 passed upgrade, downgrade and reapplication in the disposable database. Rejecting customer three left zero versions and zero rows in the test transaction. Repeated development imports produced one version and four rows, still present after restart. The wheel passed an isolated import with locked runtime dependencies. Hosted execution and main-branch artifact retention remain unverified until a remote is connected.

## Phase 2 · Study contracts and simulation

| ID | Issue title | Depends on | Acceptance test |
| --- | --- | --- | --- |
| CIQ-05 | Define study specifications and run manifests | 04 | Invalid design combinations fail early. Replays reproduce cohort membership and record source, environment and seeds |
| CIQ-06 | Generate randomized campaign scenarios | 05 | Fixed seeds reproduce data. Analytic effects match generator probabilities. Estimators cannot read truth |
| CIQ-07 | Enforce cohort and split boundaries | 05–06 | SQL and Pandas agree on counts. Tests catch post-treatment fields, crossing units and unauthorized evaluation reads |

**Exit review** — reproduce one run from its manifest and demonstrate a blocked leakage attempt.

### Phase 2 validation record

Locally verified with 18 unit and 6 PostgreSQL integration tests, Ruff, strict mypy and a wheel installation. The [default campaign](simulation.md) replayed exactly. The database retained one run with 10,000 units. Tests rejected outcome features, split conflicts, tampered manifests and final reads. The development role received insufficient-privilege errors on both base tables. Hosted CI remains pending.

## Phase 3A · Classical A/B testing and first usable release

Deliver an experiment plan and a reproducible fixed-horizon report. New issues use IDs 22–27 to preserve the original references. Follow dependencies in milestone order.

| ID | Issue title | Depends on | Acceptance test |
| --- | --- | --- | --- |
| CIQ-08 | Design experiments and assess assignment health | 07 | Save hypotheses, primary metric, guardrails, allocation and horizon. Verify sample size, power and minimum detectable effect against reference cases. Flag allocation mismatch, imbalance and missing outcomes |
| CIQ-09 | Validate Hillstrom and freeze the analysis cohort | 07 | Document terms and checksum. Reconcile three arms and two-arm selection. Seal final outcomes |
| CIQ-22 | Implement fixed-horizon inference and A/A checks | 08 | Verify proportion z, Fisher exact, Welch t and Mann–Whitney U tests against fixtures. Check analytical and bootstrap intervals. Report simulated false positives, coverage and power with Monte Carlo uncertainty |
| CIQ-10 | Deliver the CLI experiment report | 09, 22 | One command from staged data produces arm counts, absolute lift, uncertainty, guardrail status and a decision memo. A failed health check blocks recommendations |

**Exit review** — reproduce the report in a clean environment and inspect A/A calibration before advancing. If data access is unresolved, label the synthetic demonstration and leave public validation open.

### Phase 3A validation record

[Locally validated](phase-3a.md) with 23 unit tests, seven integration tests, strict typing, formatting, lint and wheel installation. The public report reproduced from the pinned source. The Phase 2 simulation report used restricted PostgreSQL reads. Calibration met the stated checks. Hosted CI remains pending. Review before Phase 3B.

## Phase 3B · Advanced experimentation

Keep the Phase 3A result as the primary Hillstrom analysis. Compare each extension against a declared baseline using the [evaluation protocol](evaluation.md).

| ID | Issue title | Depends on | Acceptance test |
| --- | --- | --- | --- |
| CIQ-23 | Evaluate CUPED variance reduction | 10 | Reject post-assignment covariates. Compare bias, variance and coverage with unadjusted estimates under weak and strong baseline correlation |
| CIQ-24 | Add Bayesian conversion analysis | 10 | Verify posterior parameters and a symmetric case. Report credible intervals, probability of improvement, expected loss by action and prior sensitivity |
| CIQ-25 | Validate sequential monitoring | 10 | Replay mature synthetic outcomes at planned looks. Compare false positives, power and average sample size with fixed-horizon and naive repeated testing. Reject unscheduled looks |
| CIQ-26 | Correct for multiple hypotheses | 10 | Verify Holm, Bonferroni and Benjamini–Hochberg against reference vectors. Measure family-wise error and false discovery rate on null and mixed families |
| CIQ-27 | Publish an advanced experiment comparison | 23–26 | Reproduce the comparison from saved specifications. Separate simulations from historical evidence, explain disagreements and verify the Phase 7 holdout remains sealed |

**Exit review** — examine calibration, failure cases and sensitivity results. Document when each method is appropriate and retain inconclusive findings. Proceed to Phase 4 after review.

### Phase 3B validation record

[Comparison and interpretation](phase-3b.md). Replayed the full comparison exactly and reproduced the Phase 3A fingerprint. Passed 30 unit and eight integration tests, formatting, lint, strict typing and isolated wheel import locally. Hosted CI remains pending. Simulated monitoring uses local evidence files. Review before Phase 4.

## Phase 4 · Observational identification and matching

| ID | Issue title | Depends on | Acceptance test |
| --- | --- | --- | --- |
| CIQ-11 | Add training simulation, LaLonde adapter and DoWhy graph | 27 | Verify source selection, adjustment set, known truth and omitted-confounder variant |
| CIQ-12 | Compare matching and regression for treated participants | 11 | Report overlap, retained cohort, balance plots and matched-target comparisons. Demonstrate failure under weak support |

**Exit review** — explain which participants the result describes and which biases remain.

### Phase 4 validation record

[Training study](phase-4.md) verified locally with 300 simulation replications, 30 core unit tests, eight integration tests and six study tests. Only 116 of 185 participants were matched. Two balance flags remain. Keep the estimate descriptive. Hosted CI remains pending. Review before Phase 5.

## Phase 5 · Policy changes over time

| ID | Issue title | Depends on | Acceptance test |
| --- | --- | --- | --- |
| CIQ-13 | Build the panel simulator and ingest mpdta | 12 | Confirm county-year uniqueness, treatment timing and state mapping. Recover a manual two-period contrast |
| CIQ-14 | Estimate cohort effects and event-time summaries | 13 | Verify selected cells, report cluster support and show sensitivity to a violated trend assumption |

**Exit review** — distinguish descriptive pre-trends from the identifying assumption and explain aggregation weights.

### Phase 5 validation record

[Policy study](phase-5.md) replayed exactly. Seven post-treatment cells and event zero matched the published example to four decimal places. All 52 local tests passed, including eight panel tests. Historical state support limits inference. Synthetic coverage and placebo results are recorded for 600 panels. Hosted CI remains pending. Review before Phase 6.

## Phase 6 · Double machine learning and benchmarking

| ID | Issue title | Depends on | Acceptance test |
| --- | --- | --- | --- |
| CIQ-15 | Add cross-fitted ATE estimation and baselines | 14 | Verify out-of-fold predictions and score arithmetic. Compare bias and coverage on shared simulation draws |
| CIQ-16 | Track runs in local MLflow | 15 | Reproduce a comparison from stored inputs. Record failed fits, timing, memory and links to PostgreSQL run IDs |

**Exit review** — explain performance against simple baselines under correct and misspecified nuisance models.

### Phase 6 validation record

[Cross-fitted comparison](phase-6.md) ran 700 evaluations on 300 synthetic datasets with zero failed fits. A second attempt reproduced the exact evidence hash with a distinct PostgreSQL and MLflow ID. All 58 local tests passed including tracking outage recovery. Hosted CI remains pending. Review before Phase 7.

## Phase 7 · Uplift and business impact

| ID | Issue title | Depends on | Acceptance test |
| --- | --- | --- | --- |
| CIQ-17 | Compare meta-learners and causal forests | 16 | Report synthetic conditional-effect error, calibration, regret and compute costs. Freeze the challenger on validation data |
| CIQ-18 | Evaluate the targeting policy on held-out customers | 17 | Verify weighting on hand fixtures. Archive the locked decision specification, paired intervals, value curves and break-even assumptions |

**Exit review** — publish a pilot or defer recommendation with uncertainty. Preserve the result if random targeting wins.

### Phase 7 validation record

[Uplift study](phase-7.md) completed on ten synthetic seeds and the frozen Hillstrom split. The T-learner did not reliably beat random contact at the 20% cap. Defer the targeted pilot. Final labels were read once for scoring. Use stored aggregates for Phase 8. All 64 local tests passed. Hosted CI is pending.

## Phase 8 · Local product and portfolio release

| ID | Issue title | Depends on | Acceptance test |
| --- | --- | --- | --- |
| CIQ-19 | Serve read-only FastAPI summaries | 18 | Contract tests cover successful, failed and missing runs. Database permissions prevent writes |
| CIQ-20 | Build the Streamlit and Plotly walkthrough | 19 | Verify Experiment Designer calculations against CLI fixtures. Experiment Analyzer and Experiment Health reconcile with saved runs. Charts show units, uncertainty and diagnostic warnings |
| CIQ-21 | Package and verify a reproducible demo | 20 | Tagged workflow produces a tested image archive and checksums. Verify fresh local startup, synthetic demo, case study and evidence links |

**Exit review** — walk through the business decision, one failed assumption and one reproducible result. Publish only supported claims. Keep the optional Criteo scale study outside the critical path.

### Phase 8 validation record

CIQ-19 through CIQ-21 were implemented locally. The [release walkthrough](phase-8.md) records the 67 passing tests, PostgreSQL permissions, empty-volume startup, live dashboard checks and native image verification. The final targeting recommendation remains defer. No holdout was rescored. A hosted tag run remains pending until a remote is configured and publication approved.

## Phase 9 · Portfolio and GitHub publication

| ID | Issue title | Depends on | Acceptance test |
| --- | --- | --- | --- |
| CIQ-22 | Explain the retail decision | 21 | Link estimates, assumptions and limitations to the study plan and stored evidence |
| CIQ-23 | Polish the decision dashboard | 22 | Verify both comparison intervals and inspect desktop screenshots for clipping |
| CIQ-24 | Prepare GitHub publication | 23 | Review the Git tree and permissions, verify local links, then check the approved remote revision and hosted workflow after push |

[Validation and publication guide](phase-9.md). Local and hosted verification are separate milestones.

## Phase 10 · Public demo and portfolio presentation

| ID | Issue title | Depends on | Acceptance test |
| --- | --- | --- | --- |
| CIQ-25 | Build browser demo | 24 | Reconcile both baselines, campaign contrast and nine scenarios with curated evidence |
| CIQ-26 | Prepare the portfolio presentation | 25 | Complete the five-step walkthrough on phone, tablet and desktop widths |
| CIQ-27 | Deploy GitHub Pages | 26 | Require verification on main, check anonymous HTTPS and link the demo from GitHub |

[Presentation and deployment guide](phase-10.md)
