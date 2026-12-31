# Should the retailer personalize a limited mailing?

**Defer the targeting pilot.** At a 20% cap, estimated incremental contribution over random selection was $5.68 per 1,000 eligible customers. The paired 95% interval spans −$49.11 to +$62.37. With only 64 purchases in the final sample, a meaningful loss and a meaningful gain are both plausible. The earlier average effect addresses a separate question about sending the campaign.

## Review the evidence

From this checkout run `make uplift-report` to render the report and chart from aggregate files. The report checksum reproduced without reading final labels. Run `make uplift-check` for generated fixtures. The [protocol](uplift-plan.md) and [study runner](../src/causaliq/uplift/study.py) define the sequence. The existing final sample has been consumed. Do not tune on its results or select a new winner from it.

On a fresh checkout use `make hillstrom` if necessary and then `make uplift-prepare`. Review development.json and seal.json in artifacts/uplift. The preparation process trains once and freezes row-aligned predictions. For the first evaluation on a fresh study use `make uplift-score SEAL=HASH` with the printed hash and then `make uplift-report`. Reproducing this historical split elsewhere does not provide new independent evidence. The Mac seal is af41f5a9b35737cc79bfae938243c1b037115db6589c9c22353da32372a5bf12. The local marker prevents accidental repeat scoring, while an administrator still controls the files. Keep scores and raw inputs private.

## Estimating heterogeneous effects

The conditional average treatment effect is E[Y(1) − Y(0) | X = x]. Two customers can have the same purchase probability under email but different baseline purchase probabilities. The customer who was likely to buy anyway may contribute little additional value.

The [models](../src/causaliq/uplift/models.py) share a training-only encoder. The S-learner fits one model including assignment and subtracts its two predictions. The T-learner fits separate arm models and subtracts control from email response. Its treated model also supplies the response ranking. EconML's honest causal forest separates tree partitioning from leaf estimation. The constant benchmark predicts the training arm difference for everyone. A deterministic hash breaks ties.

On ten independent nonlinear synthetic samples, the forest had the smallest root PEHE (0.0369 probability units versus 0.0625 for constant lift). Root PEHE here measures error against the known conditional risk difference. Regret compares the selected customers’ true total effect with an oracle using the same budget. The forest missed 2.67 purchases per 1,000 versus 22.57 for constant lift. A constant model can appear well calibrated in random tie groups while offering no useful ranking.

The median single-worker fit and prediction times on 6,000 training and 3,000 test rows were 0.191 seconds for S, 0.191 for T and 0.121 for the forest. On the historical split they took 1.42, 1.42 and 1.01 seconds respectively, excluding shared encoding. The frozen score archive is 203,996 bytes. These local measurements are specific to this setup.

## Selecting and scoring the policy

Only 25,680 customers entered fitting. On 8,465 validation customers the S, T and forest policies gained an estimated 0.945, 1.890 and 1.654 purchases per 1,000 respectively. The T-learner won by the equivalent of one additional net observed purchase versus the forest before inverse weighting. Validation is noisy. No retraining followed selection.

The [policy evaluator](../src/causaliq/uplift/policy.py) uses the known 50% conditional randomization probability. A selected treated conversion contributes +2, a selected control conversion contributes −2, and other observations contribute zero. Divide the sum by all eligible customers, then scale by 1,000. Expected random selection gets the universal gain times the actual contact fraction, 1,693 / 8,468. Cost cancels in the equal-budget comparison. The base scenario assumes $40 contribution per incremental purchase and $0.05 per email. Actual margins, delivery costs, fatigue and unsubscribes are unknown.

The 2,000 paired resamples preserve the dependence among policies and rebuild the cap. They do not measure uncertainty from retraining, model selection or shifts to a future population. The higher response-ranking point estimate is exploratory. Its net advantage over random contact also spans zero (−$13.21 to +$105.83 per 1,000). No post-hoc change to the challenger, cap or primary endpoint is justified.

## Reading the curves

The cumulative gain curve summarizes incremental conversions at each budget. AUUC integrates the curve across all contact fractions. Qini subtracts the random diagonal area. The T-learner's Qini of −0.745 is compatible with a small positive advantage at exactly 20% because other budgets contribute to the area. The top quintile predicted 1.821 percentage points of lift versus 0.590 estimated from assignment. The bottom quintile estimated 1.299 points despite a negative prediction. These estimates are noisy and exploratory. Quintiles use near-equal counts, so the first bin has one more customer than the strict contact cap.
