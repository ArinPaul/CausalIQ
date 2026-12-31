"""Build an outcome-blind scoring snapshot, then evaluate once with an explicit digest."""

import argparse
import json
import platform
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

from causaliq.experimentation.hillstrom import ARCHIVE, ARMS, BASELINE, DIGEST, cohort
from causaliq.simulation import partition
from causaliq.uplift.models import predict, synthetic, tie_keys
from causaliq.uplift.policy import BASE, Record, evaluate, gain, select, synthetic_metrics

ROOT = Path("artifacts/uplift")
DEV = "5c4ba7d562a7842608996780bb5bdf12b6870a7abe3504a63cd1cf29e340ebc4"


def digest(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def provenance() -> Record:
    files = [
        *Path(__file__).parent.glob("*.py"),
        Path("configs/protocols/uplift-plan.json"),
        Path("studies/uplift/uv.lock"),
        Path("src/causaliq/simulation.py"),
        Path("src/causaliq/experimentation/hillstrom.py"),
    ]
    return {
        "code": {p.name: digest(p) for p in files},
        "source": DIGEST,
        "python": platform.python_version(),
        "hardware": platform.machine(),
        "versions": {
            k: version(k) for k in ("scikit-learn", "econml", "numpy", "pandas", "scipy")
        },
    }


def split(i: int) -> str:
    return partition(f"{DIGEST}:{i}")


def final_features() -> pd.DataFrame:
    """Restrict archive access to baseline columns and segment before the seal."""
    if digest(ARCHIVE) != DIGEST:
        raise ValueError("archive mismatch")
    x = pd.read_csv(ARCHIVE, usecols=[*BASELINE, "segment"])
    return x.loc[x.segment.isin(ARMS[:2]) & (x.index.map(split) == "final"), BASELINE]


def save(path: Path, obj: Record) -> None:
    path.write_text(json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n")


def prepare(root: Path) -> None:
    """Freeze validation-selected scores and metadata, never reading final labels."""
    if (root / "seal.json").exists():
        raise FileExistsError("a frozen study already exists")
    root.mkdir(parents=True, exist_ok=True)
    trials = []
    for seed in range(7101, 7111):
        train, test, truth = synthetic(seed)
        scores, times = predict(train, test, seed)
        trials.append(
            {
                "seed": seed,
                "metrics": synthetic_metrics(scores, tie_keys(test.index), truth),
                "seconds": times,
            }
        )
    rows, _ = cohort()
    if sha256(rows.to_csv().encode()).hexdigest() != DEV:
        raise ValueError("Phase 3A development mismatch")
    train = rows.loc[rows.index.map(split) == "train", [*BASELINE, "assignment", "converted"]]
    val = rows.loc[rows.index.map(split) == "validation"]
    final = final_features()
    if len(final) != 8468 or len(train) + len(val) != len(rows):
        raise ValueError("partition mismatch")
    x = pd.concat([val[BASELINE], final], verify_integrity=True)
    scores, times = predict(train, x)
    valid = {name: v[: len(val)] for name, v in scores.items()}
    contrast = gain(val.assignment.to_numpy(float), val.converted.to_numpy(float))
    winner, values = select(valid, tie_keys(val.index), contrast)
    path = root / "predictions.npz"
    np.savez(
        path,
        positions=final.index.to_numpy(),
        uplift=scores[winner][len(val) :],
        response=scores["response"][len(val) :],
    )
    save(
        root / "development.json",
        {"trials": trials, "historical_seconds": times, "score_bytes": path.stat().st_size},
    )
    save(
        root / "seal.json",
        {
            "provenance": provenance(),
            "economics": BASE,
            "winner": winner,
            "model_seed": 7100,
            "validation_gain": values,
            "comparator": "expected random",
            "training_n": len(train),
            "validation_n": len(val),
            "final_n": len(final),
            "dev_digest": DEV,
            "development": digest(root / "development.json"),
            "scores": digest(path),
        },
    )
    print("Frozen", winner, values, digest(root / "seal.json"))


def verify(root: Path, seal: str) -> Record:
    """Reject a change to inputs, model predictions, plan or scoring code."""
    path = root / "seal.json"
    if seal != digest(path):
        raise ValueError("seal mismatch")
    spec: Record = json.loads(path.read_text())
    if (
        spec["provenance"] != provenance()
        or spec["economics"] != BASE
        or spec["scores"] != digest(root / "predictions.npz")
        or spec["development"] != digest(root / "development.json")
    ):
        raise ValueError("frozen inputs changed")
    return spec


def score(root: Path, seal: str) -> None:
    """Consume the sealed evaluation once. Later report rendering uses aggregates only."""
    spec = verify(root, seal)
    x = final_features()
    with np.load(root / "predictions.npz", allow_pickle=False) as data:
        if not np.array_equal(data["positions"], x.index):
            raise ValueError("frozen order changed")
        scores = {k: data[k] for k in ("uplift", "response")}
    with (root / "opened").open("x") as marker:
        marker.write(seal)
    start = perf_counter()
    positions = set(x.index)
    labels = pd.read_csv(
        ARCHIVE,
        usecols=["segment", "conversion"],
        skiprows=lambda i: i > 0 and i - 1 not in positions,
    )
    if not labels.segment.isin(ARMS[:2]).all():
        raise ValueError("unexpected treatment")
    result = evaluate(
        x,
        np.asarray(labels.segment == ARMS[1], dtype=np.float64),
        labels.conversion.to_numpy(float),
        scores,
        int(BASE["draws"]),
    )
    save(
        root / "final.json",
        {
            "seal": seal,
            "winner": spec["winner"],
            "result": result,
            "seconds": perf_counter() - start,
        },
    )
    print(result["decision"], result["policies"], result["health"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--score")
    args = parser.parse_args()
    if args.score:
        score(ROOT, args.score)
    else:
        prepare(ROOT)
