"""Check the generating equations independently of any fitted estimator."""

from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from causaliq.simulation import CampaignPlan, counts, generate


@pytest.mark.parametrize("name,ate", [("null", 0), ("constant", 0.02), ("heterogeneous", 0.01)])
def test_potential_outcomes(name: str, ate: float) -> None:
    plan = CampaignPlan(name, size=500)
    observed, truth = generate(plan)
    assert plan.population_ate == pytest.approx(ate)
    np.testing.assert_allclose(truth.p0, 0.10 + 0.04 * observed.z)
    expected = 0.06 * observed.z - 0.02 if name == "heterogeneous" else ate
    np.testing.assert_allclose(truth.p1 - truth.p0, expected)
    np.testing.assert_array_equal(
        observed.converted, np.where(observed.assignment, truth.y1, truth.y0)
    )
    assert set(observed) & set(truth) == {"customer_id"}
    assert len(counts(observed)) == 6


def test_reproducible_streams() -> None:
    plan = CampaignPlan(size=500)
    a = generate(plan)
    b = generate(plan)
    pd.testing.assert_frame_equal(a.observed, b.observed)
    pd.testing.assert_frame_equal(a.truth, b.truth)
    changed = generate(replace(plan, seed=7))
    assert not changed.observed.assignment.equals(a.observed.assignment)
    assert changed.observed.split.equals(a.observed.split)
    null = generate(replace(plan, scenario="null"))
    assert null.observed.assignment.equals(a.observed.assignment)


@pytest.mark.parametrize(
    "column", ["converted", "assignment", "y0", "p1", "customer_id", "split"]
)
def test_forbidden_features(column: str) -> None:
    with pytest.raises(ValueError, match="baseline"):
        CampaignPlan(features=("x", column))


def test_invalid_plans() -> None:
    with pytest.raises(ValueError):
        CampaignPlan(design="panel")
    with pytest.raises(ValueError):
        CampaignPlan(estimand="att")
    with pytest.raises(ValueError):
        CampaignPlan(seed=-1)
    with pytest.raises(ValueError):
        CampaignPlan(size=0)


def test_partition_guards() -> None:
    rows = generate(CampaignPlan(size=500)).observed
    with pytest.raises(ValueError, match="crosses"):
        counts(pd.concat([rows, rows.iloc[:1].assign(split="final")]))
    with pytest.raises(ValueError, match="both arms"):
        counts(rows[rows.assignment == 1])
    with pytest.raises(ValueError, match="incorrect"):
        counts(rows.assign(split="train"))
