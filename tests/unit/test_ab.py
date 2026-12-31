"""Independent reference checks and fixed-horizon decision gates."""

from math import erfc, sqrt

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from causaliq.experimentation.inference import allocation, conversion, planning, spend
from causaliq.experimentation.report import analyse, memo


def test_planning_inverse() -> None:
    n, mde = planning(0.01, 0.003, 19744)
    assert n == 19744 and mde <= 0.003
    assert planning(0.01, 0.003, n - 1)[1] > 0.003
    assert planning(0.12, 0.02, 4500)[0] == 4433


def test_pooled_reference_and_newcombe() -> None:
    e = conversion(10, 100, 20, 100)
    assert e.difference == pytest.approx(0.10)
    assert e.p == pytest.approx(erfc(0.1 / sqrt(2 * 0.15 * 0.85 * 0.02)))
    assert (e.low, e.high) == pytest.approx((0.000149025, 0.19947387), abs=1e-7)
    assert conversion(20, 100, 10, 100).low == pytest.approx(-e.high)


def test_sparse_and_empty() -> None:
    assert conversion(0, 20, 0, 20).p == 1
    assert conversion(0, 5, 5, 5).p == pytest.approx(2 / 252)
    with pytest.raises(ValueError):
        conversion(0, 0, 1, 20)
    assert allocation([100, 100, 100]) == 1


def test_spend_ranks_and_welch() -> None:
    c = np.array([0.0, 0.0, 2.0])
    t = np.array([0.0, 2.0, 4.0])
    s = spend(c, t, draws=200)
    assert s["superiority"] == pytest.approx(6.5 / 9)
    assert s["difference"] == pytest.approx(4 / 3)
    assert s["welch_p"] == pytest.approx(2 * stats.t.sf(1, df=3.2))
    assert s == spend(c, t, draws=200)
    assert spend(c * 0, t * 0, draws=40)["welch_p"] is None


def test_decision_gates() -> None:
    rows = pd.DataFrame(
        {
            "assignment": [0] * 200 + [1] * 200,
            "x": [0, 1] * 200,
            "converted": [0] * 200 + [1] * 200,
        }
    )
    assert "pilot" in analyse(rows)["decision"]
    assert "Hold" in analyse(rows.iloc[:250])["decision"]
    assert "Hold" in analyse(rows.assign(x=rows.x + rows.assignment))["decision"]
    rows.loc[0, "converted"] = np.nan
    r = analyse(rows)
    assert "primary" not in r and "Hold" in memo(dict(r, study="missing"))
