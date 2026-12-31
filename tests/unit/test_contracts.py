"""Exercise validation and snapshot identity without PostgreSQL."""

import pytest

from causaliq.contracts import Observation, Study
from causaliq.demo import FIXTURE


@pytest.mark.parametrize("value", [-1, 2, True])
def test_assignment_must_be_binary_integer(value: int) -> None:
    with pytest.raises(ValueError, match="assignment"):
        Observation("id", value, False)


def test_invalid_customer_and_conversion() -> None:
    with pytest.raises(ValueError, match="customer_id"):
        Observation(" ", 0, True)
    with pytest.raises(ValueError, match="converted"):
        Observation("id", 1, None)  # type: ignore[arg-type]


def test_requires_unique_customers() -> None:
    with pytest.raises(ValueError, match="duplicate"):
        Study((Observation("a", 0, False), Observation("a", 1, True)))
    with pytest.raises(ValueError, match="nonempty"):
        Study(())


def test_content_identity() -> None:
    assert Study(FIXTURE.observations[::-1]).digest == FIXTURE.digest
    changed = (Observation("demo-01", 0, True), *FIXTURE.observations[1:])
    assert Study(changed).digest != FIXTURE.digest
