# Evaluation protocol

## Before estimating

Record the question, target population, treatment versions, unit, outcome scale, time zero, horizon, causal graph, assumptions, primary contrast, exclusions and failure rules. Use consistency and no interference as explicit assumptions throughout. Record plausible violations such as shared households or cross-border spillovers. No diagnostic can establish absence of hidden confounding.

## Comparisons by design

### Phase 3A · Classical A/B testing

Estimate the intention-to-treat effect as the difference in two-week conversion proportions for men's email assignment versus no email. Include non-openers. Require valid randomization and comparable outcome ascertainment. Test the three-arm allocation against equal shares with a chi-square sample ratio check. Flag p < 0.001 for investigation and withhold the recommendation until resolved. Inspect baseline balance and missingness.

Use a fixed horizon, two-sided 5% test, 95% Newcombe interval for the risk difference and absolute change per 1,000. Check against a hand-computed table and Statsmodels. Use SciPy for allocation checks and exact testing on sparse tables. Plan a future sample size for 80% power using an explicitly assumed control rate and minimum worthwhile lift. Report detectable effect at available sample size. Avoid post-hoc observed power and repeated peeking. Treat secondary outcomes as exploratory and use Holm adjustment for any additional confirmatory family.

Before analysis, state the null of equal conversion rates, the two-sided alternative and the smallest practically important difference. Record the allocation, required sample per arm and rounding rule. Define guardrails and action thresholds in advance. Mark unavailable metrics such as unsubscribes as unobserved. Never interpret missing guardrails as evidence of safety.

| Question | Planned analysis | Validation |
| --- | --- | --- |
| Does conversion differ? | Two-proportion z-test with pooled null variance. Use Fisher’s exact test when any expected cell count is below five | Check signs, zero events and unequal arm sizes. Reject empty arms |
| Does mean spend differ? | Welch t-test and an arm-stratified customer bootstrap interval for the mean difference, retaining zero spend | Compare analytical and bootstrap coverage under skew |
| Do spend distributions differ? | Exploratory Mann–Whitney U with tie handling. Report probability of superiority with half credit for ties | Check tied values and distinguish ranking from mean revenue |
| Is the pipeline calibrated? | Simulate identical arms under the null and repeat under a prespecified lift | Compare rejection rates to nominal alpha and planned power with Monte Carlo uncertainty |

Report observed spend separately from projected revenue. For a planning scenario, multiply the estimated spend difference by eligible volume. Compute projected net contribution using an assumed margin and campaign cost. Report ROI as net contribution divided by positive campaign cost, with sensitivity ranges. Keep Phase 7 policy valuation separate.

### Phase 3B · Advanced experimentation

Freeze each analysis before accessing its outcomes. Preserve the fixed-horizon primary result. Do not select a method based on which one produces a favorable decision.

| Extension | Proposed design | Evidence required |
| --- | --- | --- |
| CUPED | Adjust Y by subtracting θ times centered pre-treatment history. Estimate θ from independent simulated pilot data or use pooled regression adjustment with robust inference for historical data. Skip constant covariates | Compare with raw mean differences on identical draws. Report bias, coverage and 1 − adjusted variance / raw variance when defined, including negative reductions |
| Bayesian A/B | Start with independent Beta(1,1) priors. Update each arm with conversions and non-conversions. Repeat with a prespecified alternative prior | Report a 95% credible interval for lift, probability of positive lift and expected forgone conversions per 1,000 for each action. Compute loss from the positive part of the other arm's advantage. Check symmetry and simulation error |
| Sequential monitoring | Use synthetic trials with four fixed cumulative looks at 25%, 50%, 75% and 100% of planned mature units. Allocate two-sided alpha 0.05 equally across looks by Bonferroni. Use exact tests, stop at the first crossing and record the look | Compare with one final test and unadjusted repeated testing on the same simulated paths. Report any-crossing probability under the null, power and mean units analyzed. Label ordinary fixed-horizon intervals invalid for stopped inference |
| Multiple hypotheses | For a prespecified fixed-horizon confirmatory family use Holm at 5% and benchmark Bonferroni. Use Benjamini–Hochberg at 5% for exploratory families under independence or suitable positive dependence | Compare raw and adjusted results. Estimate probability of any false rejection and mean false discovery proportion, counting zero when there are no discoveries |

The initial sequential design monitors one primary endpoint. Combining multiple endpoints with repeated looks requires a separately validated joint error budget. Bayesian summaries inform sensitivity analysis and do not change the primary stopping rule.

### Matching and double machine learning

Sketch common causes X → T, X → Y and T → Y. Document why each adjustment variable precedes assignment. Use DoWhy to check identification against the declared graph. Require conditional exchangeability and overlap. Refutation exercises test sensitivity to particular failures.

- **ATT**, average effect among treated participants. Compare crude earnings gap, regression standardized to treated participants and logistic propensity score matching. Start with 1:1 nearest neighbor without replacement and a caliper of 0.2 pooled standard deviations of logit scores. Fix order and tie handling. Display overlap, retained counts, variance ratios and standardized mean differences before and after. Flag absolute differences above 0.1. If treated units are lost, relabel the target and recompute comparable baselines on the retained population. Use matching-specific variance accounting for estimated scores if validated. Otherwise label matching descriptive and omit inferential intervals. Avoid ordinary row bootstrap for fixed-neighbor matching.
- **ATE**, population average effect. Compare outcome regression standardized over all eligible units, inverse probability weighting and cross-fitted doubly robust estimation. For binary treatment use the orthogonal augmented inverse probability score with separate outcome regressions and propensity predictions. Average held-out scores and use influence-function standard errors under independent sampling. Test against a reference calculation. Avoid interpreting a constant partially linear coefficient as the population ATE under heterogeneous effects.
- Start with five folds stratified by treatment where feasible. Fit imputation, encoding, scaling and nuisance models only on training folds. Tune within those folds. Report propensity tails, effective sample size, fold failures and sensitivity to clipping. Withhold unsupported estimates. Include a hidden-confounder simulation even if balance looks good.

### Difference-in-differences

Compare treated-only before/after change with a two-group, two-period difference-in-differences calculation. For staggered adoption, estimate each cohort and year against never-treated counties using the last untreated period as baseline. Aggregate by treated cohort size and show support by event time. Compare with a two-way fixed effects regression as a diagnostic under heterogeneous effects.

Require parallel untreated trends, stable composition, no anticipation and no spillovers. Plot leads where available, check placebo adoption dates and show the short pre-period limitation. Validate state clustering and count independent treated and control states. Suppress conventional intervals when cluster support is inadequate. Cross-check selected cells against the [did worked example](https://bcallaway11.github.io/did/articles/did-basics.html) under equivalent specifications or hand calculations.

### Heterogeneous effects and policy value

Estimate conditional average treatment effects with a constant-lift baseline, scikit-learn S- and T-learners and an honest EconML causal forest. Include a response-only ranker to test whether predicting purchases suffices. Use identical eligible features and splits. Select models and thresholds on validation data alone. Lock the primary challenger, budget, costs and comparator before scoring the final sample once.

- On simulations measure root mean squared error against true conditional effects (root PEHE), subgroup calibration and regret relative to an oracle at equal budget.
- On randomized data report held-out uplift by score bin, calibration, cumulative incremental gains and area above random targeting (Qini). Document axis units, ties and weighting. Individual counterfactual errors are unobservable.
- Compare no contact, universal contact, random contact, response ranking and uplift ranking. Use the top 20% for the primary equal-budget comparison. Treat universal contact as an unconstrained reference. Predefine deterministic tie breaking independent of outcomes.

For a fixed contact policy π, treatment T, conversion Y and known two-arm assignment probability e = 0.5, estimate incremental purchases per eligible customer versus no contact as

```text
mean[ π(X) × (T × Y / e − (1 − T) × Y / (1 − e)) ]
```

Use π = 0.2 for the expected random policy. Multiply incremental purchases by an assumed contribution per purchase and subtract contact cost times mean contact rate. Scale by 1,000 eligible customers. Show break-even cost and a sensitivity grid. Freeze one base scenario before evaluation. Never count spend and conversion value twice.

Use paired customer bootstrap intervals for the frozen policy difference, rebuilding budget ranks within resamples. Label uncertainty conditional on the fitted models. Recommend a follow-up randomized pilot only if the lower 95% bound for incremental net value beats both zero and equal-budget random contact under the base scenario and diagnostics pass. Otherwise report uncertainty or harm. Offline estimates are projections.

## Verification and evidence

| Layer | Check |
| --- | --- |
| Unit | Hand fixtures for signs, units, null effects, empty arms, constant outcomes, missing data and panel timing |
| Integration | SQL and Python counts reconcile. Reject forbidden columns, overlapping folds, duplicate keys and partial imports. Replay manifests and compare estimates within documented numeric tolerances |
| Statistical | Propose 1,000 repetitions for inexpensive estimators and a timed pilot for forests. Freeze final counts before benchmarking. Report bias, RMSE, empirical 95% coverage, type I error, power, failure rate and Monte Carlo uncertainty where applicable |
| Operational | Record hardware, versions, row counts, cold and warm runtime, peak memory and artifact size. Separate data loading from fitting. Repeat timed runs and report median and range |

For each simulation rate p over R replicates report Monte Carlo standard error sqrt(p(1−p)/R). Investigate null rejection or coverage outside three standard errors of nominal under a well-powered reference design. Predeclare tolerances by scenario before runs. Report failed fits separately and state denominators. Keep stochastic benchmarks outside pull request tests. A method can pass correctness checks and lose to its baseline.

Every published result should identify the run, source revision, split, comparison, effect units, interval, assumptions and limitations. Keep a reproducible results table with links to the manifest and report. No résumé numbers until reproduced.
