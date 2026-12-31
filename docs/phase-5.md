# Difference-in-differences walkthrough

## Reproduce the study

Read the [prespecified analysis](policy-plan.md). From the checkout use `make policy-data` once if the source files are missing, then `make policy-check` and `make policy`. The [dedicated lockfile](../studies/policy/uv.lock) adds an R file reader and plotting dependencies without requiring R or changing the experiment environment. The CLI saves report.md, event-study.png and results.json locally. The Mac validation run can be checked with

```sh
make policy ARGS="--replay artifacts/policy/5372d247b303b0b099226e162d17ec045d01a82cc27158e26c1a6e0648f72b0e/results.json"
```

Replay compares the full numeric evidence, code and file digests, environment and simulation records byte for byte. Use the generated path on a fresh checkout. The PNG is regenerated separately.

## 1. Define exposure before comparing outcomes

The [did package data dictionary](https://bcallaway11.github.io/did/reference/mpdta.html) describes a teaching subset of Callaway and Sant’Anna (2021). We use the [original R archive](https://github.com/bcallaway11/did/blob/master/data/mpdta.rda) locally, with the package reporting GPL-3. No raw data are bundled. The [adapter](../src/causaliq/panel/data.py) checks SHA-256 and matches all 500 county codes to the [Census county file](https://www2.census.gov/geo/docs/reference/codes/files/national_county.txt). The crosswalk supports the geographic interpretation. Policy dates come from the study, without an independent legislative audit.

Each county contributes five rows, 2003 through 2007. The ever-treated indicator would label future adopters as exposed too early. Exposure instead requires a positive first treatment year and a calendar year at or after it. Zero indicates no adoption during this window. We reject missing years, duplicates and contradictory state timing.

## 2. Calculate the counterfactual change

Suppose treated employment rises from 10 to 15 while controls rise from 20 to 22. The raw gain is 5. Under parallel untreated trends the estimated no-policy gain is 2, leaving 3. The [tests](../studies/policy/tests/test_policy.py) recover this contrast. For the historical study the outcome is log employment, so a contrast measures change on a log scale.

For a cohort first treated in g, the [estimator](../src/causaliq/panel/did.py) subtracts the never-treated mean change from the cohort mean change between g−1 and year t. The unobserved assumption is that both groups would have experienced the same average change absent adoption. Different initial levels are allowed. State-specific recessions, spillovers or adjustments before enactment could invalidate this comparison.

## 3. Align calendar time and event time

Event zero averages the first-year contrasts using 20, 40 and 131 treated counties as weights out of 191. Each cohort uses the 309 comparison counties over its own calendar years. At event +1 the denominator falls to 60 and at +2 to 20. The apparent later decline cannot be interpreted as a common trajectory across all adopters.

All seven post-adoption contrasts and the first-year summary match the [did worked example](https://bcallaway11.github.io/did/articles/did-basics.html) to four decimal places. The pre-period reference here is always g−1. For a placebo one year early we reverse the event −2 contrast to measure the forward change from g−2 to g−1. That gives −0.0245 versus −0.0210 at adoption among the same 171 eligible counties. The 2004 cohort lacks a second pre-period. Pre-period differences raise concerns without definitively ruling out parallel counterfactual trends.

The two-way fixed effects diagnostic removes county and year means and adds the grand mean back to both outcome and exposure before computing a slope. An independent dummy regression verifies the calculation. Its −0.0365 estimate combines exposure durations and may compare later adopters with earlier adopters. It targets a different contrast from event zero.

## 4. Calibrate uncertainty

State-level shocks can move county outcomes together. The estimator sums centered county contributions within states and combines reused comparison observations before computing variance. It uses fixed cohort weights, finite-cluster corrections and a conservative degrees-of-freedom convention. The minimum of ten states per contributing arm is a project heuristic. Historical cohorts contain one, three and nine states, so the report omits historical intervals. The chart's stems show differences from zero, not uncertainty.

The synthetic benchmark runs 200 independent seeds in each of three paired scenarios. At a true first-year effect of +0.030, estimated 95% interval coverage was 95% with parallel trends, 45.5% with a differential trend and 1% with anticipation. The anticipation bump contaminates the reference year, reversing the estimated sign. Coverage under parallel trends has Monte Carlo standard error about 1.54 percentage points. These checks apply to the simulated design and cannot validate the historical identifying assumptions.
