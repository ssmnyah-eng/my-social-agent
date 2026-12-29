# Copyright (c) 2026, owner named in LICENSE. All rights reserved. Not for resale. See LICENSE and NOTICE.
"""Posting step: hands approved Facebook posts to Facebook's scheduler.

Safety rules, in code and not only in the skill:
- Nothing goes out unless its status is "approved".
- If approval is required, the approval must match the post as it is now. A post that
  changed after it was approved goes back to 04-review.
- A post that already has a Facebook post ID is never sent again.
- A post that uses a word from the "never" lists in brand/words.md goes back to 04-review.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from . import library, paths
from .config import Settings
from .facebook import FacebookError, FacebookPage

IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}
VIDEO_EXT = {".mp4", ".mov", ".m4v"}
NEEDS_MEDIA = {"reel": "video", "video": "video", "image": "image", "carousel": "images", "story": "images", "pin": "image"}
NEVER_SECTIONS = ("Words to never use", "Claims that are not allowed", "Names never to mention")


def banned_terms(root: Path) -> list[str]:
    f = root / "brand" / "words.md"
    if not f.exists():
        return []
    terms, keep = [], False
    for line in f.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s.startswith("#"):
            keep = s.lstrip("#").strip() in NEVER_SECTIONS
            continue
        if keep and s.startswith("-"):
            item = s.lstrip("- ").strip()
            if not item or "[" in item:       # still a blank form line
                continue
            for part in re.split(r",|;", item):
                part = part.strip().strip('"“”').strip()
                if part:
                    terms.append(part)
    return terms


def find_banned(text: str, terms: list[str]) -> list[str]:
    hits = []
    for t in terms:
        if re.search(r"(?<!\w)" + re.escape(t) + r"(?!\w)", text, re.I):
            hits.append(t)
    return hits


def message_for(pkg: library.Package) -> str:
    d = pkg.data
    msg = (d.get("caption") or d.get("description") or d.get("hook") or "").strip()
    tags = [h if h.startswith("#") else f"#{h}" for h in (d.get("hashtags") or []) if h]
    missing = [h for h in tags if h.lower() not in msg.lower()]
    if missing:
        msg = (msg + "\n\n" + " ".join(missing)).strip()
    return msg


def when_for(pkg: library.Package, s: Settings) -> datetime | None:
    tz = ZoneInfo(s.timezone)
    raw = (pkg.data.get("scheduled_time") or "").strip()
    if raw:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=tz)
    day = (pkg.data.get("planned_date") or "").strip()
    if not day:
        return None
    times = s.posting_times("facebook") or ["12:00"]
    hh, mm = (int(x) for x in times[0].split(":"))
    d = datetime.fromisoformat(day[:10])
    return datetime(d.year, d.month, d.day, hh, mm, tzinfo=tz)


def media_for(pkg: library.Package) -> tuple[list[Path], Path | None, str]:
    files = [p for p in pkg.media_paths() if p.exists()]
    images = [p for p in files if p.suffix.lower() in IMAGE_EXT]
    videos = [p for p in files if p.suffix.lower() in VIDEO_EXT]
    need = NEEDS_MEDIA.get(pkg.data.get("format", ""), "")
    if need == "video" and not videos:
        return [], None, "the video file isn't in the package yet"
    if need in ("image", "images") and not images:
        return [], None, "the image files aren't in the package yet"
    return images, (videos[0] if videos else None), ""


def to_review(pkg: library.Package, reason: str, root: Path) -> None:
    pkg.data["status"] = "needs_review"
    pkg.data.setdefault("checks", {})["posting"] = reason
    pkg.data.pop("approval", None)
    pkg.save()
    library.move(pkg, "review", root)


def run(root: Path | None = None, dry_run: bool = False, page: FacebookPage | None = None,
        now: datetime | None = None) -> list[str]:
    root = root or paths.ROOT
    s = Settings(root)
    now = now or datetime.now(timezone.utc)
    log: list[str] = []
    if s.test_mode and not dry_run:
        dry_run = True
        log.append("Test mode is on (test_mode in config/settings.yaml), so nothing is sent to Facebook. "
                   "This is what would have been scheduled:")
    if not s.platform_on("facebook"):
        log.append("Facebook is turned off in settings.yaml, so nothing was scheduled.")
        return log
    terms = banned_terms(root)
    fb = page
    for pkg in library.list_packages("approved", root):
        d = pkg.data
        if d.get("platform") != "facebook":
            if d.get("platform"):
                log.append(f"- {pkg.id}: skipped. Posting to {d['platform']} isn't in the code yet, so it waits in 05-approved.")
            continue
        if d.get("format") == "story":
            continue   # Stories go out in the Stories runs (post_stories), not through Facebook's scheduler
        if (d.get("posted") or {}).get("post_id"):
            library.move(pkg, "posted", root)
            log.append(f"- {pkg.id}: already on Facebook, moved to 06-posted.")
            continue
        if d.get("status") != "approved":
            log.append(f"- {pkg.id}: skipped, status is {d.get('status')!r}, not approved.")
            continue
        if s.approval_required and not library.approval_still_valid(pkg):
            to_review(pkg, "Changed after it was approved, or approved without `python -m agent approve`. Approve it again.", root)
            log.append(f"- {pkg.id}: sent back to 04-review (needs a fresh approval).")
            continue
        msg = message_for(pkg)
        hits = find_banned(msg, terms)
        if hits:
            to_review(pkg, "Uses words from the never lists in brand/words.md: " + ", ".join(hits), root)
            log.append(f"- {pkg.id}: sent back to 04-review (uses {', '.join(hits)}).")
            continue
        if not msg and not pkg.media_paths():
            log.append(f"- {pkg.id}: skipped, it has no caption and no media.")
            continue
        when = when_for(pkg, s)
        if when is None:
            log.append(f"- {pkg.id}: skipped, it has no planned_date or scheduled_time.")
            continue
        send_at, note = FacebookPage.fit_window(when, now)
        if send_at is None:
            log.append(f"- {pkg.id}: waiting, {note}.")
            continue
        images, video, missing = media_for(pkg)
        if missing:
            log.append(f"- {pkg.id}: waiting, {missing}.")
            continue
        local = send_at.astimezone(ZoneInfo(s.timezone)).strftime("%a %b %d at %I:%M %p")
        if dry_run:
            kind = "video" if video else ("multi-photo" if len(images) > 1 else "photo" if images else ("link" if d.get("link") else "text"))
            log.append(f"- {pkg.id}: would schedule a {kind} post for {local}." + (f" ({note})" if note else ""))
            continue
        try:
            fb = fb or FacebookPage(version=str(s.get("platforms.facebook.graph_api_version", "v26.0")))
            res = fb.schedule(message=msg, when=send_at, link=d.get("link", ""), images=images,
                              video=video, title=d.get("title", ""))
        except FacebookError as e:
            d.setdefault("posted", {})["error"] = str(e)
            if e.permanent:
                d["status"] = "failed"
            pkg.save()
            log.append(f"- {pkg.id}: FAILED. {e}" + ("" if e.permanent else " It will try again next run."))
            if e.code == 190 or "must both be set" in str(e):
                log.append("Stopped: the Facebook keys need fixing before anything else can be scheduled.")
                break
            continue
        d["status"] = "scheduled"
        d["scheduled_time"] = send_at.isoformat()
        d["posted"] = {"post_id": res.post_id, "kind": res.kind, "scheduled_for": send_at.isoformat(),
                       "sent_to_facebook_at": now.isoformat()}
        pkg.save()
        library.move(pkg, "posted", root)
        log.append(f"- {pkg.id}: scheduled on Facebook for {local} (post {res.post_id})." + (f" ({note})" if note else ""))
    if not log or (len(log) == 1 and s.test_mode):
        log.append("Nothing approved was waiting to be scheduled.")
    if not dry_run or s.test_mode:
        rep = paths.stage_dir("reports", root)
        rep.mkdir(parents=True, exist_ok=True)
        f = rep / f"posting-log_{now.astimezone(ZoneInfo(s.timezone)).date().isoformat()}.md"
        with f.open("a", encoding="utf-8") as out:
            out.write(f"## Posting run {now.isoformat(timespec='minutes')}\n" + "\n".join(log) + "\n\n")
    return log


def post_stories(root: Path | None = None, dry_run: bool = False, page: FacebookPage | None = None,
                 now: datetime | None = None) -> list[str]:
    """One Stories run: posts the next few approved story frames that are due today or earlier.

    Facebook can't hold Stories for later, so the Stories workflow runs at set times each day
    and this posts `stories.per_run` frames each time (3 by default).
    """
    root = root or paths.ROOT
    s = Settings(root)
    now = now or datetime.now(timezone.utc)
    tz = ZoneInfo(s.timezone)
    today = now.astimezone(tz).date().isoformat()
    log: list[str] = []
    if s.test_mode and not dry_run:
        dry_run = True
        log.append("Test mode is on, so no Stories are sent to Facebook. This is what would have gone out:")
    if not (s.platform_on("facebook") and str(s.get("platforms.facebook.stories.enabled", False)).lower() == "true"):
        log.append("Facebook Stories are turned off in settings.yaml (platforms → facebook → stories → enabled).")
        return log
    per_run = s.int_value("platforms.facebook.stories.per_run", 3)
    terms = banned_terms(root)
    fb = page
    sent = 0
    due = [p for p in library.list_packages("approved", root)
           if p.data.get("platform") == "facebook" and p.data.get("format") == "story"
           and (p.data.get("planned_date") or today)[:10] <= today]
    due.sort(key=lambda p: (p.data.get("planned_date") or "", p.data.get("scheduled_time") or "", p.id))
    for pkg in due:
        if sent >= per_run:
            break
        d = pkg.data
        if s.approval_required and not library.approval_still_valid(pkg):
            to_review(pkg, "Changed after it was approved, or never approved. Approve it again.", root)
            log.append(f"- {pkg.id}: sent back to 04-review (needs a fresh approval).")
            continue
        hits = find_banned(message_for(pkg), terms)
        if hits:
            to_review(pkg, "Uses words from the never lists in brand/words.md: " + ", ".join(hits), root)
            log.append(f"- {pkg.id}: sent back to 04-review (uses {', '.join(hits)}).")
            continue
        done = {f["file"] for f in (d.get("posted") or {}).get("frames", [])}
        frames = [f for f in pkg.media_paths() if f.name not in done]
        missing = [f.name for f in frames if not f.exists()]
        if missing:
            log.append(f"- {pkg.id}: waiting, frame files aren't in the package yet ({', '.join(missing)}).")
            continue
        for frame in frames:
            if sent >= per_run:
                break
            if dry_run:
                log.append(f"- {pkg.id}: would post Story frame {frame.name}.")
                sent += 1
                continue
            try:
                fb = fb or FacebookPage(version=str(s.get("platforms.facebook.graph_api_version", "v26.0")))
                post_id = (fb.video_story(frame) if frame.suffix.lower() in VIDEO_EXT else fb.photo_story(frame))
            except FacebookError as e:
                d.setdefault("posted", {})["error"] = str(e)
                pkg.save()
                log.append(f"- {pkg.id}: Story frame {frame.name} FAILED. {e}")
                return log
            d.setdefault("posted", {}).setdefault("frames", []).append(
                {"file": frame.name, "post_id": post_id, "time": now.isoformat()})
            pkg.save()
            sent += 1
            log.append(f"- {pkg.id}: posted Story frame {frame.name} (post {post_id}).")
        if not dry_run and len((d.get("posted") or {}).get("frames", [])) >= len(pkg.media_paths()):
            d["status"] = "posted"
            pkg.save()
            library.move(pkg, "posted", root)
    if sent == 0 and len(log) <= 1:
        log.append("No approved Stories were due.")
    rep = paths.stage_dir("reports", root)
    rep.mkdir(parents=True, exist_ok=True)
    with (rep / f"posting-log_{now.astimezone(tz).date().isoformat()}.md").open("a", encoding="utf-8") as out:
        out.write(f"## Stories run {now.isoformat(timespec='minutes')}\n" + "\n".join(log) + "\n\n")
    return log
