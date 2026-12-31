# Can we attribute the earnings gap to job training?

**No reliable causal conclusion for the full treated group.** The 116 matched participants earned $1,449.65 more on average than their paired comparisons. Sixty-nine participants had no eligible pair. Marital status and degree status remained imbalanced.

## Run locally

From the checkout use `make lalonde` only if the archive is absent, then `make training-check` and `make training`. The last command produces report.md, diagnostics.png and results.json in an ignored directory. To repeat the validated run on this Mac, use

```sh
make training ARGS="--replay artifacts/training/5f69786220b1e1f73f52cfb9dc639d43f78d99616f41b3246c888d1c5124644a/results.json"
```

Use your own printed path on a fresh checkout. Replay requires identical JSON, including code, environment, input hashes and numeric results. DoWhy warns about one unobserved variable in the deliberate hidden-cause test. This is expected. The training study has a separate [uv project](../studies/training/pyproject.toml) because DoWhy resolved to different NumPy and SciPy versions. The Make targets load CausalIQ from this checkout. Use those targets for the optional observational dependencies. The base wheel alone does not install them.

## 1. Establish the question

The [MatchIt LaLonde description](https://kosukeimai.github.io/MatchIt/reference/lalonde.html) documents 185 participants in the National Supported Work demonstration and 429 external PSID comparisons. The [Rdatasets CSV](https://vincentarelbundock.github.io/Rdatasets/csv/MatchIt/lalonde.csv) is pinned by SHA-256 in the [adapter](../src/causaliq/observational/data.py). This local educational analysis does not redistribute records. The outcome is nominal 1978 earnings. The two prior earnings measures precede training. The comparison sample was recruited separately, so the data do not provide randomized ground truth.

The average treatment effect on the treated (ATT) asks how much the people who trained would have earned without training, compared with their observed earnings. The missing quantity is their untreated mean. The [protocol](training-plan.md) states assumptions and design choices made before inspecting group earnings.

## 2. Examine identification

A confounder affects both participation and earnings. Each measured common cause X creates a path training ← X → earnings. The [DoWhy check](../src/causaliq/observational/graph.py) uses variable names and a proposed graph to identify a backdoor adjustment set. It cannot verify whether the proposed graph describes reality. With an additional hidden cause U, observed adjustment no longer suffices. In this historical case motivation, access to work or differences between surveys could remain unmeasured.

## 3. Find comparable controls

The [matching implementation](../src/causaliq/observational/matching.py) estimates the propensity score P(training given baseline characteristics) within this combined sample. It fits logistic regression without access to the 1978 outcome. This is a study of comparability. Classification accuracy is not the objective. All eligible observations enter the design. No predictive model selection or final campaign data are involved.

The control score range was approximately 0.009 to 0.789. Eight treated scores fell outside it. The matching algorithm could not pair another 61 inside the range under its distance limit and no-reuse rule. Different ordering or replacement could change membership. The matched comparison therefore targets a selected 62.7% of treated people.

## 4. Read the diagnostics before interpreting earnings

The left plot compares score distributions normalized within each group. The right plot shows the absolute mean gap divided by the original pooled baseline standard deviation. The red line is a diagnostic threshold. Inspect variance ratios in results.json too. After matching the age variance ratio was only 0.46 even though the standardized age mean gap was below 0.01.

For the same 116 treated participants, the crude gap against all controls was −$645.88. Standardizing control-only linear regression predictions to these treated profiles gave +$1,121.75. The matched comparison gave +$1,449.65. The regression assumes its predictions transfer across groups. Both adjusted methods rely on measured covariates being sufficient. Neither solves residual selection. No validated matching variance estimator was used.

## 5. Test against known effects

The simulator generates an individual effect of 1 + Z, so the population average is 1.5. Participation depends on Z. Target truth therefore changes with selection. The benchmark computes the mean effect for precisely the retained treated indices in each replication. It keeps the truth vector outside the estimator.

In 100 runs per setting, matching bias was +0.216 with observed confounders, +0.229 with weak overlap and +1.876 with hidden confounding. Corresponding Monte Carlo standard errors were 0.012, 0.010 and 0.017 synthetic units. Weak overlap reduced retention to 37.2%, so similar bias values describe different populations. Regression benefited from including the correct quadratic term. In the hidden scenario both methods remained biased. The exploratory subset of 53 balanced runs still showed +1.845 mean matching error. This illustrates a failure mechanism without measuring the size of real-world hidden bias.
