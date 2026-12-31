# Copyright (c) 2026, owner named in LICENSE. All rights reserved. Not for resale. See LICENSE and NOTICE.
"""The content library: one folder per stage, one folder per post package.

library/
  01-research/   research notes, plans, calendars, intake answers
  02-ideas/      packages with status "idea"
  03-drafts/     packages with status "draft"
  04-review/     packages with status "needs_review" (waiting for a person)
  05-approved/   packages with status "approved" (waiting to be scheduled)
  06-posted/     packages with status "scheduled" or "posted"
  07-reports/    weekly reports and learnings.json

Each package is a folder named YYYY-MM-DD_platform_format_short-title holding
post.json and its media files (see skills/README.md).
"""
from __future__ import annotations

import hashlib
import json
import shutil
from dataclasses import dataclass
from pathlib import Path

from . import paths

# The fields that make up what the audience sees. If any of these change after
# approval, the approval no longer counts and the post goes back for review.
CONTENT_FIELDS = (
    "platform", "format", "hook", "script", "slides", "caption", "hashtags",
    "cta", "title", "description", "link", "media", "alt_text",
)


@dataclass
class Package:
    folder: Path
    data: dict

    @property
    def id(self) -> str:
        return self.data.get("id") or self.folder.name

    @property
    def status(self) -> str:
        return self.data.get("status", "")

    @property
    def stage(self) -> str:
        for key, name in paths.STAGES.items():
            if self.folder.parent.name == name:
                return key
        return ""

    def media_paths(self) -> list[Path]:
        out = []
        for m in self.data.get("media") or []:
            name = m.get("file") if isinstance(m, dict) else m
            if name:
                out.append(self.folder / name)
        return out

    def save(self) -> None:
        (self.folder / "post.json").write_text(
            json.dumps(self.data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )


def library_root(root: Path | None = None) -> Path:
    return (root or paths.ROOT) / "library"


def ensure_library(root: Path | None = None) -> None:
    for stage in paths.STAGES:
        paths.stage_dir(stage, root).mkdir(parents=True, exist_ok=True)


def list_packages(stage: str, root: Path | None = None) -> list[Package]:
    d = paths.stage_dir(stage, root)
    if not d.exists():
        return []
    out = []
    for f in sorted(d.iterdir()):
        pj = f / "post.json"
        if f.is_dir() and pj.exists():
            try:
                out.append(Package(f, json.loads(pj.read_text(encoding="utf-8"))))
            except json.JSONDecodeError:
                # A broken post.json is reported by `check`, not silently skipped.
                out.append(Package(f, {"id": f.name, "status": "broken"}))
    return out


def all_packages(root: Path | None = None) -> list[Package]:
    out: list[Package] = []
    for stage in paths.STAGES:
        out.extend(list_packages(stage, root))
    return out


def find(package_id: str, root: Path | None = None) -> Package | None:
    for p in all_packages(root):
        if p.id == package_id or p.folder.name == package_id:
            return p
    return None


def move(pkg: Package, stage: str, root: Path | None = None) -> Package:
    dest_dir = paths.stage_dir(stage, root)
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / pkg.folder.name
    if dest != pkg.folder:
        shutil.move(str(pkg.folder), str(dest))
        pkg.folder = dest
    return pkg


def content_hash(data: dict) -> str:
    """A fingerprint of what the audience will see."""
    picked = {k: data.get(k) for k in CONTENT_FIELDS}
    blob = json.dumps(picked, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()[:16]


def approve(pkg: Package, by: str = "", root: Path | None = None) -> Package:
    """Mark a package approved and tie the approval to its current content."""
    pkg.data["status"] = "approved"
    pkg.data.setdefault("checks", {})
    pkg.data["approval"] = {"by": by, "content_hash": content_hash(pkg.data)}
    pkg.save()
    return move(pkg, "approved", root)


def approval_still_valid(pkg: Package) -> bool:
    appr = pkg.data.get("approval") or {}
    return pkg.status == "approved" and appr.get("content_hash") == content_hash(pkg.data)


def write_review_sheet(root: Path | None = None) -> Path:
    """Writes library/04-review/REVIEW.md: every post waiting for a yes, in one readable page."""
    root = root or paths.ROOT
    review = list_packages("review", root)
    lines = ["# Posts waiting for your yes", ""]
    if not review:
        lines.append("Nothing is waiting right now.")
    else:
        lines += [f"{len(review)} posts. To approve, go to **Actions → Approve posts → Run workflow** and type "
                  "the post IDs (or `all`). To change one, edit its `post.json` first; to drop one, delete its folder.", ""]
    for p in review:
        d = p.data
        lines += [f"## {p.id}", "",
                  f"- **Where and when:** {d.get('platform', '?')} {d.get('format', '?')}, "
                  f"{d.get('scheduled_time') or d.get('planned_date') or 'no date yet'}",
                  f"- **Pillar and goal:** {d.get('pillar', '?')}, {d.get('goal', '?')}"]
        note = (d.get("checks") or {}).get("posting") or (d.get("checks") or {}).get("summary")
        if note:
            lines.append(f"- **Note:** {note}")
        lines.append(f"- **To change it:** edit `{p.folder.name}/post.json`")
        lines += ["", "> " + (d.get("caption") or d.get("hook") or "(no caption yet)").replace("\n", "\n> "), ""]
        # Show the graphics right on the page, in order.
        for m in d.get("media") or []:
            name = m.get("file", "") if isinstance(m, dict) else m
            if name and Path(name).suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
                lines.append(f"![{name}]({p.folder.name}/{name})")
            elif name:
                lines.append(f"- Video: [{name}]({p.folder.name}/{name})")
        for c in d.get("credits") or []:
            if isinstance(c, dict) and c.get("source") == "pexels":
                lines.append(f"- Photo by [{c.get('photographer') or 'unknown'}]({c.get('page') or 'https://www.pexels.com'}) "
                             "on [Pexels](https://www.pexels.com)")
        lines.append("")
    f = paths.stage_dir("review", root) / "REVIEW.md"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return f
