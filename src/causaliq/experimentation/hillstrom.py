"""Pinned Hillstrom archive. Read only assignment until partitions are fixed."""

from hashlib import sha256
from pathlib import Path

import pandas as pd

from causaliq.simulation import partition

ARCHIVE = Path("data/raw/hillstrom.csv.gz")
DIGEST = "bab6578f60db5d792f1c2372c502f029152a5249cf5ea84390f3b7f885d7234f"
EXPECTED_ROWS = 64000
ARMS = ("No E-Mail", "Mens E-Mail", "Womens E-Mail")
BASELINE = [
    "recency",
    "history",
    "mens",
    "womens",
    "newbie",
    "history_segment",
    "zip_code",
    "channel",
]


def cohort(path: Path = ARCHIVE) -> tuple[pd.DataFrame, dict[str, int]]:
    """Hash zero-based source positions and skip all final and third-arm outcome rows."""
    if sha256(path.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Hillstrom archive checksum mismatch")
    arms = pd.read_csv(path, usecols=["segment"])["segment"]
    sizes = {a: int((arms == a).sum()) for a in ARMS}
    if (
        sum(sizes.values()) != len(arms)
        or len(arms) != EXPECTED_ROWS
        or not min(sizes.values())
    ):
        raise ValueError("unexpected Hillstrom assignment data")
    keep = [
        i
        for i, arm in enumerate(arms)
        if arm in ARMS[:2] and partition(f"{DIGEST}:{i}") != "final"
    ]
    skip = set(range(len(arms))) - set(keep)
    rows = pd.read_csv(
        path,
        skiprows=[i + 1 for i in skip],
        usecols=[*BASELINE, "segment", "visit", "conversion", "spend"],
    )
    if rows.segment.tolist() != arms.iloc[keep].tolist():
        raise ValueError("cohort alignment failed")
    rows.index = pd.Index(keep, name="source_position")
    return rows.rename(columns={"conversion": "converted"}).assign(
        assignment=(rows.segment == ARMS[1]).astype(int)
    ), sizes
