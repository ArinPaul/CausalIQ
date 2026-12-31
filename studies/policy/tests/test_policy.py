"""Analytic fixtures for panel timing, weights and cluster uncertainty."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from statsmodels.formula.api import ols

from causaliq.panel.data import public, simulate, validate
from causaliq.panel.did import estimate


def test_hand_calculation() -> None:
    # Treated rises 10 to 15. Comparison rises 20 to 22. Difference is 3.
    rows = pd.DataFrame(
        {
            "county": [1, 1, 2, 2],
            "state": [1, 1, 2, 2],
            "year": [1, 2, 1, 2],
            "first": [2, 2, 0, 0],
            "y": [10, 15, 20, 22],
        }
    )
    result = estimate(rows)
    assert result["events"]["0"]["did"] == 3
    assert result["twfe"] == 3
    assert result["events"]["0"]["se"] is None
    assert result["placebo"] is None
    assert validate(rows).exposed.tolist() == [False, True, False, False]


def test_weights_and_baseline() -> None:
    rows = simulate(1)
    rows = rows[rows.county < 200].copy()
    rows["y"] = (
        rows.year
        + rows.county
        + np.where(
            (rows.year >= rows["first"]) & (rows["first"] > 0),
            np.where(rows["first"] == 2003, 1, 4),
            0,
        )
    )
    result = estimate(rows.sample(frac=1, random_state=1))
    assert result["events"]["0"]["did"] == pytest.approx(2)
    assert result["events"]["3"]["counties"] == 80
    assert result["events"]["-1"]["did"] == 0
    assert result["placebo"] == 0


def test_twfe_against_dummy_regression() -> None:
    rows = validate(simulate(7).query("county % 12 == 0"))
    fit = ols("y ~ exposed + C(county) + C(year)", data=rows).fit()
    assert estimate(rows)["twfe"] == pytest.approx(fit.params["exposed[T.True]"])


def test_cluster_se_and_shared_controls() -> None:
    rows = simulate(7)
    result = estimate(rows)["events"]["0"]
    y = rows.pivot(index="county", columns="year", values="y")
    a = (y[2003] - y[2002]).to_numpy().reshape(60, 4).mean(axis=1)
    b = (y[2005] - y[2004]).to_numpy().reshape(60, 4).mean(axis=1)
    variance = (a[20:40].var(ddof=1) + b[40:].var(ddof=1) + (a[:20] + b[:20]).var(ddof=1)) / 80
    assert result["se"] == pytest.approx(np.sqrt(variance))


def test_paired_violations() -> None:
    a, b, c = [estimate(simulate(7, name)) for name in ("parallel", "trend", "anticipation")]
    assert b["events"]["0"]["did"] - a["events"]["0"]["did"] == pytest.approx(0.02)
    assert c["events"]["0"]["did"] - a["events"]["0"]["did"] == pytest.approx(-0.04)
    assert c["placebo"] - a["placebo"] == pytest.approx(0.04)


def test_invalid_panels(tmp_path: Path) -> None:
    rows = simulate(5)
    for bad in (rows.iloc[1:], pd.concat([rows, rows.iloc[:1]]), rows.assign(first=0)):
        with pytest.raises(ValueError):
            validate(bad)
    rows.loc[0, "first"] = 2003
    with pytest.raises(ValueError, match="timing"):
        validate(rows)
    (tmp_path / "mpdta.rda").write_bytes(b"bad")
    with pytest.raises(ValueError, match="source"):
        public(tmp_path)


def test_replay_simulation_and_reference_guard() -> None:
    from causaliq.panel.run import benchmark, check_reference

    assert benchmark("parallel", 3) == benchmark("parallel", 3)
    with pytest.raises(ValueError, match="reference"):
        check_reference(estimate(simulate(5)))


def test_small_cohort_suppresses_aggregate_interval() -> None:
    rows = simulate(42).query("state < 25 or state >= 40")
    cell = estimate(rows)["events"]["0"]
    assert cell["treated_states"] == 25
    assert cell["states_per_cohort"] == [5, 20]
    assert cell["se"] is None
