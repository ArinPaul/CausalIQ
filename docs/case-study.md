# Who should receive a limited mailing?

**Recommendation — defer personalized targeting.** The retailer can email one customer in five. A targeted policy must outperform random selection at that budget to justify the added complexity.

## Two questions, two populations

| Question | Evidence | Result |
| --- | --- | --- |
| Does sending an email change purchases? | [34,145 randomized development customers](phase-3a.md) | 14-day conversion rose by 0.722 percentage points. The 95% interval was 0.518 to 0.932 points. |
| Does a trained ranking improve the mailing list? | [8,468 held-out customers](phase-7.md) | Modeled incremental contribution over random selection was $5.68 per 1,000 eligible customers. The paired 95% interval was −$49.11 to +$62.37. |

Someone who buys after receiving an email might have bought anyway. Ranking customers by their probability of purchase therefore answers a different question from estimating how much an email changes their probability of purchase.

## How the comparison stayed fair

1. Select men's merchandise email and no email from the three-arm Hillstrom experiment. Keep non-openers in their assigned groups. Assume independent customers, randomized assignment, no spillovers and consistent follow-up.
2. Fit the encoder and models on 25,680 customers using pre-campaign features. Compare S-learner, T-learner and causal forest on 8,465 validation customers. Freeze the T-learner and the 20% cap before final scoring.
3. Use the known assignment probabilities to estimate incremental purchases in the final sample. Compare 1,693 selected customers with the expected result of random selection at equal reach. Resample customers 2,000 times, evaluating both policies together each time.

![Cumulative incremental purchases per 1,000 eligible customers by contact fraction](assets/uplift.png)

The dotted vertical line marks the prespecified budget. The diagonal shows expected random targeting. A policy can have a positive estimate at one budget while trailing random selection across much of the curve. The exploratory response ranking cannot replace the frozen winner after scoring.

## From effects to dollars

At an assumed $40 contribution per incremental purchase and $0.05 per email, uplift targeting produced a modeled $37.24 per 1,000 eligible customers over sending nothing. Random selection produced $31.56. Contact costs cancel in the equal-budget comparison. The difference is a modeled estimate, with no observed profit or implementation costs.

Only 64 purchases occurred in the final sample. The interval allows meaningful losses as well as gains and excludes uncertainty from model selection, retraining and population shifts. A new evaluation would require fresh customers and an unsubscribe guardrail.

## Inspect the evidence

Run `make launch`. In Executive Overview, switch between **Random targeting** and **No email**. The chart changes its comparison and intervals while the headline keeps the original decision fixed. Check the [frozen plan](uplift-plan.md), [evaluation code](../src/causaliq/uplift/policy.py), [campaign evidence](../portfolio/campaign.json) and [policy evidence](../portfolio/targeting.json). The dashboard reads stored aggregates without opening customer data.
