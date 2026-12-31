"""Policy arithmetic, leakage boundaries, budget ties and sealed scoring."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from causaliq.experimentation.hillstrom import ARMS, BASELINE
from causaliq.uplift import study
from causaliq.uplift.models import predict, synthetic, tie_keys
from causaliq.uplift.policy import BASE, bootstrap, evaluate, gain, order, ranked_gain, select


def test_hand_weighting() -> None:
    t = np.array([1.0, 0.0, 1.0, 0.0, 1.0])
    y = np.array([1.0, 1.0, 0.0, 0.0, 1.0])
    q = gain(t, y)
    np.testing.assert_array_equal(q, [2, -2, 0, 0, 2])
    keys = tie_keys(pd.RangeIndex(5))
    assert ranked_gain(np.arange(5.0), keys, q) == 400
    assert ranked_gain(np.array([0.0, 1.0, 0.0, 0.0, 0.0]), keys, q) == -400
    with pytest.raises(ValueError):
        gain(t, y + 1)


def test_bootstrap_matches_explicit_reranking() -> None:
    n = 23
    index = pd.RangeIndex(n)
    keys = tie_keys(index)
    s = np.arange(n, dtype=float) % 3
    q = np.arange(n, dtype=float) % 5 - 2
    rng = np.random.default_rng(7200)
    expected = []
    for _ in range(100):
        i = rng.integers(n, size=n)
        lift = ranked_gain(s[i], keys[i], q[i])
        expected.append(40 * (lift - q[i].mean() * 1000 * 4 / 23))
    intervals = bootstrap({"uplift": s}, keys, q, 100)
    np.testing.assert_allclose(
        intervals["uplift"]["vs_random_ci"], np.quantile(expected, [0.025, 0.975]), atol=1e-10
    )


def test_tie_and_validation_rule() -> None:
    k = tie_keys(pd.RangeIndex(10))
    s = np.zeros(10)
    np.testing.assert_array_equal(order(s, k), np.argsort(k))
    winner, _ = select(dict(S=s, T=s, forest=s), k, s)
    assert winner == "S"


def test_estimators_and_boundaries() -> None:
    train, test, _ = synthetic(777)
    scores, _ = predict(train.iloc[:500], test.iloc[:100])
    assert set(scores) == {"S", "T", "constant", "forest", "response"}
    with pytest.raises(ValueError):
        predict(train, test.assign(converted=0))
    with pytest.raises(ValueError):
        predict(train, train[["x", "z"]])


def test_no_events_defer() -> None:
    x = pd.DataFrame({"x": [0.0, 1.0, 1.0, 0.0] * 10})
    y = np.zeros(40)
    r = evaluate(x, np.array([0.0, 1.0] * 20), y, {"uplift": y, "response": y}, 20)
    assert r["decision"] == "Defer" and r["policies"]["uplift"]["net"] == -10
    assert r["curves"]["uplift"]["qini"] == 0


def test_one_use_with_generated_archive(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    archive = tmp_path / "fake.csv.gz"
    rows = pd.DataFrame({k: [0, 1, 1, 0] * 100 for k in BASELINE})
    rows["segment"] = list(ARMS[:2]) * 200
    rows["conversion"] = [1, 0, 0, 1] * 100
    rows.to_csv(archive, index=False)
    monkeypatch.setattr(study, "ARCHIVE", archive)
    monkeypatch.setattr(study, "DIGEST", study.digest(archive))
    x = study.final_features()
    s = np.arange(len(x), dtype=float)
    np.savez(tmp_path / "predictions.npz", positions=x.index.to_numpy(), uplift=s, response=s)
    study.save(tmp_path / "development.json", {})
    study.save(
        tmp_path / "seal.json",
        {
            "provenance": study.provenance(),
            "economics": BASE,
            "scores": study.digest(tmp_path / "predictions.npz"),
            "winner": "S",
            "development": study.digest(tmp_path / "development.json"),
        },
    )
    seal = study.digest(tmp_path / "seal.json")
    with pytest.raises(ValueError, match="seal"):
        study.score(tmp_path, "invalid")
    study.score(tmp_path, seal)
    assert json.loads((tmp_path / "final.json").read_text())["result"]["n"] == len(x)
    with pytest.raises(FileExistsError):
        study.score(tmp_path, seal)
    study.save(tmp_path / "development.json", {"changed": True})
    with pytest.raises(ValueError, match="changed"):
        study.verify(tmp_path, seal)
