# Copyright (c) 2026, owner named in LICENSE. All rights reserved. Not for resale. See LICENSE and NOTICE.
"""Decides which skills are due today, in order, and why.

Both ways of running the agent use this list:
- Claude Code (CLAUDE.md) runs `python -m agent plan` and follows it.
- `python -m agent run` runs the same list with the Claude API.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from . import check, library, paths
from .config import Settings

ORDER = ["intake", "audience-voice", "research", "planning", "scripts",
         "video", "carousels", "static-posts", "pins", "stories",
         "quality-check", "posting", "reporting", "engagement"]

MEDIA_SKILL = {"reel": "video", "video": "video", "carousel": "carousels",
               "image": "static-posts", "pin": "pins", "story": "stories"}


@dataclass
class Step:
    skill: str
    why: str
    count: int = 0
    runs_with: str = "claude"   # "claude": Claude follows skills/<skill>/SKILL.md. "code": python -m agent post


@dataclass
class Plan:
    steps: list[Step]
    stopped: str = ""          # why the plan stops early, in plain words
    waiting_for_you: list[str] = None

    def to_json(self) -> str:
        return json.dumps({"steps": [asdict(s) for s in self.steps], "stopped": self.stopped,
                           "waiting_for_you": self.waiting_for_you or []}, indent=2)

    def to_text(self) -> str:
        lines = []
        if self.steps:
            lines.append("Due today, in this order:")
            for i, s in enumerate(self.steps, 1):
                how = "run `python -m agent post`" if s.runs_with == "code" else f"follow skills/{s.skill}/SKILL.md"
                lines.append(f"  {i}. {s.skill}: {s.why} ({how})")
        else:
            lines.append("Nothing is due right now.")
        if self.stopped:
            lines += ["", "Stopped early: " + self.stopped]
        if self.waiting_for_you:
            lines += ["", "Waiting for you:"] + [f"  - {w}" for w in self.waiting_for_you]
        return "\n".join(lines)


# ---- state: when each skill last ran ----

def load_state(root: Path) -> dict:
    f = root / "library" / "state.json"
    if f.exists():
        try:
            return json.loads(f.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}
    return {}


def mark_ran(skill: str, root: Path | None = None, when: datetime | None = None) -> None:
    root = root or paths.ROOT
    f = root / "library" / "state.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    st = load_state(root)
    st.setdefault("last_run", {})[skill] = (when or datetime.now(timezone.utc)).isoformat(timespec="seconds")
    f.write_text(json.dumps(st, indent=2) + "\n", encoding="utf-8")


def _days_since(st: dict, skill: str, now: datetime) -> float | None:
    raw = (st.get("last_run") or {}).get(skill)
    if not raw:
        return None
    return (now - datetime.fromisoformat(raw)).total_seconds() / 86400


def _has_media(pkg: library.Package) -> bool:
    return any(p.exists() for p in pkg.media_paths())


def make_plan(root: Path | None = None, now: datetime | None = None) -> Plan:
    root = root or paths.ROOT
    now = now or datetime.now(timezone.utc)
    s = Settings(root)
    st = load_state(root)
    steps: list[Step] = []
    waiting: list[str] = []

    # 1. intake: the brand has to be set up before anything is made.
    rep = check.run_check(root, env={})
    brand_blanks = [b for b in rep.blanks if b.file.startswith("brand/")]
    if brand_blanks:
        answers = root / "library" / "01-research" / "intake-answers.md"
        if answers.exists():
            steps.append(Step("intake", f"{len(brand_blanks)} brand form blanks can be filled from the intake answers"))
            return Plan(steps, "the rest waits until intake has filled in the brand forms", waiting)
        return Plan([], f"the brand forms still have {len(brand_blanks)} blanks. Fill them in "
                    "(see SETUP-TODO.md) or save the brand's answers to the intake form as "
                    "library/01-research/intake-answers.md, and the agent will fill them in.", waiting)

    # 2. audience-voice
    bank = root / "brand" / "phrase-bank.md"
    refresh = s.int_value("audience_voice.refresh_every_days", 30)
    if not bank.exists():
        steps.append(Step("audience-voice", "there's no phrase bank yet"))
    elif (now - datetime.fromtimestamp(bank.stat().st_mtime, timezone.utc)).days >= refresh:
        steps.append(Step("audience-voice", f"the phrase bank is older than {refresh} days"))

    # 3. research: weekly
    since = _days_since(st, "research", now)
    ideas = library.list_packages("ideas", root)
    unplanned = [p for p in ideas if not p.data.get("planned_date")]
    if since is None or since >= 7:
        steps.append(Step("research", "it hasn't run this week" if since is not None else "it has never run"))
    elif not ideas:
        steps.append(Step("research", "there are no ideas left in 02-ideas"))

    # 4. planning: after research, or when nothing is planned for the next 7 days
    plan_since = _days_since(st, "planning", now)
    soon = [p for p in library.all_packages(root)
            if p.data.get("planned_date") and p.stage in ("ideas", "drafts", "review", "approved")]
    research_due = any(x.skill == "research" for x in steps)
    if research_due or plan_since is None or (since is not None and plan_since > since) or not soon:
        steps.append(Step("planning", "new research needs a calendar" if research_due else "nothing is planned for the coming week"))

    # 5. scripts: planned ideas without words yet
    to_script = [p for p in ideas if p.data.get("planned_date")]
    if to_script:
        steps.append(Step("scripts", f"{len(to_script)} planned posts need their words", len(to_script)))

    # 6. media
    drafts = library.list_packages("drafts", root)
    need: dict[str, int] = {}
    two_step = Settings(root).two_step_review
    for p in drafts:
        fmt = p.data.get("format", "")
        skill = MEDIA_SKILL.get(fmt)
        # In a two-step review, pictures are made only after the words are approved.
        if skill and not _has_media(p) and (not two_step or p.data.get("status") == "copy_approved"):
            need[skill] = need.get(skill, 0) + 1
    for skill in ("video", "carousels", "static-posts", "pins", "stories"):
        if need.get(skill):
            steps.append(Step(skill, f"{need[skill]} drafts need their media", need[skill]))

    # 7. quality-check: drafts that are complete
    def _ready(p):
        no_media = MEDIA_SKILL.get(p.data.get("format", "")) is None
        if p.data.get("status") == "draft":
            return two_step or no_media or _has_media(p)     # two-step: check the words alone first
        return two_step and p.data.get("status") == "copy_approved" and (no_media or _has_media(p))
    ready = [p for p in drafts if _ready(p)]
    if ready or to_script or need:
        steps.append(Step("quality-check", f"{len(ready)} drafts are ready to check" if ready
                          else "drafts made today will need checking", len(ready)))

    # 8. approval gate
    review = library.list_packages("review", root)
    if review:
        words = sum(1 for p in review if p.data.get("status") == "copy_review")
        what = (f"{words} need a yes on their words and {len(review) - words} on the finished post"
                if words else f"{len(review)} posts need a yes or a fix")
        waiting.append(f"In library/04-review, {what} "
                       "(approve with `python -m agent approve <post id>`, or `--all`).")

    # 9. posting: deterministic code
    approved = library.list_packages("approved", root)
    if approved:
        steps.append(Step("posting", f"{len(approved)} approved posts to hand to Facebook's scheduler",
                          len(approved), runs_with="code"))

    # 10. reporting: weekly
    rs = _days_since(st, "reporting", now)
    if library.list_packages("posted", root) and (rs is None or rs >= 7):
        steps.append(Step("reporting", "a week has passed since the last report" if rs is not None else "posts are live and there's no report yet"))

    # 11. engagement: daily once anything is live
    es = _days_since(st, "engagement", now)
    if library.list_packages("posted", root) and (es is None or es >= 1):
        steps.append(Step("engagement", "comments and messages are checked every day"))

    order = {k: i for i, k in enumerate(ORDER)}
    steps.sort(key=lambda x: order[x.skill])
    return Plan(steps, "", waiting)
