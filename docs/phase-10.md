# CausalIQ live portfolio

[Open the demo](https://arinpaul.github.io/CausalIQ/) and choose **Start walkthrough**. Each section also has a direct link. This five-minute presentation uses the published study aggregates. You can change the comparison and cost assumptions without training a model or scoring a customer.

## Five-minute presentation

### 0:00–0:50 · [Does email work?](https://arinpaul.github.io/CausalIQ/#experiment)

“A retailer can afford to contact one customer in five. Before spending on a ranking model, I asked whether email changed purchase behavior at all. In 34,145 development customers, assignment to email raised 14-day conversion by 0.722 percentage points. The 95% interval was 0.518 to 0.932 points.”

Point to the event counts. Both groups include everyone assigned, even non-openers. Explain why conditioning on engagement could introduce bias. [A/B analysis](phase-3a.md)

### 0:50–1:45 · [Who benefits?](https://arinpaul.github.io/CausalIQ/#uplift)

“Someone likely to buy after an email might also buy without it. I trained models to estimate that difference. I selected the T-learner on validation data and froze the ranking before the final evaluation.”

Trace the random diagonal and 20% cap. The observed ranking advantage varies by budget. Choosing another budget from this plot would require fresh data. [Protocol](uplift-plan.md)

### 1:45–2:30 · [Is the decision sensitive to cost?](https://arinpaul.github.io/CausalIQ/#value)

Change cost from $0.05 to $0.20. At equal reach, the cost cancels in the comparison. Switch margin from $40 to $80. The modeled advantage doubles to $11.37 per 1,000 eligible customers, rounded from unrounded estimates. Costs and margins are assumptions. [Business case](case-study.md)

### 2:30–3:25 · [What could invalidate the analysis?](https://arinpaul.github.io/CausalIQ/#methods)

“These other studies test where causal inference breaks down. In simulation I could deliberately hide a confounder and measure the bias against known truth. Cross-fitting helped separate model fitting from evaluation, but it could not restore missing information.”

For a data science interview, discuss [identification and overlap](phase-6.md). For an engineering interview, explain how [separate study environments and a read-only API](architecture.md) keep training outside the dashboard request path.

### 3:25–5:00 · [Should we personalize?](https://arinpaul.github.io/CausalIQ/#decision)

Select **Vs no email**. The model has estimated value of $37.24 per 1,000, while random targeting produces $31.56. Switch to **Vs random** to show the paired comparison.

“I’d defer personalization. The modeled advantage was $5.68 per 1,000 with a 95% interval from −$49.11 to +$62.37. With only 64 purchases, we still face a meaningful risk of loss. I’d design a fresh randomized policy test with an unsubscribe guardrail and actual costs.”

Both policies were evaluated on the same customers. Pairing the 2,000 bootstrap resamples retains that dependence. Uncertainty from retraining and population shift remains outside the interval. [Evaluation](phase-7.md)

## Deployment and fallback

GitHub Pages hosts a browser-only edition on the default HTTPS domain. [GitHub documents free availability for public repositories](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages). There is no hosted database, paid compute instance, analytics integration or custom domain. GitHub operates the hosting infrastructure and logs visitor IP addresses.

Run `make site` with Node.js 22 or later. Open `dist/site/index.html` locally to present offline. The build checks the experimental contrast, equal-budget comparison, curve endpoints and all nine sensitivity scenarios. It reads only curated JSON. The [workflow](../.github/workflows/ci.yml) publishes from a clean runner after verification on main. Its deployment job alone receives Pages write and identity-token permissions. A failed check leaves the previous deployment in place. To roll back, revert the faulty change on main and verify the new deployment.

This edition omits the full registry, experiment planner and API. Run `make launch` for the [complete seven-page local application](phase-8.md). Never use a portfolio update as a reason to access the consumed holdout.
