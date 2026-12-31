"""Exercise the persistence path with four fictional customers."""

from causaliq.contracts import Observation, Study
from causaliq.storage import database, load, store

FIXTURE = Study(
    (
        Observation("demo-01", 0, False),
        Observation("demo-02", 0, True),
        Observation("demo-03", 1, True),
        Observation("demo-04", 1, False),
    )
)


def main() -> None:
    """Commit and independently verify the synthetic fixture."""
    engine = database()
    with engine.begin() as connection:
        digest = store(connection, FIXTURE)
    with engine.connect() as connection:
        result = load(connection, digest)
    print(f"Verified {len(result.observations)} synthetic observations. SHA-256 {digest}")


if __name__ == "__main__":
    main()
