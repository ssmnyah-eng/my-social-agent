# Copyright (c) 2026, owner named in LICENSE. All rights reserved. Not for resale. See LICENSE and NOTICE.
"""Review emails: the posts waiting for a yes, sent from the brand owner's Gmail.

After each daily run, `python -m agent email-review` emails whatever is new in
library/04-review: one email for words waiting for step 1 (no pictures yet), one for finished
posts waiting for step 2, with their pictures attached. A post is emailed once per step; if
it changes and comes back, it's emailed again.

It sends through the Gmail API with the same Google sign-in as the Drive copy (the three
GOOGLE_ secrets), asking only for permission to send mail, not to read it. Who gets the
emails is the REVIEW_EMAIL_TO secret (one address, or several separated by commas), so no
address is written in the repo. Approving still happens on GitHub: replies to these emails
don't reach the agent.
"""
from __future__ import annotations

import base64
import os
import re
from email.message import EmailMessage
from pathlib import Path

import requests

from . import library, paths
from .config import Settings
from .drive import DriveError, SECRETS as GOOGLE_SECRETS, _MIME, access_token

SEND = "https://gmail.googleapis.com/gmail/v1/users/me/messages/send"
MAX_FILE = 5 * 1024 * 1024
MAX_TOTAL = 18 * 1024 * 1024     # Gmail takes 25 MB; leave room for the encoding
_EMAIL = re.compile(r"^[^@\s,]+@[^@\s,]+\.[^@\s,]+$")


class EmailError(Exception):
    pass


def enabled(s: Settings) -> bool:
    v = s.get("review_copy.email.enabled", False)
    return v is True or (isinstance(v, str) and v.strip().lower() == "true")


def recipients(env: dict) -> list[str]:
    raw = [a.strip() for a in (env.get("REVIEW_EMAIL_TO") or "").split(",") if a.strip()]
    bad = [a for a in raw if not _EMAIL.match(a)]
    if bad:
        raise EmailError("REVIEW_EMAIL_TO has something that isn't an email address.")
    return raw


def _marker(p: library.Package) -> str:
    return f"{p.status}:{library.content_hash(p.data)}"


def _words_text(p: library.Package) -> str:
    d = p.data
    out = [p.id, f"Where and when: {d.get('platform', '?')} {d.get('format', '?')}, "
           f"{d.get('scheduled_time') or d.get('planned_date') or 'no date yet'}"]
    g = (d.get("graphic") or {}).get("template")
    if g:
        out.append(f"Template: {g}")
    if d.get("hook"):
        out.append(f"Hook: {d['hook']}")
    for i, sl in enumerate(d.get("slides") or [], 1):
        text = sl.get("text") if isinstance(sl, dict) else sl
        if text:
            out.append(f"Slide {i}: {text}")
    for k, v in ((d.get("graphic") or {}).get("text") or {}).items():
        out.append(f"On the image ({k}): {v}")
    if d.get("script"):
        out += ["Script:", str(d["script"])]
    out += ["Caption:", d.get("caption") or "(no caption yet)"]
    if d.get("hashtags"):
        tags = d["hashtags"]
        out.append("Hashtags: " + (" ".join(tags) if isinstance(tags, list) else str(tags)))
    for c in d.get("credits") or []:
        if isinstance(c, dict) and c.get("source") == "pexels":
            out.append(f"Photo by {c.get('photographer') or 'unknown'} on Pexels: {c.get('page') or 'https://www.pexels.com'}")
    return "\n".join(out)


HOW_TO_APPROVE = ("To approve: in the brand's GitHub copy, go to Actions, then Approve posts, then Run workflow, "
                  "and type the post IDs (or all). To change a post, edit its post.json in library/04-review. "
                  "Replies to this email don't reach the agent.")


def build_email(step: int, packages: list[library.Package], to: list[str]) -> tuple[EmailMessage, list[str]]:
    msg = EmailMessage()
    msg["To"] = ", ".join(to)
    if step == 1:
        msg["Subject"] = f"Step 1: words for {len(packages)} posts are ready for your yes"
        intro = ("These are the words only. No pictures are made yet. Once you approve them, the agent makes "
                 "the pictures and sends the finished posts for step 2.")
    else:
        msg["Subject"] = f"Step 2: {len(packages)} finished posts are ready for your yes"
        intro = "These are the finished posts with their pictures attached. Approving them schedules them."
    body = [intro, "", HOW_TO_APPROVE, ""]
    for p in packages:
        body += ["-" * 40, _words_text(p), ""]
    files, left_out, total = [], [], 0
    if step == 2:
        for p in packages:
            for f in p.media_paths():
                if not f.is_file():
                    continue
                size = f.stat().st_size
                if size > MAX_FILE or total + size > MAX_TOTAL:
                    left_out.append(f"{p.folder.name}/{f.name}")
                    continue
                total += size
                files.append((p, f))
    if left_out:
        body += ["Too big to attach (see GitHub or the Drive copy): " + ", ".join(left_out)]
    msg.set_content("\n".join(body))
    for p, f in files:
        main, sub = _MIME.get(f.suffix.lower(), "application/octet-stream").split("/")
        msg.add_attachment(f.read_bytes(), maintype=main, subtype=sub, filename=f"{p.folder.name} - {f.name}")
    return msg, left_out


def _send(msg: EmailMessage, token: str, session) -> None:
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    r = session.post(SEND, headers={"Authorization": f"Bearer {token}"}, json={"raw": raw}, timeout=120)
    if r.status_code == 403:
        raise EmailError("Gmail refused (403). The Google sign-in may not include sending mail: turn the "
                         "Gmail API on, then run `python -m agent google-token` again with email turned on.")
    if r.status_code >= 400:
        raise EmailError(f"Gmail said {r.status_code}.")


def send_review(root: Path | None = None, env: dict | None = None, session=None) -> list[str]:
    root = root or paths.ROOT
    env = os.environ if env is None else env
    s = Settings(root)
    if not enabled(s):
        return ["Review emails are off (review_copy → email → enabled in config/settings.yaml)."]
    missing = [k for k in (*GOOGLE_SECRETS, "REVIEW_EMAIL_TO") if not env.get(k)]
    if missing:
        return [f"Skipped the review email: {', '.join(missing)} not set. See docs/START-HERE.md, Part 8."]
    to = recipients(env)
    new = [p for p in library.list_packages("review", root)
           if (p.data.get("review_email") or {}).get("sent_for") != _marker(p)]
    if not new:
        return ["No new posts to email."]
    session = session or requests.Session()
    try:
        token = access_token(env["GOOGLE_CLIENT_ID"], env["GOOGLE_CLIENT_SECRET"], env["GOOGLE_REFRESH_TOKEN"], session)
    except DriveError as e:
        raise EmailError(str(e)) from e
    lines = []
    for step, group in ((1, [p for p in new if p.status == "copy_review"]),
                        (2, [p for p in new if p.status != "copy_review"])):
        if not group:
            continue
        msg, left_out = build_email(step, group, to)
        _send(msg, token, session)
        for p in group:
            p.data["review_email"] = {"sent_for": _marker(p)}
            p.save()
        lines.append(f"Emailed step {step}: {len(group)} posts" + (f" ({len(left_out)} files too big to attach)" if left_out else "") + ".")
    return lines
