# Dataset strategy

## Public studies

| Source | Design and use | Safeguards |
| --- | --- | --- |
| [Hillstrom / MineThatData description](https://github.com/maks-sh/scikit-uplift/blob/master/sklift/datasets/descr/hillstrom.rst) and [loader reference](https://www.uplift-modeling.com/en/v0.3.0/api/datasets/fetch_hillstrom.html) | 64,000 customers across two randomized email creatives and no email. Primary endpoint is conversion over two weeks. Visit and spend are secondary. Use in Phases 3A, 3B and 7. | Check all three arm counts before selecting the declared pair. Only prior purchase history, recency, prior categories, channel, area type and other verified baseline fields qualify. Exclude assignment from targeting inputs and exclude all follow-up outcomes. |
| [MatchIt LaLonde](https://kosukeimai.github.io/MatchIt/reference/lalonde.html) | 185 training participants and 429 PSID comparisons. Estimate the effect on 1978 earnings among treated participants. Use age, education, baseline demographics and 1974–75 earnings for adjustment in Phase 4. | This version combines different sources. Selection bias and weak overlap are central risks. Check redundant education indicators. Do not present an experimental ground truth. |
| [Callaway and Sant’Anna mpdta](https://bcallaway11.github.io/did/reference/mpdta.html) | 500 counties over 2003–07. Estimate cohort-specific changes in log teen employment following state minimum wage increases in Phase 5. | Derive exposure from first treatment year, with zero meaning never treated. The ever-treated flag is time invariant. Verify state identifiers before clustered inference. |
| [Criteo uplift benchmark](https://huggingface.co/datasets/criteo/criteo-uplift) | Optional scale test after core delivery. Stream a deterministic sample from a pinned release. | Publisher lists CC BY-NC-SA 4.0 and nonuniform sampling. Verify actual schema and counts because card sections disagree. Use assignment, exclude exposure, and avoid claims about original advertiser lift. |

### Intake and splits

- Before any download, document the upstream version, access path, attribution, use and redistribution terms. If rights or access are unclear, keep that adapter pending and continue with a labeled simulation. Do not bundle public rows in Git, images or CI.
- Record SHA-256, parser version, expected fields, types, allowed values, grain, nulls, units and exclusion counts. Quarantine invalid inputs. Never infer zero from absent outcomes. Audit differential missingness by arm.
- Prefer stable source IDs. If absent, assign immutable row keys from file digest and row position. Document that row keys cannot verify independence or identify repeat customers. Investigate suspected duplicates without collapsing identical customer profiles.
- Before examining campaign outcomes, hash independent unit keys with a fixed salt into 60% training, 20% validation and 20% final evaluation. Check arm representation. Use only the first 80% for all Phase 3A and 3B analyses. Deny access to final outcomes from development queries. Freeze decisions and model artifacts before Phase 7 scoring. Keep every period of a county together in any resampling and respect state-level assignment.
- For observational effect estimation, use the full eligible sample with outcome-blind design and internal cross-fitting where appropriate. Prediction splits are unnecessary for the basic matching and panel analyses.

## Synthetic benchmark specification

Use independent seeded streams for features, assignment and noise. Store the generator version, scenario, sample size and seeds. Emit observed records separately from an evaluator-only truth file. Keep latent variables, true propensities and potential outcomes out of estimator inputs unless explicitly testing an oracle.

| Scenario | Proposed data-generating process | Known target and stress tests |
| --- | --- | --- |
| Randomized campaign | Draw independent standard normal X and binary Z with probability 0.5. Assign T with probability 0.5. Set p0 = 0.10 + 0.04 Z and p1 = p0 + delta. Draw binary potential outcomes with these probabilities and reveal only the assigned outcome. | Use delta = 0, 0.02 or 0.06 Z − 0.02. Population average effects are 0, 0.02 and 0.01. Test null calibration, power and harmful subgroups. |
| Observational training | Draw X and Z as above. Assign with probability expit(a X + Z − 0.5). Set Y0 = 2 X + X² + Z + Gaussian noise and Y1 = Y0 + 1 + Z. | Compare average effect 1.5 with the treated group's mean of 1 + Z. Increase a from 0.5 to 3 for weak overlap. Add an omitted common cause to assignment and outcome in a separate failure case. |
| Policy panel | Simulate state adoption cohorts and never-treated states, county intercepts, common year shocks, state-year shocks and idiosyncratic noise. Add 0.03 log units per exposed period starting at adoption. | Exact cohort-time effects. Add differential untreated trends or anticipation separately to show bias. |

Use a tiny deterministic fixture for plumbing, a medium local profile for method development and repeated fresh samples for benchmarks. Keep an independent nonlinear heterogeneity scenario for final model comparisons. Freeze its equation and seeds before tuning.

## A/B testing fixtures

- **Phase 3A** uses the zero-effect campaign for A/A tests and the nonzero campaigns for power. Inject allocation errors and differential missingness separately. Add skewed spend with many zeros to exercise continuous-outcome methods.
- **Phase 3B** uses verified prior purchase history for CUPED and the same two-arm conversion counts for Bayesian analysis. For controlled variance comparisons, vary the baseline's association with outcomes while holding the average treatment effect fixed.
- Simulate enrollment timestamps, two-week outcome maturity and a fixed recruitment order for sequential tests. Hillstrom lacks a verified enrollment sequence. Never interpret file order as experiment time.
- Generate families of independent binary outcomes with known null and non-null effects, then add shared customer-level variation for dependence stress tests. Store the true null flags only in evaluation data.
