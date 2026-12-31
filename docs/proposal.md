# Project proposal

## Product decision

A lifecycle marketing analyst needs to decide whether a campaign causes additional purchases. A manager then needs to decide who should receive the next mailing under a contact limit. An engineer should be able to reproduce both recommendations from the same versioned inputs.

Use the Hillstrom email experiment for this story. Initially compare the men's merchandise email with no email across eligible customers assigned to these two arms. The label describes the creative. Do not filter customers by inferred gender. Fix this comparison before viewing outcomes to avoid selecting the best-looking campaign. Reserve the second creative for a separately declared extension.

| Question | Evidence | Deliverable |
| --- | --- | --- |
| Did assignment change purchases within two weeks? | Randomized difference in conversion rates with a confidence interval | Experiment report with arm counts, absolute lift per 1,000 eligible customers, diagnostics and uncertainty |
| Can we improve a limited mailing? | Frozen policies evaluated on unseen randomized customers | Value curve, paired comparison against equal-budget random targeting and recommendation |
| When do causal methods fail? | Simulated interventions with known truth, external job training and policy studies | Method comparison with overlap, confounding and trend failure examples |
| Can another engineer reproduce the result? | Locked environment, SQL migrations, run identifiers and automated tests | Local demo, run manifest and release artifact |

## Scope and sequencing

1. **First usable release, Phases 1–3A.** Run a fixed-horizon A/B analysis from the command line. Inspect data quality and compare results with hand calculations and simulated truth. Deliver a short decision memo even if lift is inconclusive.
2. **Advanced experimentation, Phase 3B.** Investigate when historical purchase behavior improves precision, how prior beliefs affect decisions, when an experiment can stop early and how to control false discoveries across metrics. Deliver a comparison report alongside the original A/B result.
3. **Methods portfolio, Phases 4–6.** Extend the same study contracts to matching, difference-in-differences and double machine learning. Keep each design's assumptions visible. Demonstrate one case where a method fails despite running successfully.
4. **Decision demo, Phases 7–8.** Return to the campaign. Compare causal forests with simple uplift and response models, then expose saved results through a read-only API and dashboard. End the walkthrough with a limitation and a proposed follow-up experiment.

This scope supports both application tracks. Data science reviewers can inspect identification, estimators and decisions. ML engineering reviewers can reproduce a run, trace a SQL cohort to a model artifact and inspect CI checks. The DevOps work should make the scientific evidence easier to verify.

## Limits and trade-offs

- Offline analysis only. Live assignment, sending email, real-time inference, multi-tenant authentication and managed infrastructure are outside the initial release.
- A single local database and one batch process keep operations small. Introduce heavy dependencies only in their own phase. Record peak memory and wall time before increasing data volume.
- Rare purchases may make ranking noisy. Preserve the primary outcome, publish intervals and recommend another experiment if necessary. A simpler baseline can win.
- Treat public data as historical case studies. Report uncertainty about transfer to current customers and avoid inferring demographics. Use the employment examples to test methods separately from the marketing decision.

## Review status

Phase 1 was approved and has passed local validation. PostgreSQL is the selected database. The proposed campaign comparison and illustrative 20% contact cap remain subject to study design review. No performance improvement or time savings are assumed.
