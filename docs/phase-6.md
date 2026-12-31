# Double machine learning for a binary treatment

## Reproduce the comparison

Use `make setup` and `make up migrate` from the checkout, then `make dml`. This uses the separate [DML environment](../studies/dml/pyproject.toml). The [protocol](dml-plan.md) specifies the synthetic study. No public records or campaign holdout are used. To verify the first Mac run, use

```sh
make dml ARGS="--replay artifacts/dml/5c738ec3-1762-436e-9212-d90676566569/results.json"
```

On a different checkout generate an initial run, then substitute its path. Replay regenerates the inputs from the saved seed range and matching generator. It requires the same plan, environment and source hashes. It compares the complete JSON evidence including dataset checksums, every estimate, failed fits and summaries. Differences in timing and run IDs are expected. Statistical evidence matched exactly in both local attempts, digest 464f3cd74302a32b7feed565aa50750f9c4533a185ef783a083592c84ec51208.

Use `make dml-ui` to start [local MLflow](http://127.0.0.1:5050). Choose CausalIQ-DML and compare the two attempts using their postgres_run_id tags. Metrics are prefixed by scenario and model. The local SQLite file holds MLflow metadata only. PostgreSQL stores authoritative results. The UI can stop with Ctrl+C. For integration tests, run `docker compose --profile test up -d --wait test-db`, `make dml-check`, then `docker compose stop test-db`.

```sql
SELECT run_id, mlflow_id, status, digest,
       summary->'observed-full'->'summary'->'dml' AS dml
FROM benchmark_runs WHERE study = 'dml' ORDER BY started_at DESC;
```

## Why the estimand changed

Phase 4 compared earnings among retained participants. Here the [simulator](../src/causaliq/observational/data.py) generates a hypothetical population with individual effects 1 + Z. Equal probabilities for Z = 0 and Z = 1 imply an average effect of 1.5. This is a population target across repeated draws, so sampling variation in Z belongs in the uncertainty. The simulator's truth vector never enters a fit.

## How the estimator works

For each held-out person let e be predicted treatment probability and m₁ and m₀ the predicted mean outcomes under treatment and control. T is observed treatment and Y is observed outcome. The [estimator](../src/causaliq/dml/estimation.py) averages this score over all five held-out folds.

```text
score = m₁ − m₀ + T(Y − m₁)/e − (1 − T)(Y − m₀)/(1 − e)
```

The first difference is the regression prediction. The residual terms correct the observed arm's prediction, with larger weights for uncommon assignments. For a treated person with Y = 5, m₁ = 3, m₀ = 2 and e = 0.25 the score is 1 + 2/0.25 = 9. An individual score is noisy and is not a personalized treatment effect.

The treatment and outcome models are nuisance models because they support the target estimate. Neyman orthogonality means small estimation errors near the true nuisance functions cancel to first order in the expected score. Under exchangeability and adequate support the leading bias involves the product of the two errors. Double robustness gives consistency under suitable conditions if either the propensity or both outcome regressions are consistently estimated. Cross-fitting reduces overfitting bias by separating nuisance training and scoring. A held-out perturbation test checks this directly.

The reported DML standard error is the sample standard deviation of the scores divided by the square root of sample size. Its usual interpretation requires independent units, sufficient overlap, appropriate nuisance convergence and negligible clipping bias. Consistency with one correct model does not guarantee nominal interval coverage. The crude Welch interval targets the observed difference and serves as a negative control for causal coverage. No fitted IPW or regression coverage is claimed.

## Interpret the evidence

The full model uses X, Z and X² for each arm and logistic propensity on X and Z. Restricted regression uses only linear X. Restricted propensity uses the training-fold treatment fraction. Boosting uses X and Z with 30 iterations and seven leaves. All comparisons share samples and fold seeds. The [benchmark](../src/causaliq/dml/benchmark.py) stores signed bias, Monte Carlo error, RMSE and sensitivity to probability clipping.

- Correct regression was competitive with DML (RMSE 0.070 versus 0.073). With restricted outcomes and a well-specified propensity, DML reduced absolute bias from 0.356 to 0.021. When both were restricted, bias remained 0.356.
- Boosted DML had RMSE 0.079 versus 0.145 for boosted outcome regression. The 93% and 97% DML coverage rates for full and boosted fits have Monte Carlo standard errors of about 2.6 and 1.7 percentage points. With 100 trials these differences do not establish a winner. A plug-in standard error of zero at a boundary rate does not imply certainty.
- All weak-overlap trials raised flags. Clipping to 1–99% affected 13.55% of predictions on average. Moving to 5–95% changed DML by 0.066 units in absolute value on average. Clipping bounds weights without discarding rows. It can introduce bias.
- Hidden confounding passed the overlap screen but biased DML by +1.677. The model label full means all measured inputs were available. It cannot recover the omitted common cause.

## Tracking and limits

Each attempt writes a separate directory under artifacts/dml. The [runner](../src/causaliq/dml/run.py) saves numeric evidence and PostgreSQL summaries before MLflow logging. Tracking outages are marked tracking_failed, leaving replayable evidence. The tests exercise this path. All 700 evaluations succeeded on both runs. Compute took 11.29 and 11.35 seconds. Peak resident memory through computation was 292.8 and 272.7 MiB, including imports. These measurements exclude later artifact publishing and do not isolate individual estimator memory. No production throughput or real-world earnings effect is implied.
