"""Hand references, held-out perturbations and paired truth checks."""

import numpy as np
import pytest

from causaliq.dml.estimation import Predictions, crossfit, estimate, scores
from causaliq.observational.data import simulate


def test_hand_scores() -> None:
    p = Predictions(
        np.array([0.25, 0.5]), np.array([2.0, 1.0]), np.array([3.0, 4.0]), np.array([0, 1])
    )
    reg, ipw, aug = scores(np.array([5.0, 2.0]), np.array([1.0, 0.0]), p, 0.01)
    np.testing.assert_allclose(reg, [1, 3])
    np.testing.assert_allclose(ipw, [20, -4])
    np.testing.assert_allclose(aug, [9, 1])
    with pytest.raises(ValueError):
        scores(reg, ipw, p, 0)


@pytest.mark.parametrize("spec", ["full", "boosted"])
def test_heldout_outcomes_do_not_affect_predictions(spec: str) -> None:
    rows, _ = simulate("observed", 6100, 250)
    pred = crossfit(rows, spec, 10)
    assert set(pred.fold) == set(range(5))
    mask = pred.fold == 0
    rows.loc[mask, "outcome"] += 1000
    rerun = crossfit(rows, spec, 10)
    for a, b in ((pred.e, rerun.e), (pred.m0, rerun.m0), (pred.m1, rerun.m1)):
        np.testing.assert_array_equal(a[mask], b[mask])


def test_rejects_leakage_and_invalid_units() -> None:
    rows, truth = simulate("observed", 6100)
    for bad in [rows.assign(effect=truth), rows.assign(treat=1), rows.assign(z=np.nan)]:
        with pytest.raises(ValueError):
            crossfit(bad, "full", 0)
    rows.index = [0] * len(rows)
    with pytest.raises(ValueError):
        crossfit(rows, "full", 0)


def test_interval_and_overlap() -> None:
    rows, _ = simulate("weak_overlap", 6101)
    r = estimate(rows, "full", 3)
    assert r["flag"] == 1 and r["clipped"] > 0.05
    assert r["dml_high"] - r["dml_low"] == pytest.approx(3.92 * r["se"])
    assert 0 < r["ess_control"] < len(rows[rows.treat == 0])
