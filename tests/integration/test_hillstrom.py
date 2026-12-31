"""Exercise the actual archive adapter on a generated miniature campaign."""

from hashlib import sha256
from pathlib import Path

import pandas as pd
import pytest

from causaliq.experimentation import hillstrom
from causaliq.experimentation.report import analyse, memo
from causaliq.simulation import partition


def test_archive_boundary(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "fixture.csv.gz"
    frame = pd.DataFrame({k: [0, 1] * 300 for k in hillstrom.BASELINE})
    frame["segment"] = list(hillstrom.ARMS) * 200
    frame["visit"] = frame["conversion"] = frame["spend"] = frame["mens"]
    frame.to_csv(path, index=False)
    with pytest.raises(ValueError, match="checksum"):
        hillstrom.cohort(path)
    digest = sha256(path.read_bytes()).hexdigest()
    monkeypatch.setattr(hillstrom, "DIGEST", digest)
    monkeypatch.setattr(hillstrom, "EXPECTED_ROWS", 600)
    rows, sizes = hillstrom.cohort(path)
    assert rows.index.tolist() == [
        i for i in range(600) if i % 3 != 2 and partition(f"{digest}:{i}") != "final"
    ]
    assert sum(sizes.values()) == 600
    assert "Exploratory" in memo(dict(analyse(rows, sizes), study="fixture"))
