"""Pinned county panel and paired policy simulations."""

import csv
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd

FILES = {
    "mpdta.rda": "0be3bc5eaaedaa50e047deaf45ad0e193e7210df1644103c63a6c1baa75965d4",
    "counties.txt": "e176f37ffa5f88cc4773a9c0025579f9233dbfb193d5d76cb0d2b04de353e009",
}


def validate(rows: pd.DataFrame) -> pd.DataFrame:
    """Require a balanced annual panel and derive absorbing exposure from first year."""
    data = rows[["county", "state", "year", "first", "y"]].copy()
    keys = ["county", "state", "year", "first"]
    if not np.isfinite(data.to_numpy(float)).all() or (data[keys] % 1 != 0).any().any():
        raise ValueError("invalid identifiers, years or outcomes")
    data[keys] = data[keys].astype(int)
    units = data.groupby("county")
    years = sorted(data.year.unique())
    if (
        not years
        or years != list(range(years[0], years[-1] + 1))
        or data.duplicated(["county", "year"]).any()
        or (units.size() != len(years)).any()
    ):
        raise ValueError("expected a balanced annual panel without duplicate keys")
    if (units.state.nunique() != 1).any() or (
        data.groupby("state")["first"].nunique() != 1
    ).any():
        raise ValueError("county location or state policy timing changed")
    groups = set(data["first"])
    if 0 not in groups or len(groups) < 2 or not groups - {0} <= set(years[1:]):
        raise ValueError("require never-treated controls and a baseline per cohort")
    data["exposed"] = (data["first"] > 0) & (data.year >= data["first"])
    return data.sort_values(["county", "year"]).reset_index(drop=True)


def public(root: Path = Path("data/raw")) -> pd.DataFrame:
    """Cross-check all numeric county identifiers against the Census code file."""
    import rdata

    for name, digest in FILES.items():
        if sha256((root / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"source mismatch for {name}")
    with (root / "counties.txt").open(encoding="latin1") as stream:
        mapping = {int(r[1] + r[2]): int(r[1]) for r in csv.reader(stream)}
    rows = rdata.read_rda(root / "mpdta.rda")["mpdta"].rename(
        columns={"countyreal": "county", "first.treat": "first", "lemp": "y"}
    )
    rows["state"] = rows.county.map(mapping)
    if (
        len(rows) != 2500
        or rows.county.nunique() != 500
        or not (rows.treat == (rows["first"] > 0)).all()
        or rows.state.isna().any()
    ):
        raise ValueError("unexpected mpdta mapping or assignment")
    return validate(rows)


def simulate(seed: int, scenario: str = "parallel") -> pd.DataFrame:
    """Share random shocks across scenarios and change one assumption at a time."""
    if scenario not in ("parallel", "trend", "anticipation"):
        raise ValueError("unknown policy scenario")
    rng = np.random.default_rng(seed)
    state = np.repeat(np.arange(60), 4)
    first = np.repeat([0, 2003, 2005], 80)
    years = np.arange(2000, 2008)
    event = years - first[:, None]
    treated = first[:, None] > 0
    y = (
        rng.normal(5, 0.5, (240, 1))
        + rng.normal(0, 0.1, (1, 8))
        + rng.normal(0, 0.025, (60, 8))[state]
        + rng.normal(0, 0.03, (240, 8))
    )
    y += treated * np.maximum(event + 1, 0) * 0.03
    if scenario == "trend":
        y += treated * (years - 2000) * 0.02
    if scenario == "anticipation":
        y += (event == -1) * 0.04
    return pd.DataFrame(
        {
            "county": np.repeat(np.arange(240), 8),
            "state": np.repeat(state, 8),
            "year": np.tile(years, 240),
            "first": np.repeat(first, 8),
            "y": y.ravel(),
        }
    )
