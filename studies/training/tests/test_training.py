"""Outcome-blind design, analytic targets and graphical identification checks."""

from pathlib import Path

import numpy as np
import pytest

from causaliq.observational.data import BASE, lalonde, simulate
from causaliq.observational.graph import identify
from causaliq.observational.matching import design, evaluate, pair
from causaliq.observational.run import PLAN, benchmark


def test_external_source_guard(tmp_path: Path) -> None:
    path = tmp_path / "unexpected.csv"
    path.write_text("treat,age")
    with pytest.raises(ValueError, match="source"):
        lalonde(path)


def test_graph() -> None:
    assert identify(BASE)["adjust"] == sorted(BASE)
    with pytest.warns(UserWarning, match="unobserved"):
        assert not identify(("x", "z"), hidden=True)["backdoor"]


def test_design_rejects_outcome_and_duplicate_units() -> None:
    rows, _ = simulate("observed", 42)
    with pytest.raises(ValueError):
        design(rows)
    with pytest.raises(ValueError):
        design(rows.drop(columns="outcome").assign(latent=1))
    rows.index = [0] * len(rows)
    with pytest.raises(ValueError):
        evaluate(rows)


def test_support_ties_and_caliper() -> None:
    scores = np.array([1.0, 1.0, 2.0, 1.49, 1.0, 1.0, 1.99])
    left, right = pair(scores, np.arange(4), np.arange(4, 7), 0.1)
    np.testing.assert_array_equal(left, [0, 1])
    np.testing.assert_array_equal(right, [4, 5])


def test_targets() -> None:
    rows, truth = simulate("observed", 4100)
    d, r = evaluate(rows)
    np.testing.assert_array_equal(truth, 1 + rows.z)
    assert len(set(d.matched)) == len(d.kept) < len(d.treated)
    assert np.all(abs(d.logits[d.kept] - d.logits[d.matched]) <= d.caliper)
    expected = (rows.outcome.to_numpy()[d.kept] - rows.outcome.to_numpy()[d.matched]).mean()
    assert r["retained"]["matching"] == pytest.approx(expected)
    changed, _ = evaluate(rows.assign(outcome=rows.outcome * 10))
    np.testing.assert_array_equal(changed.matched, d.matched)
    np.testing.assert_array_equal(changed.kept, d.kept)


def test_benchmark_contract() -> None:
    options = {**PLAN, "trials": 3}
    observed = benchmark("observed", **options)
    assert observed == benchmark("observed", **options)
    assert not observed["failures"]
    assert benchmark("weak_overlap", **options)["retention"] < observed["retention"]
    assert benchmark("hidden", **options)["methods"]["regression"]["bias"] > 1
