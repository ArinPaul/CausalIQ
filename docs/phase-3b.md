# Advanced experimentation walkthrough

Read the [protocol](advanced-plan.md) and [settings](../configs/advanced.json) before interpreting the comparisons. The historical result was already known. The four extensions are secondary analyses.

## Reproduce locally

Use a locked install and the same verified archive as Phase 3A. Run `make setup` and, if the archive is absent, `make hillstrom`. Run `make advanced` to create an aggregate report and JSON evidence in an ignored directory. For the validated Mac run, use

```sh
make advanced ARGS="--replay artifacts/advanced/7434a68eb57e8b2787ce3dc92b75b98741f4943a682e58b1b17c89860d3e17a8/results.json"
```

On another checkout use the generated path. Exact replay checks the plan, source hashes, package versions, data and numerical results. Use the same environment and files. The runner rejects changed development membership and any final row. The unchanged Phase 3A report ID begins with 9a51d430. The owner retains access to the local archive.

## 1. When does adjustment help?

[CUPED](../src/causaliq/advanced/precision.py) subtracts θ times the deviation of a baseline measure from its mean. Random assignment makes that deviation balanced in expectation. If history predicts outcomes, this removes noise. Pooled regression estimates the treatment coefficient and slope jointly. HC3 adjusts uncertainty for unequal residual variance and influential observations. A constant baseline is skipped. Visit and spend measured after assignment are ineligible.

In the Hillstrom development sample the estimated reduction in squared robust standard error was only 0.24%. Keep the original analysis. The continuous-outcome simulations instead measured actual variance across repeated samples. Reduction was 0.82% at correlation 0.05 and 65.02% at 0.8, close to the theoretical 64% for an optimal linear adjustment at 0.8. These are different data-generating processes.

## 2. What do posterior probabilities mean?

[Bayesian updating](../src/causaliq/advanced/bayes.py) adds conversions to the first beta shape and non-conversions to the second. For the uniform prior, control becomes Beta(102,16990) and email Beta(225,16832). Independent posterior draws give a central credible interval for the difference. It contains 95% posterior probability under the model. A frequentist 95% confidence procedure instead targets coverage over repeated experiments.

The alternative prior adds weight near the original planning rate. Posterior mean lift changed from 0.722 to 0.718 percentage points. Expected loss from withholding email was about 7.2 purchases per 1,000 under either prior. Regret integrates the positive part of the advantage of the forgone action. Numerical integration captures smaller tail probabilities than the 200,000 draws can resolve. These probabilities concern conversion alone and cannot establish profitability or customer safety.

## 3. Why restrict early stopping?

[Monitoring](../src/causaliq/advanced/monitoring.py) uses simulated waves with complete follow-up. The comparison stores all potential paths to evaluate alternative rules on identical trials. Each rule decides at its first threshold crossing or the final wave. The equal allocation of 0.05 across four looks gives a 0.0125 threshold. The union bound controls the chance of any false rejection even when looks are dependent. This conservative rule leaves some error budget unused.

At a two-point improvement, corrected monitoring averaged 6,681 customers versus 8,872 for fixed sampling. Power fell from 79.1% to 65.8%. Keep the fixed design when power is the priority. Re-plan maximum enrollment before adopting early stopping. This benchmark does not infer timing from the historical CSV or implement a live monitoring service.

## 4. Which error does a correction control?

With ten independent null metrics, the theoretical probability of at least one unadjusted false alarm is 1 − 0.95¹⁰, about 40.1%. The measured rate was 41.8%. Holm reduced it to 3.8%. Use Holm for a confirmatory family where any false claim matters.

With three real effects, Holm had 5.3% family-wise error (Monte Carlo SE about 0.71 percentage points). This is within sampling error of 5%. Benjamini–Hochberg had 3.7% false discovery rate but 13.3% family-wise error. Use it for exploratory screening under independence or suitable positive dependence. The shared-customer stress test covers one dependence pattern. It does not validate arbitrary dependence or a combination with sequential testing.
