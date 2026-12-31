# Experiment walkthrough

## Reproduce from the repository root

After `make setup`, run `make hillstrom` once on a fresh checkout. The Mac already has the verified archive. Use `make report` for the public study and `make calibration` for the repeated-sampling benchmark. The console prints the report directory under ignored `artifacts/experiments/`. Each report includes Markdown and JSON with source hashes, cohort digest, assumptions and diagnostics. Run from the checkout because provenance uses the lockfile and [frozen plan](experiment-plan.md).

With the Phase 2 database running, use `make report ARGS="--simulation RUN_ID"` with the directory name containing your simulation manifest. The default Phase 2 run on this Mac is `1dd68325a03e464a2a302070046ea7baf986ea0fcf04ea2183fc48bd89674b6e`.

## Provenance and cohort

Kevin Hillstrom invited educational analysis of the [March 2008 MineThatData challenge](https://blog.minethatdata.com/2008/03/). His CSV endpoint failed TLS validation. Use the [scikit-uplift release](https://github.com/maks-sh/scikit-uplift-data/releases/tag/hillstrom-v1) locally. The compressed file matched the [loader](https://github.com/maks-sh/scikit-uplift/blob/master/sklift/datasets/datasets.py) checksum a68a81291f53a14f4e29002629803ba3. The adapter pins SHA-256 bab6578f60db5d792f1c2372c502f029152a5249cf5ea84390f3b7f885d7234f. Redistribution rights were not established. Keep source data out of Git and CI.

All 64,000 assignments reconciled. Of 21,306 controls and 21,307 men's email assignments, 8,468 were reserved for final evaluation, leaving 34,145 for analysis. The other 21,387 received the women's creative and were excluded from inference. The [adapter](../src/causaliq/experimentation/hillstrom.py) reads assignment first, hashes the archive digest and zero-based position using Phase 2 partitioning and skips excluded rows when loading outcomes. It cannot verify repeat customers without permanent IDs. The original local file remains accessible to its owner.

## Interpretation

The measured conversion difference was 224/17,055 minus 101/17,090, or +0.722 percentage points. The pooled z-test assesses how surprising this difference would be under equal population rates. The Newcombe interval combines Wilson score bounds to express uncertainty on the absolute risk scale. Its lower endpoint, +0.518 points, exceeded the planned +0.30 point threshold. Check unsubscribes in a new pilot before extending a historical finding to current customers.

The equal-allocation check tests assignment counts, independently of outcomes. The largest absolute standardized difference across baseline numeric features and category indicators was 0.0273. These checks can flag problems but cannot prove valid randomization. The 1% control assumption and 80% power target apply to future planning. The observed control rate was 0.591%.

Mean spend includes customers who spent nothing. Welch's test permits unequal variances. The percentile bootstrap resamples customers within each arm. Mann–Whitney measures ordering with ties and answers a different question from mean spend. The margin and message costs are illustrative. No guardrail or realized profit is inferred from spend.

## Validation record

Public report ID `9a51d430d3880010da55c657400c71976d41539950cd521315d284b5ca0634bd` reproduced on two runs. The synthetic report `7bebaa84682fe00231fa67403c7f6eec86554d2be53c355b4882fafd21ea83e1` estimated +0.614 points with 95% interval −0.850 to +2.076. It includes both zero and the true +1 point effect. A non-significant test does not establish no effect.

The [benchmark](../src/causaliq/experimentation/validation.py) draws 1,000 independent binomial tables per scenario using seed 2026, 4,433 customers per arm and 12% control risk. This checks inference at marginal risks. It does not measure subgroup recovery or validate the full ingestion pipeline. Rejection rate is false-positive rate under the null and power under alternatives.

| True lift | Rejection rate | Monte Carlo SE of rejection | 95% coverage | Bias in points |
| --- | ---: | ---: | ---: | ---: |
| Zero | 4.8% | 0.68 points | 95.2% | +0.008 |
| +2 points | 80.9% | 1.24 points | 94.9% | +0.014 |
| +1 point | 28.8% | 1.43 points | 94.0% | −0.034 |

Null rejection, planned power at +2 points and coverage were within three Monte Carlo standard errors of their targets. In 1,000 zero-heavy spend trials with 500 customers per arm, 10% purchasing and exponential positive spend averaging $50, Welch coverage was 95.3% and bootstrap coverage was 94.5% using 399 resamples per trial. See `artifacts/experiments/calibration.json`. Each calibration run replaces that local summary.
