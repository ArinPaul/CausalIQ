"""Validate the prospective design independently of the historical holdout."""

import numpy as np
import pytest

from causaliq.policy_trial import DELTA, Design, planned_total, risks, shared, simulate

CONTROL = 101 / 17090
EMAIL = 224 / 17055


@pytest.mark.parametrize("shift", [-0.00125, 0.0, 0.003])
def test_policy_difference_and_marginals(shift: float) -> None:
    """The two policies have equal reach and exactly the requested gain."""
    high0, high1, low0, low1 = risks(CONTROL, EMAIL, DELTA, shift)
    assert 0.2 * high0 + 0.8 * low0 == pytest.approx(CONTROL)
    assert 0.2 * high1 + 0.8 * low1 == pytest.approx(EMAIL)
    targeted = 0.2 * high1 + 0.8 * low0
    random = 0.2 * EMAIL + 0.8 * CONTROL
    assert targeted - random == pytest.approx(0.0005)


@pytest.mark.parametrize("share,n", [(0.5, 210000), (0.2, 410000), (0.0, 948000)])
def test_design_calibration(share: float, n: int) -> None:
    """Loose Monte Carlo tolerances catch incorrect scaling and denominator errors."""
    rng = np.random.default_rng(2308)
    alt = risks(CONTROL, EMAIL, DELTA, 0)
    if share:
        assert planned_total(alt, share) == n
    design = Design(n, share)
    null, _ = simulate(design, risks(CONTROL, EMAIL, 0, 0), rng, 20000)
    power, gain = simulate(design, alt, rng, 20000)
    assert 0.04 < null < 0.06
    assert 0.78 < power < 0.84
    assert gain == pytest.approx(20, abs=0.3)


def test_invalid_design() -> None:
    """Incomplete strata and impossible risk configurations must fail."""
    with pytest.raises(ValueError):
        risks(CONTROL, EMAIL, DELTA, -0.01)
    with pytest.raises(ValueError):
        shared(np.random.default_rng(1), risks(CONTROL, EMAIL, DELTA, 0), Design(101, 0.5), 1)
