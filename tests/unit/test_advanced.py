"""Reference cases for advanced secondary analyses."""

import numpy as np
import pandas as pd
import pytest

from causaliq.advanced.bayes import compare, posterior
from causaliq.advanced.monitoring import adjusted, first_crossing, look_p, monitoring
from causaliq.advanced.precision import cuped, precision_trial


def test_baseline_guard() -> None:
    rows = pd.DataFrame(
        {
            "history": [0, 1, 2, 0, 1, 2],
            "converted": [0, 0, 1, 0, 1, 1],
            "assignment": [0, 0, 0, 1, 1, 1],
        }
    )
    assert cuped(rows)["adjusted"] == pytest.approx(1 / 3)
    assert "skipped" in str(cuped(rows.assign(history=1))["status"])
    with pytest.raises(ValueError, match="history"):
        cuped(rows, "converted")


def test_precision() -> None:
    r = precision_trial(np.random.default_rng(1), 0.8, 500)
    assert 0.55 < r["variance_reduction"] < 0.73
    assert abs(r["adjusted_bias"]) < 0.01


def test_beta_symmetry() -> None:
    assert posterior(3, 10, (1, 1)) == (4, 8)
    with pytest.raises(ValueError):
        posterior(11, 10, (1, 1))
    r = compare((10, 100), (10, 100), (1, 1), np.random.default_rng(1), 20000)
    assert r["probability_positive"] == pytest.approx(0.5)
    assert r["loss_email"] == r["loss_control"]
    assert abs(float(str(r["sample_mean"]))) < 0.002


def test_rare_tail() -> None:
    r = compare((100, 17000), (220, 17000), (1, 1), np.random.default_rng(2), 2000)
    assert 0 < float(str(r["probability_harm"])) < 1e-8
    assert 0 < float(str(r["loss_email"])) < 1e-8


def test_scheduled_stopping() -> None:
    for day, n in [(13, 5), (14, 4), (70, 25)]:
        with pytest.raises(ValueError):
            look_p(day, n, 1, 1, 5)
    assert look_p(14, 5, 0, 5, 5) == pytest.approx(2 / 252)
    assert first_crossing([0.03, 0.0125, 0.001, 0.6], 0.0125) == (True, 2)
    assert first_crossing([0.06] * 4, 0.05) == (False, 4)
    r, paths = monitoring(np.random.default_rng(1), 10, 50, 0.02)
    assert len(paths) == 10 and r["fixed"]["customers"]["mean"] == 400


def test_adjustment_reference() -> None:
    p = adjusted(np.array([0.04, 0.01, 0.03, 0.8]))
    np.testing.assert_allclose(p["bonferroni"], [0.16, 0.04, 0.12, 1])
    np.testing.assert_allclose(p["holm"], [0.09, 0.04, 0.09, 0.8])
    np.testing.assert_allclose(p["fdr_bh"], [0.16 / 3, 0.04, 0.16 / 3, 0.8])
    with pytest.raises(ValueError):
        adjusted(np.array([np.nan]))


def test_reference_adjustments_with_ties() -> None:
    from statsmodels.stats.multitest import multipletests

    p = np.array([0.0, 0.03, 0.003, 0.8, 0.03, 1.0, 0.01])
    for name, values in adjusted(p).items():
        if name != "raw":
            np.testing.assert_allclose(values, multipletests(p, method=name)[1])
