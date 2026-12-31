# Phase 8 · Local product walkthrough

Run `make launch` from the checkout with Docker Desktop, Compose v2, Make, OpenSSL and Python 3. The first build downloads dependencies. Open the [dashboard](http://127.0.0.1:18501) and [API explorer](http://127.0.0.1:18000/docs). The demo uses only aggregate evidence and a small generated trial.

## A three-minute case study

1. **Executive Overview.** A retailer can email one in five eligible customers. Should it rank customers by predicted incremental purchases? The frozen T-learner selected 1,693 of 8,468 customers. Its modeled gain over random selection was $5.68 per 1,000 eligible customers under assumed $40 margin and $0.05 contact cost. The paired 95% interval extends from −$49.11 to +$62.37. Defer the targeted pilot. The chart defaults to random targeting. Select No email to compare each policy with sending nothing. Use the paired contrast above it for the actual decision. [Evidence](../portfolio/targeting.json) · [Evaluation design](phase-7.md)
2. **A/B Testing Lab.** The separate development cohort had 224 purchases among 17,055 assigned men's email and 101 among 17,090 controls within 14 days. The difference was +0.722 percentage points with a 95% interval of +0.518 to +0.932. The average effect does not identify who benefits most. Unsubscribes were unavailable. The monitoring example uses simulations and illustrates why peeking can inflate false positives. [Experiment](phase-3a.md) · [Monitoring](phase-3b.md)
3. **Experiment Designer.** At 1% control conversion, a +0.30 percentage point target requires 19,744 per arm at 80% power and two-sided 5% significance. Try the [same request](http://127.0.0.1:18000/v1/design?baseline=0.01&lift=0.003&available=17055). The API takes probabilities. The interface converts percent and percentage points at the boundary. [CLI reference](../portfolio/campaign.json)
4. **Causal Inference Lab.** In the [matching study](phase-4.md), marital status and lack of a degree remained imbalanced after matching. The balance criterion failed. This weakens a causal interpretation of the earnings gap. Compare the [policy placebo](phase-5.md) and switch Double ML from observed-full to hidden-full to examine [unmeasured confounding](phase-6.md).
5. **Uplift Explorer and Business Impact.** Examine the ranking curves and vary assumed margin. At equal reach, contact costs cancel in the policy difference. A curve at another budget is exploratory. The saved paired interval only describes the original scenario. No business gain was realized or measured. Use fresh data for any new targeting rule.
6. **Experiment Registry.** Select Synthetic A/A check. Each startup regenerates the null trial with seed 802 and uses development rows only. The control and email arms have 104/768 and 88/834 conversions. The observed difference is −2.990 percentage points and its 95% interval includes zero. A single draw cannot establish calibration. [Live result](http://127.0.0.1:18000/v1/runs/demo) · [Generator](../apps/catalog.py)

## Evidence boundary

The [exporter](../apps/curate.py) projects six prior JSON results into [aggregate snapshots](../portfolio/). The source digest identifies the original result file. The demo digest covers its development CSV. Original artifact paths are local provenance references. A fresh checkout can serve the snapshots without those files. Only maintainers with the original outputs need to run `.venv/bin/python -m apps.curate`. Review any schema changes for disclosure before including an export. Never rescore the historical holdout for this demo.

The [migration](../migrations/versions/0004_portfolio.py) creates a read-only view for completed studies. The [API](../apps/api.py) serves metadata at `GET /v1/runs` and evidence at `GET /v1/runs/{slug}`. Failed and missing runs are hidden. Database failures return 503. Readiness at `/health` requires a populated view. The dashboard has no database password. Keep the unauthenticated HTTP services local.

## Validate and package

```sh
make setup check training-check policy-check uplift-check wheel
docker compose --profile test up -d --wait test-db
make integration dml-check app-check
docker compose --profile test stop test-db
make release
```

Use the [development guide](development.md) setup instructions first on a new checkout. The test database uses tmpfs and loopback port 55433. Application tests use a real reader login, compare the API against saved summaries, check permissions and render all pages. The release target rebuilds the native image, runs migrations, checks the endpoints and exercises the packaged dashboard against the live API before exporting the image. To use an archive with its matching checkout and architecture, place both files in dist and run

```sh
(cd dist && shasum -a 256 -c SHA256SUMS)
docker load -i dist/causaliq.tar.gz
make platform
```

PostgreSQL uses a separate official image. The archive excludes database volumes, raw datasets and fitted models. The [workflow](../.github/workflows/ci.yml) gates packaging on a successful verify job for pushed v-prefixed tags and retains the Linux image and checksum as workflow artifacts. Checksum validation detects file changes. Base image tags can move between builds.

Use `docker compose --profile app ps` and `docker compose --profile app logs api dashboard` for diagnostics. If ports conflict, run `API_PORT=18001 DASHBOARD_PORT=18502 make launch` and adjust the URLs. Keep the generated .env with the database volume. Replacing the owner password in .env alone will not update the initialized database. Use `make down` to stop all services while preserving the volume.

## Local validation record

The Mac run passed 67 tests across the locked environments, including three application tests. Formatting, lint, strict type checks and wheel import passed. A separate Compose project started with an empty PostgreSQL volume. The local release subsequently passed the seven-page walkthrough, gzip integrity test and SHA-256 verification. Hosted CI and Linux packaging remain unverified. The test client emits a Starlette deprecation warning about its HTTP transport.
