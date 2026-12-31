"""Cross-check the sample-size calculation against Statsmodels power."""

import pytest
from statsmodels.stats.proportion import power_proportions_2indep

from causaliq.policy_power import per_arm


@pytest.mark.parametrize(("gain", "expected"), [(10, 1865000), (20, 474000), (40, 123000)])
def test_policy_power(gain: int, expected: int) -> None:
    """Check the first whole thousand per arm that meets the target."""
    baseline = 0.8 * 101 / 17090 + 0.2 * 224 / 17055
    n = per_arm(baseline, gain)
    assert n == expected
    assert power_proportions_2indep(gain / 40000, baseline, n, return_results=False) >= 0.80
    assert (
        power_proportions_2indep(gain / 40000, baseline, n - 1000, return_results=False) < 0.80
    )


def test_invalid_assumptions() -> None:
    """Reject zero margin, zero gain, impossible rates and nonfinite inputs."""
    for args in [(0.01, 20, 0), (0.01, 0, 40), (0.99, 500, 40), (float("nan"), 20, 40)]:
        with pytest.raises(ValueError):
            per_arm(*args)
