# Copyright (c) 2026, owner named in LICENSE. All rights reserved. Not for resale. See LICENSE and NOTICE.
"""Where everything lives in the repo."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BRAND = ROOT / "brand"
CONFIG = ROOT / "config"
SKILLS = ROOT / "skills"
SETTINGS_FILE = CONFIG / "settings.yaml"
BRAND_KIT_FILE = BRAND / "brand-kit.yaml"
REPLIES_FILE = SKILLS / "engagement" / "templates" / "replies.md"
TODO_FILE = ROOT / "SETUP-TODO.md"

# The content library. Same 7 stages as the Google Drive folders in the README.
LIBRARY = ROOT / "library"
STAGES = {
    "research": "01-research",
    "ideas": "02-ideas",
    "drafts": "03-drafts",
    "review": "04-review",
    "approved": "05-approved",
    "posted": "06-posted",
    "reports": "07-reports",
}
STATE_FILE = LIBRARY / "state.json"


def stage_dir(stage: str, root: Path | None = None) -> Path:
    base = (root or ROOT) / "library"
    return base / STAGES[stage]
