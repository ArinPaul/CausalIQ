"""Verify that the frozen study definitions survive the JSON migration."""

import json
from hashlib import sha256
from pathlib import Path


def test_protocol_digests() -> None:
    """Reconstruct each original protocol from its title, sections and line breaks."""
    plans = sorted(Path("configs/protocols").glob("*-plan.json"))
    assert len(plans) == 6
    for path in plans:
        plan = json.loads(path.read_text(encoding="utf-8"))
        paragraphs = ["# " + plan["title"], *("\n".join(lines) for lines in plan["sections"])]
        original = "\n\n".join(paragraphs) + "\n"
        assert sha256(original.encode()).hexdigest() == plan["original_sha256"], path
