import shutil
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))


@pytest.fixture
def repo(tmp_path):
    """A copy of the template repo to change freely."""
    dest = tmp_path / "repo"
    shutil.copytree(REPO, dest, ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache"))
    return dest


def fill_brand(root: Path):
    """Replace every bracket in the brand forms and replies, like a finished intake would."""
    import re
    for rel in ["brand/voice.md", "brand/audience.md", "brand/pillars.md", "brand/words.md",
                "brand/visuals.md", "skills/engagement/templates/replies.md"]:
        p = root / rel
        t = p.read_text()
        t = re.sub(r"\[([^\[\]\n]*)\](?!\()", lambda m: (m.group(1).strip() or "filled") , t)
        p.write_text(t)
    pillars = root / "brand/pillars.md"
    t = pillars.read_text()
    t = re.sub(r"- Pillar 1: \S+%", "- Pillar 1: 40%", t)
    t = re.sub(r"- Pillar 2: \S+%", "- Pillar 2: 30%", t)
    t = re.sub(r"- Pillar 3: \S+%", "- Pillar 3: 30%", t)
    t = re.sub(r"- Pillar 4: \S+%", "- Pillar 4: 0%", t)
    pillars.write_text(t)
    kit = root / "brand/brand-kit.yaml"
    kit.write_text(re.sub(r"\[([^\[\]\n]*)\]", r"\1", kit.read_text()))
