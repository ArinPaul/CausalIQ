# How the randomized campaign works

## 1. Define the causal question

[CampaignPlan](../src/causaliq/simulation.py) asks how assigning email versus no email changes the probability of conversion within 14 days among all simulated customers. Each customer is independently assigned with probability 0.5. Assume one consistent email treatment, complete follow-up and no interference between customers. The simulator enforces this design by construction. These assumptions require investigation on real data.

The estimand is the population average treatment effect (ATE), E[Y(1) − Y(0)]. A potential outcome is what would happen under a specific assignment. Each customer reveals only the outcome corresponding to their assignment.

## 2. Generate customers and potential outcomes

X is standard normal noise. Z is a binary pre-campaign customer characteristic, equally likely to be 0 or 1. Control conversion probabilities are 10% and 14% respectively. The table shows how email changes those probabilities.

| Scenario | Email probability for Z = 0 | Email probability for Z = 1 | Population ATE |
| --- | ---: | ---: | ---: |
| Null | 10% | 14% | 0 percentage points |
| Constant | 12% | 16% | +2 percentage points |
| Heterogeneous | 8% | 18% | +1 percentage point |

In the heterogeneous case, averaging −2 and +4 gives +1 percentage point, or 10 additional conversions per 1,000 assignments in expectation. The conditional average treatment effect (CATE) differs by group. It describes a probability change within a group. It cannot tell us which individual would convert because of email.

The simulator draws two independent binary outcomes conditional on Z. In the null scenario their probabilities match, even though their individual draws may differ. A random sample's average probability change, its realized potential-outcome difference and its observed arm difference can all differ from the population ATE. Phase 3A will measure sampling uncertainty.

## 3. Separate development data from answers

A salted hash of customer ID determines the split before outcomes are consulted. The 60/20/20 proportions are approximate. Changing the seed changes the simulated records while preserving the split for a given ID. A run fails validation if any split lacks either arm.

The [runner](../src/causaliq/experiment.py) retains truth in an ignored evaluation folder. PostgreSQL stores the observed outcome only. [development_inputs](../src/causaliq/cohort.py) supplies a baseline feature matrix, assignment vector and observed outcome vector for training or validation. Pass those inputs alone to estimators. Fit preprocessing only on training rows.

The local runner owns the database and can read all rows. It reads feature metadata and switches to the restricted role for cohort queries. The view excludes final rows. Estimators receive no database connection, replay seed or truth file through this interface. This prevents accidental leakage. The local owner can still access files, regenerate data or bypass the view. Untrusted model code would require separate process, filesystem and login isolation.

## 4. Reproduce and audit

Use the [README commands](../README.md). Each run records the plan, root seed, ordered spawn streams, split salt, source hashes, environment and observed and truth checksums. Source hashes work before the first Git commit. Replay is strict and requires matching recorded environment and source. Preserve the matching checkout and lockfile. Changing the design or runtime creates a separate run.

For the default seed 42, the local run and replay agreed on every row. The counts below are measured allocation counts. No final outcomes were used to tune a model.

| Split | Control | Email | Total |
| --- | ---: | ---: | ---: |
| Training | 2,988 | 3,038 | 6,026 |
| Validation | 956 | 989 | 1,945 |
| Final | 1,020 | 1,009 | 2,029 |

Run this in the development psql session to check the view without fetching any outcomes.

```sql
BEGIN;
SET LOCAL ROLE causaliq_development;
SELECT run_id, split, assignment, count(*)
FROM development_units
GROUP BY run_id, split, assignment ORDER BY 1, 2, 3;
ROLLBACK;
```

The integration suite also attempts forbidden reads and checks PostgreSQL error code 42501. Tests verify migrations in the isolated database. The migration creates a cluster-wide NOLOGIN role and assumes the project's dedicated Compose PostgreSQL instance.
