# Copyright (c) 2026, owner named in LICENSE. All rights reserved. Not for resale. See LICENSE and NOTICE.
"""Reads settings.yaml and brand-kit.yaml.

The forms use [brackets] to mark values that still need filling in or confirming.
YAML reads `[3]` as a list holding 3 and "[09:00]" as text, so `value()` unwraps both.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

from . import paths

_BRACKETED = re.compile(r"^\[(.*)\]$")


def load_yaml(path: Path) -> dict:
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def value(v: Any) -> Any:
    """Unwrap a form value: [3] -> 3, "[09:00]" -> "09:00", "[board id]" -> "board id"."""
    if isinstance(v, list) and len(v) == 1 and not isinstance(v[0], (list, dict)):
        return value(v[0])
    if isinstance(v, str):
        m = _BRACKETED.match(v.strip())
        if m:
            return m.group(1)
    return v


def get(data: dict, dotted: str, default: Any = None) -> Any:
    cur: Any = data
    for part in dotted.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return default
        cur = cur[part]
    return value(cur)


class Settings:
    def __init__(self, root: Path | None = None):
        root = root or paths.ROOT
        self.root = root
        self.data = load_yaml(root / "config" / "settings.yaml")
        self.brand_kit = load_yaml(root / "brand" / "brand-kit.yaml")

    def get(self, dotted: str, default: Any = None) -> Any:
        return get(self.data, dotted, default)

    @property
    def timezone(self) -> str:
        return self.get("timezone", "America/New_York")

    @property
    def approval_required(self) -> bool:
        v = self.get("approval_required", True)
        return bool(v) if not isinstance(v, str) else v.strip().lower() != "false"

    @property
    def two_step_review(self) -> bool:
        """With approval on: the words are approved first, and only then are the pictures made."""
        v = self.get("two_step_review", False)
        return self.approval_required and (v is True or (isinstance(v, str) and v.strip().lower() == "true"))

    @property
    def test_mode(self) -> bool:
        v = self.get("test_mode", True)
        return v is True or (isinstance(v, str) and v.strip().lower() == "true")

    @property
    def storage(self) -> str:
        return str(self.get("storage", "repo")).strip().lower()

    def platform_on(self, name: str) -> bool:
        block = (self.data.get("platforms") or {}).get(name) or {}
        # "enabled" is the key. Older copies used "on", which YAML reads as the value True.
        v = value(block.get("enabled", block.get("on", block.get(True, False))))
        return v is True or (isinstance(v, str) and v.strip().lower() == "true")

    def platforms_on(self) -> list[str]:
        return [p for p in (self.data.get("platforms") or {}) if self.platform_on(p)]

    def posting_times(self, platform: str) -> list[str]:
        raw = (self.data.get("platforms", {}).get(platform, {}) or {}).get("posting_times") or []
        return [str(value(t)) for t in raw]

    def int_value(self, dotted: str, default: int = 0) -> int:
        try:
            return int(self.get(dotted, default))
        except (TypeError, ValueError):
            return default
