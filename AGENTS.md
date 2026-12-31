# Working on CausalIQ

Read README.md and docs/roadmap.md before changing scope. Phase 2 was approved. Review its validation record before Phase 3A. Work one milestone at a time. At each boundary report changes, commands, measured outcomes, limitations and the next proposed scope. Validate before proceeding.

## Engineering

- Use typed Python, descriptive domain names and docstrings documenting units, assumptions and failure modes. Keep statistical functions independent of storage and interfaces. Keep notebooks exploratory.
- Use PostgreSQL, versioned migrations, parameterized SQL and explicit transactions. Test against a disposable PostgreSQL database. Never reset a developer database in tests.
- Lock dependencies. Document canonical commands when introduced. Run formatting, lint, type checks, unit and integration tests for changes. Report checks skipped and why. Include a regression test for each fixed defect.
- Keep credentials, raw data, fitted artifacts and run directories out of Git. Use tiny generated fixtures in CI. Never publish data or artifacts without checking terms and permissions.

## Scientific review

- Declare the unit, assignment, target population, outcome window, estimand, assumptions and comparison before fitting. Separate randomized, observational and simulated evidence.
- Enforce an explicit pre-treatment feature list. Split by independent unit before fitting transformations. Keep simulation truth private to evaluation. Never tune on a final holdout.
- Compare like estimands on the same population. Include uncertainty, diagnostics, failures and a simple baseline. Record dataset digest, code revision, configuration, environment and seeds.
- Link every performance claim to a reproducible run. Label assumed costs and modeled value. Report negative and inconclusive results. Do not imply realized business gains from offline data.
- Review Phase 3A and Phase 3B separately. Freeze the primary test, stopping rule and hypothesis families before viewing outcomes. Keep the Phase 7 holdout sealed throughout experimentation.
