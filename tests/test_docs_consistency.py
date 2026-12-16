"""README's cross-references must point at content that actually exists.

Issue #14: the Status section of README.md tells readers that PROGRESS.md
documents the project's known limitations, but PROGRESS.md never mentions
limitations at all.
"""

import re
from pathlib import Path

ROOT = Path(__file__).parents[1]
README = (ROOT / "README.md").read_text()
PROGRESS = (ROOT / "PROGRESS.md").read_text()


def test_readme_does_not_promise_known_limitations_progress_md_lacks():
    status_match = re.search(r"## Status\n(.*?)(\n## |\Z)", README, re.DOTALL)
    assert status_match, "README.md has no '## Status' section to check"
    status_section = status_match.group(1)

    if "PROGRESS.md" in status_section and re.search(
        r"known limitations", status_section, re.IGNORECASE
    ):
        assert re.search(r"limitation", PROGRESS, re.IGNORECASE), (
            "README's Status section claims PROGRESS.md documents known "
            "limitations, but PROGRESS.md has no 'limitation' content"
        )
