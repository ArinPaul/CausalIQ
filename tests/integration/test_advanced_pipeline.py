"""Reproduce a miniature report using generated observations only."""

import json
from hashlib import sha256
from pathlib import Path

import pandas as pd
import pytest

from causaliq.advanced import run
from causaliq.advanced.report import render
from causaliq.experimentation.hillstrom import DIGEST
from causaliq.simulation import partition


def test_comparison_and_seal(monkeypatch: pytest.MonkeyPatch) -> None:
    rows = pd.DataFrame(
        {
            "assignment": [0, 1] * 60,
            "converted": [0, 0, 0, 1, 1, 0] * 20,
            "history": list(range(120)),
        }
    )
    monkeypatch.setattr(run, "cohort", lambda: (rows, {}))
    plan = json.loads(Path("configs/advanced.json").read_text())
    plan.update(trials=5, posterior_draws=500)
    with pytest.raises(PermissionError):
        run.evaluate(plan)
    rows = rows.loc[[i for i in rows.index if partition(f"{DIGEST}:{i}") != "final"]]
    with pytest.raises(ValueError, match="cohort changed"):
        run.evaluate(plan)
    plan["cohort_sha256"] = sha256(rows.to_csv().encode()).hexdigest()
    result = run.evaluate(plan)
    assert result == run.evaluate(plan)
    assert "Simulation benchmarks" in render(result)
    assert len(result["paths"]["alternative"]) == 5
