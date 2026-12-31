# Portfolio validation and publication

The [case study](case-study.md) connects a randomized campaign result to the decision to defer targeting. Its figures come from the existing [aggregate evidence](../portfolio/). The [dashboard](../apps/dashboard.py) switches the plotted baseline and interval together. The headline keeps the prespecified comparison with random selection.

## Local review

- Run the [development checks](development.md) with the disposable test database. The Phase 9 Mac run passed 30 core, 8 database, 6 matching, 8 panel, 6 DML, 6 uplift and 4 application tests. Ruff, strict mypy and wheel import passed. The application test client still emits a Starlette transport deprecation warning.
- Run `make launch` to rebuild the demo and exercise seven pages against the live API. In Chrome, check the [overview](assets/overview.png) and [uplift plot](assets/uplift.png). Switching to No email should reveal the random strategy at $31.56 per 1,000. The headline should remain +$5.68.
- The [comparison regression test](../apps/tests/test_dashboard.py) verifies both endpoints of each uplift interval. Never reopen the historical holdout to refresh a screenshot.

## GitHub publication sequence

1. Review the proposed tree with `git status --short`, `git diff --cached --stat` and `git diff --cached --check`. Verify local links, credentials, author email and [source restrictions](datasets.md). Include only source, configuration, documentation, original aggregate outputs and dashboard screenshots. Exclude raw rows, fitted models, private notes, local databases and build output.
2. Confirm the destination account and repository visibility. Create an empty repository, add its origin and push main with upstream tracking. Avoid force pushes. A public repository exposes its commit history.
3. Compare `git rev-parse HEAD` with `git ls-remote origin refs/heads/main`. Inspect the rendered README and check the matching workflow run with `gh run list --branch main` and `gh run watch RUN_ID --exit-status`.
4. Treat versioned releases separately. The [workflow](../.github/workflows/ci.yml) builds the image archive on a pushed v-prefixed tag after verification. A successful main build alone does not validate the Linux release job.
