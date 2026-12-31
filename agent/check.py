# Copyright (c) 2026, owner named in LICENSE. All rights reserved. Not for resale. See LICENSE and NOTICE.
"""Setup check: lists everything still blank, in plain words, and writes SETUP-TODO.md.

A blank is anything still in [brackets] in the brand forms, the settings file or the
approved replies. Brackets that hold a starting value, like [3] or [09:00], are listed
separately as "confirm or change", because the agent can already run with them.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from . import paths
from .config import Settings, value

_PLACEHOLDER = re.compile(r"\[([^\[\]\n]*)\](?!\()")
_DEFAULT_VALUE = re.compile(r"^(true|false|\d+(\.\d+)?|\d{1,2}:\d{2})$", re.I)

# Plain-words description of each form, in the order to fill them in.
FORMS = [
    ("brand/brand-kit.yaml", "Brand basics", "The brand's name, links, handles, colors, fonts and logo file names. The code reads these exact values."),
    ("brand/voice.md", "How the brand sounds", "What the brand does, its personality, how it talks, real captions, calls to action and hashtags."),
    ("brand/audience.md", "Who the posts are for", "The people the brand wants to reach: who they are, what they want, what they struggle with, what they ask."),
    ("brand/pillars.md", "What the brand posts about", "3 or 4 main themes, and what percent of posts each one gets. The percents must add up to 100."),
    ("brand/words.md", "Words to use and avoid", "Exact spellings, words never to use, promises the brand can't make, names never to mention."),
    ("brand/visuals.md", "How the posts look", "The style of photos and graphics, text on images, logo rules and music."),
    ("skills/engagement/templates/replies.md", "Approved answers to comments", "The answers the agent is allowed to give when people ask common questions."),
    ("config/settings.yaml", "Agent settings", "Which platforms are on, how often to post, posting times, and other limits."),
]

# Keys the agent needs before it can post, per platform that is turned on.
SECRETS_BY_PLATFORM = {
    "facebook": [
        ("FACEBOOK_PAGE_ID", "the number that identifies the Facebook Page"),
        ("META_PAGE_ACCESS_TOKEN", "the long-lived Page access token that lets the agent schedule posts"),
    ],
    "instagram": [
        ("META_PAGE_ACCESS_TOKEN", "the Page token (Instagram posts go through the linked Page)"),
        ("INSTAGRAM_BUSINESS_ACCOUNT_ID", "the Instagram Business account linked to the Page"),
    ],
    "pinterest": [("PINTEREST_ACCESS_TOKEN", "the Pinterest app token")],
}
CLAUDE_SECRETS = ("CLAUDE_CODE_OAUTH_TOKEN", "ANTHROPIC_API_KEY")


@dataclass
class Blank:
    file: str
    line: int
    section: str
    text: str          # the whole line, trimmed
    placeholder: str   # what's inside the brackets


@dataclass
class Report:
    blanks: list[Blank] = field(default_factory=list)
    defaults: list[Blank] = field(default_factory=list)
    missing_files: list[str] = field(default_factory=list)
    missing_secrets: list[tuple[str, str]] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    claude_key_found: bool = False
    secrets_checked: bool = True

    @property
    def ready(self) -> bool:
        return not (self.blanks or self.missing_files or self.problems)


# ---------- scanning ----------

def _scan_markdown(rel: str, text: str) -> list[Blank]:
    out, section, in_code = [], "", False
    for n, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if s.startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        if s.startswith("#"):
            section = s.lstrip("#").strip()
            continue
        for m in _PLACEHOLDER.finditer(line):
            inner = m.group(1)
            # "| [Question] | [answer] |" tables and "- [ ]" items are both blanks.
            out.append(Blank(rel, n, section, s, inner.strip()))
    return out


def _yaml_path(stack: list[tuple[int, str]], indent: int, key: str) -> str:
    while stack and stack[-1][0] >= indent:
        stack.pop()
    stack.append((indent, key))
    return ".".join(k for _, k in stack)


def _scan_yaml(rel: str, text: str) -> list[Blank]:
    out: list[Blank] = []
    stack: list[tuple[int, str]] = []
    key_re = re.compile(r'^(\s*)(?:"([^"]+)"|([A-Za-z0-9_\-]+))\s*:')
    for n, line in enumerate(text.splitlines(), 1):
        code = line.split(" #", 1)[0] if not line.lstrip().startswith("#") else ""
        if not code.strip():
            continue
        m = key_re.match(code)
        path = ""
        if m:
            path = _yaml_path(stack, len(m.group(1)), m.group(2) or m.group(3))
        elif stack:
            path = ".".join(k for _, k in stack)
        for pm in _PLACEHOLDER.finditer(code):
            inner = pm.group(1).strip().strip('"')
            if not inner:          # [] is an empty list, not a blank
                continue
            out.append(Blank(rel, n, path, code.strip(), inner))
    return out


def scan_file(root: Path, rel: str) -> list[Blank]:
    p = root / rel
    if not p.exists():
        return []
    text = p.read_text(encoding="utf-8")
    return _scan_yaml(rel, text) if rel.endswith((".yaml", ".yml")) else _scan_markdown(rel, text)


# ---------- what matters for this brand ----------

def _needs_reels(s: Settings) -> bool:
    for p in s.platforms_on():
        ppw = s.data["platforms"][p].get("posts_per_week") or {}
        if isinstance(ppw, dict) and any(int(value(ppw.get(k, 0)) or 0) for k in ("reel", "video") if str(value(ppw.get(k, 0))).isdigit()):
            return True
        if p == "youtube":
            return True
    return False


def _relevant(b: Blank, s: Settings) -> bool:
    if b.file == "config/settings.yaml":
        parts = b.section.split(".")
        if parts[0] == "platforms" and len(parts) > 1 and not s.platform_on(parts[1]):
            return False
        if parts[0] == "google_drive" and s.storage != "drive":
            return False
        if parts[0] == "media_storage" and not (s.platform_on("instagram") or s.platform_on("pinterest")):
            return False
        if parts[0] == "video_editor" and not _needs_reels(s):
            return False
    if b.file == "brand/brand-kit.yaml":
        parts = b.section.split(".")
        if parts[0] == "handles" and len(parts) > 1 and not s.platform_on(parts[1]):
            return False
    if b.file == "brand/pillars.md" and "(optional)" in b.section:
        return False
    if b.file == "brand/pillars.md" and b.section == "Content mix" and "Pillar 4" in b.text:
        return False
    return True


def run_check(root: Path | None = None, env: dict | None = None) -> Report:
    root = root or paths.ROOT
    env = os.environ if env is None else env
    s = Settings(root)
    r = Report()

    for rel, _, _ in FORMS:
        if not (root / rel).exists():
            r.missing_files.append(f"{rel} is missing")
            continue
        for b in scan_file(root, rel):
            if not _relevant(b, s):
                continue
            is_default = rel.endswith(".yaml") and _DEFAULT_VALUE.match(b.placeholder)
            (r.defaults if is_default else r.blanks).append(b)

    # Files the brand kit points to.
    kit = s.brand_kit
    for key in ("main", "on_dark", "icon"):
        f = value((kit.get("logo") or {}).get(key))
        if f and "[" not in str(f) and not (root / "brand" / str(f)).exists():
            r.missing_files.append(f"brand/{f} (logo: {key}) isn't in the brand folder yet")
    for key in ("heading", "body"):
        f = value(((kit.get("fonts") or {}).get(key) or {}).get("file"))
        if f and "[" not in str(f) and not (root / "brand" / str(f)).exists():
            r.missing_files.append(f"brand/{f} ({key} font) isn't in the brand folder yet")

    # Pillar mix must add to 100 once filled in.
    pillars = root / "brand" / "pillars.md"
    if pillars.exists():
        nums = re.findall(r"^- Pillar \d: (\d+)%", pillars.read_text(encoding="utf-8"), re.M)
        if nums and sum(map(int, nums)) != 100:
            r.problems.append(f"The content mix in brand/pillars.md adds up to {sum(map(int, nums))}%, not 100%.")

    if not s.platforms_on():
        r.problems.append("No platform is turned on in config/settings.yaml (set `on: true` for at least one).")

    # Keys. Only names are checked here, never values.
    r.secrets_checked = env.get("GITHUB_ACTIONS") == "true" or any(k in env for k in CLAUDE_SECRETS)
    r.claude_key_found = any(env.get(k) for k in CLAUDE_SECRETS)
    seen = set()
    for p in s.platforms_on():
        for name, why in SECRETS_BY_PLATFORM.get(p, []):
            if name not in seen and not env.get(name):
                seen.add(name)
                r.missing_secrets.append((name, why))
    # The weekly Drive copy, when it's turned on.
    from .drive import SECRETS as DRIVE_SECRETS, DriveError, drive_settings
    try:
        ds = drive_settings(s)
    except DriveError as e:
        r.problems.append(f"review_copy → google_drive → folder_id in config/settings.yaml: {e}")
    else:
        if ds.enabled:
            for name in DRIVE_SECRETS:
                if name not in seen and not env.get(name):
                    seen.add(name)
                    r.missing_secrets.append((name, "one of the 3 Google keys for the weekly Drive copy "
                                                    "(`python -m agent google-token` makes them)"))
    em = s.get("review_copy.email.enabled", False)
    if em is True or str(em).strip().lower() == "true":
        for name in (*DRIVE_SECRETS, "REVIEW_EMAIL_TO"):
            if name not in seen and not env.get(name):
                seen.add(name)
                r.missing_secrets.append((name, "who gets the review emails (one address, or several with commas)"
                                          if name == "REVIEW_EMAIL_TO" else
                                          "one of the 3 Google keys (`python -m agent google-token` makes them)"))
    pex = s.get("photos.pexels.enabled", False)
    if (pex is True or str(pex).strip().lower() == "true") and "PEXELS_API_KEY" not in seen and not env.get("PEXELS_API_KEY"):
        seen.add("PEXELS_API_KEY")
        r.missing_secrets.append(("PEXELS_API_KEY", "the free Pexels key the agent uses to find stock photos"))
    return r


# ---------- writing it out ----------

def _friendly(section: str) -> str:
    """platforms.instagram.posts_per_week -> platforms → instagram → posts per week"""
    return " → ".join(part.replace("_", " ") for part in section.split(".")) if section else "top of the file"


def _describe(b: Blank) -> str:
    ph = b.placeholder
    if ph in ("", " "):
        what = "add one" if b.text.startswith("-") else "fill this in"
    elif b.file.endswith(".yaml"):
        what = f"replace `[{ph}]` with the real value"
    elif ph.lower().startswith("e.g."):
        what = "write your own (for example: " + ph[4:].strip() + ")"
    elif "/" in ph and len(ph) < 40:
        what = "pick one: " + ph
    else:
        what = ph
    line = b.text if len(b.text) <= 90 else b.text[:87] + "..."
    return f"- [ ] **{_friendly(b.section)}** (line {b.line}): {what}  \n  `{line}`"


def to_markdown(r: Report) -> str:
    out = ["# Setup to-do list", "",
           "Made by `python -m agent check`. Run it again any time: it rewrites this file "
           "from what's still blank, so ticking boxes here does nothing. Fill in the files instead.", "",
           "**How to fill in a blank:** replace the brackets and everything inside them with the real answer. "
           "For example, `- Tone: [e.g. warm, direct, playful]` becomes `- Tone: friendly and direct`.", ""]
    if r.ready and not r.missing_secrets:
        out += ["**Everything is filled in.** The agent can run.", ""]
    else:
        out += [f"**Still to fill in: {len(r.blanks)} blanks"
                + (f", {len(r.missing_files)} files" if r.missing_files else "")
                + (f", {len(r.missing_secrets)} keys" if r.missing_secrets else "") + ".**", ""]
    step = 1
    by_file: dict[str, list[Blank]] = {}
    for b in r.blanks:
        by_file.setdefault(b.file, []).append(b)
    for rel, title, about in FORMS:
        items = by_file.get(rel)
        if not items:
            continue
        out += [f"## Step {step}: {title}", "", f"Open `{rel}`. {about}", ""]
        out += [_describe(b) for b in items] + [""]
        step += 1
    if r.missing_files:
        out += [f"## Step {step}: Add these files", ""]
        out += [f"- [ ] {m}" for m in r.missing_files] + [""]
        step += 1
    if r.problems:
        out += [f"## Step {step}: Fix these", ""]
        out += [f"- [ ] {p}" for p in r.problems] + [""]
        step += 1
    if r.missing_secrets:
        out += [f"## Step {step}: Add these keys to GitHub Secrets", "",
                "In the brand's repo: **Settings → Secrets and variables → Actions → New repository secret**. "
                "Use the exact name. Never paste a key into a file. How to get each one is in `docs/START-HERE.md`.", ""]
        out += [f"- [ ] `{n}`: {why}" for n, why in r.missing_secrets]
        if not r.claude_key_found:
            out.append("- [ ] `CLAUDE_CODE_OAUTH_TOKEN`: lets the agent run on the Claude account's plan (or `ANTHROPIC_API_KEY` to pay per use instead)")
        out += [""]
        if not r.secrets_checked:
            out += ["_Keys are checked for real only when this runs inside GitHub Actions. Run here, it can't see them, so they're all listed._", ""]
        step += 1
    if r.defaults:
        out += [f"## Step {step}: Confirm or change these starting values", "",
                "These already have a value the agent can use. Keep it or type a new one, then take the brackets off.", ""]
        out += [f"- [ ] **{_friendly(b.section)}** (`{b.file}` line {b.line}): starts at {b.placeholder}" for b in r.defaults]
        out += [""]
    return "\n".join(out).rstrip() + "\n"


def summary(r: Report) -> str:
    if r.ready and not r.missing_secrets:
        return "Setup check: everything is filled in."
    parts = [f"{len(r.blanks)} blanks to fill in"]
    if r.missing_files:
        parts.append(f"{len(r.missing_files)} files to add")
    if r.problems:
        parts.append(f"{len(r.problems)} things to fix")
    if r.missing_secrets:
        parts.append(f"{len(r.missing_secrets)} keys to add")
    if r.defaults:
        parts.append(f"{len(r.defaults)} starting values to confirm")
    return "Setup check: " + ", ".join(parts) + ". The full list is in SETUP-TODO.md."


def main(write: bool = True, root: Path | None = None) -> int:
    root = root or paths.ROOT
    r = run_check(root)
    if write:
        (root / "SETUP-TODO.md").write_text(to_markdown(r), encoding="utf-8")
    print(summary(r))
    return 0 if r.ready else 1
