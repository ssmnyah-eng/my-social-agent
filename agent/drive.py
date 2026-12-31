# Copyright (c) 2026, owner named in LICENSE. All rights reserved. Not for resale. See LICENSE and NOTICE.
"""Weekly review copy in Google Drive.

Once a week this puts a copy of every post waiting in library/04-review into the brand
owner's Google Drive: one dated folder per week, holding a Google Doc with each post's
caption and details, plus the post's pictures.

How it gets into Drive: the brand owner signs in to Google once on their own computer
(`python -m agent google-token`), and the three keys that come out go in GitHub Secrets:
GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET and GOOGLE_REFRESH_TOKEN.

It asks Google only for the "drive.file" permission: the agent sees and changes only the
files and folders it made itself, nothing else in the Drive. That's also why it makes its
own folder (named in settings) the first time, instead of writing into a folder a person
made. A Google Drive "project" link (drive.google.com/drive/project/...) is a list of
sources for Gemini, not a folder, so nothing can be uploaded into one. Once the agent's
folder exists, the owner can add it to a project as a source.
"""
from __future__ import annotations

import html
import json
import os
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import requests

from . import library, paths
from .config import Settings

SCOPE = "https://www.googleapis.com/auth/drive.file"
TOKEN_URL = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/drive/v3/files"
UPLOAD = "https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart&fields=id,name,webViewLink"
FOLDER = "application/vnd.google-apps.folder"
GOOGLE_DOC = "application/vnd.google-apps.document"
MAX_FILE_BYTES = 5 * 1024 * 1024   # bigger files stay on GitHub; the doc names them
SECRETS = ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GOOGLE_REFRESH_TOKEN")
DEFAULT_FOLDER_NAME = "Social agent weekly review"

_MIME = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp",
         ".gif": "image/gif", ".mp4": "video/mp4", ".mov": "video/quicktime", ".pdf": "application/pdf"}


class DriveError(Exception):
    pass


def folder_id_from(text: str) -> str:
    """Accepts a folder ID or a folder link. Refuses a Drive project link, which isn't a folder."""
    t = (text or "").strip()
    if not t:
        return ""
    if "/drive/project" in t:
        raise DriveError("That's a Google Drive project link, not a folder link. A project only lists "
                         "sources for Gemini, so nothing can be uploaded into it. Leave folder_id blank and "
                         "the agent makes its own folder, which you can then add to the project.")
    m = re.search(r"/folders/([A-Za-z0-9_-]+)", t)
    if m:
        return m.group(1)
    if re.fullmatch(r"[A-Za-z0-9_-]{10,}", t):
        return t
    raise DriveError(f"'{t}' doesn't look like a Drive folder ID or folder link.")


@dataclass
class DriveSettings:
    enabled: bool
    folder_id: str
    folder_name: str


def drive_settings(s: Settings) -> DriveSettings:
    v = s.get("review_copy.google_drive.enabled", False)
    on = v is True or (isinstance(v, str) and v.strip().lower() == "true")
    return DriveSettings(
        enabled=on,
        folder_id=folder_id_from(str(s.get("review_copy.google_drive.folder_id", "") or "")),
        folder_name=str(s.get("review_copy.google_drive.folder_name", "") or DEFAULT_FOLDER_NAME),
    )


def access_token(client_id: str, client_secret: str, refresh_token: str, session) -> str:
    """Trades the saved Google sign-in (refresh token) for a short-lived access token."""
    r = session.post(TOKEN_URL, data={"client_id": client_id, "client_secret": client_secret,
                                      "refresh_token": refresh_token, "grant_type": "refresh_token"},
                     timeout=60)
    body = _json(r)
    if "access_token" not in body:
        # invalid_grant: the sign-in was taken back or ran out. Never print the keys themselves.
        raise DriveError("Google didn't accept the saved sign-in "
                         f"({body.get('error', r.status_code)}). Run `python -m agent google-token` again "
                         "and replace GOOGLE_REFRESH_TOKEN.")
    return body["access_token"]


class Drive:
    """The few Drive calls the review copy needs, with plain HTTP."""

    def __init__(self, client_id: str, client_secret: str, refresh_token: str, session=None):
        if not (client_id and client_secret and refresh_token):
            raise DriveError("GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET and GOOGLE_REFRESH_TOKEN must all be set.")
        self._s = session or requests.Session()
        self._headers = {"Authorization": f"Bearer {access_token(client_id, client_secret, refresh_token, self._s)}"}

    def find(self, name: str, parent: str | None, mime: str | None = FOLDER) -> dict | None:
        q = [f"name = '{_q(name)}'", "trashed = false"]
        if mime:
            q.append(f"mimeType = '{mime}'")
        if parent:
            q.append(f"'{_q(parent)}' in parents")
        r = self._s.get(API, headers=self._headers, timeout=60,
                        params={"q": " and ".join(q), "fields": "files(id,name,webViewLink)", "pageSize": 10})
        files = _ok(r).get("files", [])
        return files[0] if files else None

    def make_folder(self, name: str, parent: str | None = None) -> dict:
        meta = {"name": name, "mimeType": FOLDER}
        if parent:
            meta["parents"] = [parent]
        r = self._s.post(API, headers=self._headers, json=meta, timeout=60,
                         params={"fields": "id,name,webViewLink"})
        return _ok(r)

    def upload(self, name: str, data: bytes, mime: str, parent: str, as_mime: str | None = None) -> dict:
        meta = {"name": name, "parents": [parent]}
        if as_mime:
            meta["mimeType"] = as_mime   # e.g. HTML in, Google Doc out
        boundary = "social-agent-boundary"
        body = (f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n"
                f"{json.dumps(meta)}\r\n--{boundary}\r\nContent-Type: {mime}\r\n\r\n").encode() \
            + data + f"\r\n--{boundary}--".encode()
        r = self._s.post(UPLOAD, data=body, timeout=300,
                         headers={**self._headers, "Content-Type": f"multipart/related; boundary={boundary}"})
        return _ok(r)


def _q(text: str) -> str:
    return text.replace("\\", "\\\\").replace("'", "\\'")


def _json(r) -> dict:
    try:
        return r.json()
    except ValueError:
        return {}


def _ok(r) -> dict:
    body = _json(r)
    if r.status_code >= 400:
        err = body.get("error", {})
        msg = err.get("message", "") if isinstance(err, dict) else str(err)
        if r.status_code == 404:
            msg += (" The agent can only reach folders it made itself. If folder_id points to a folder "
                    "a person made, leave folder_id blank.")
        raise DriveError(f"Google Drive said {r.status_code}: {msg}".strip())
    return body


def review_doc_html(packages: list[library.Package], skipped: dict[str, list[str]]) -> str:
    """The weekly review page, as HTML that Drive turns into a Google Doc."""
    e = html.escape
    out = ["<html><body>", "<h1>Posts waiting for your yes</h1>"]
    if not packages:
        out.append("<p>Nothing is waiting this week.</p>")
    else:
        out.append(f"<p>{len(packages)} posts. To approve, go to the brand's GitHub copy: Actions, then "
                   "Approve posts, then Run workflow, and type the post IDs (or all). Notes left here "
                   "don't reach the agent, so make changes on GitHub.</p>")
    words = [p for p in packages if p.status == "copy_review"]
    finished = [p for p in packages if p.status != "copy_review"]
    if words:
        out.append("<h1>Step 1: the words (no pictures made yet)</h1>"
                   "<p>Approving these tells the agent to make their pictures. They come back for step 2.</p>")
    for p in words:
        d = p.data
        out.append(f"<h2>{e(p.id)}</h2>")
        out.append(f"<p><b>Where and when:</b> {e(str(d.get('platform', '?')))} {e(str(d.get('format', '?')))}, "
                   f"{e(str(d.get('scheduled_time') or d.get('planned_date') or 'no date yet'))}</p>")
        if d.get("hook"):
            out.append(f"<p><b>Hook:</b> {e(str(d['hook']))}</p>")
        for i, sl in enumerate(d.get("slides") or [], 1):
            text = sl.get("text") if isinstance(sl, dict) else sl
            if text:
                out.append(f"<p><b>Slide {i}:</b> {e(str(text))}</p>")
        if d.get("script"):
            out.append("<p><b>Script:</b><br>" + e(str(d["script"])).replace("\n", "<br>") + "</p>")
        out.append("<blockquote>" + e(d.get("caption") or "(no caption yet)").replace("\n", "<br>") + "</blockquote>")
    if words and finished:
        out.append("<h1>Step 2: finished posts</h1>")
    for p in finished:
        d = p.data
        out.append(f"<h2>{e(p.id)}</h2>")
        out.append(f"<p><b>Where and when:</b> {e(str(d.get('platform', '?')))} {e(str(d.get('format', '?')))}, "
                   f"{e(str(d.get('scheduled_time') or d.get('planned_date') or 'no date yet'))}<br>"
                   f"<b>Pillar and goal:</b> {e(str(d.get('pillar', '?')))}, {e(str(d.get('goal', '?')))}</p>")
        caption = d.get("caption") or d.get("hook") or "(no caption yet)"
        out.append("<blockquote>" + e(caption).replace("\n", "<br>") + "</blockquote>")
        names = [m.get("file", "") if isinstance(m, dict) else m for m in d.get("media") or []]
        names = [n for n in names if n]
        if names:
            out.append("<p><b>Pictures and video, in this week's folder:</b> "
                       + ", ".join(e(f"{p.folder.name} - {n}") for n in names) + "</p>")
        for c in d.get("credits") or []:
            if isinstance(c, dict) and c.get("source") == "pexels":
                out.append(f"<p>Photo by {e(str(c.get('photographer') or 'unknown'))} on Pexels: "
                           f"{e(str(c.get('page') or 'https://www.pexels.com'))}</p>")
        if skipped.get(p.id):
            out.append("<p><b>Too big to copy, see GitHub:</b> " + ", ".join(e(n) for n in skipped[p.id]) + "</p>")
    out.append("</body></html>")
    return "\n".join(out)


def copy_review(root: Path | None = None, env: dict | None = None, today: date | None = None,
                session=None) -> list[str]:
    """Copies this week's posts waiting for review to Drive. Returns lines to print."""
    root = root or paths.ROOT
    env = os.environ if env is None else env
    s = Settings(root)
    ds = drive_settings(s)
    if not ds.enabled:
        return ["The weekly Drive copy is off (review_copy → google_drive → enabled in config/settings.yaml)."]
    missing = [k for k in SECRETS if not env.get(k)]
    if missing:
        return [f"Skipped the Drive copy: {', '.join(missing)} not set. See docs/START-HERE.md, Part 8."]

    drive = Drive(env["GOOGLE_CLIENT_ID"], env["GOOGLE_CLIENT_SECRET"], env["GOOGLE_REFRESH_TOKEN"], session)
    lines = []
    if ds.folder_id:
        top = {"id": ds.folder_id}
    else:
        top = drive.find(ds.folder_name, None)
        if not top:
            top = drive.make_folder(ds.folder_name)
            lines.append(f"Made the Drive folder '{ds.folder_name}': {top.get('webViewLink', top['id'])}")

    today = today or date.today()
    week_name = f"Review {today.isoformat()}"
    if drive.find(week_name, top["id"]):
        return lines + [f"'{week_name}' is already in Drive, so nothing was copied again today."]
    week = drive.make_folder(week_name, top["id"])

    packages = library.list_packages("review", root)
    skipped: dict[str, list[str]] = {}
    copied = 0
    for p in packages:
        for f in p.media_paths():
            if not f.exists():
                continue
            if f.stat().st_size > MAX_FILE_BYTES:
                skipped.setdefault(p.id, []).append(f.name)
                continue
            drive.upload(f"{p.folder.name} - {f.name}", f.read_bytes(),
                         _MIME.get(f.suffix.lower(), "application/octet-stream"), week["id"])
            copied += 1
    doc = drive.upload("Posts waiting for your yes", review_doc_html(packages, skipped).encode("utf-8"),
                       "text/html", week["id"], as_mime=GOOGLE_DOC)
    lines.append(f"Copied {len(packages)} posts and {copied} files to Drive, in '{week_name}'.")
    if doc.get("webViewLink"):
        lines.append(f"Review page: {doc['webViewLink']}")
    return lines


GMAIL_SEND = "https://www.googleapis.com/auth/gmail.send"


def _scopes_wanted() -> list[str]:
    """drive.file for the Drive copy, gmail.send for the review emails, both if neither is on yet."""
    s = Settings()
    want = []
    if drive_settings(s).enabled:
        want.append(SCOPE)
    v = s.get("review_copy.email.enabled", False)
    if v is True or str(v).strip().lower() == "true":
        want.append(GMAIL_SEND)
    return want or [SCOPE, GMAIL_SEND]


def make_token() -> int:
    """Runs on the brand owner's own computer: sign in to Google once, print the keys for GitHub Secrets."""
    try:
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError:
        print("Run `pip install google-auth-oauthlib` first, then try again.")
        return 1
    import getpass
    client_id = os.environ.get("GOOGLE_CLIENT_ID") or input("OAuth client ID: ").strip()
    secret = os.environ.get("GOOGLE_CLIENT_SECRET") or getpass.getpass("OAuth client secret (hidden): ").strip()
    flow = InstalledAppFlow.from_client_config(
        {"installed": {"client_id": client_id, "client_secret": secret,
                       "auth_uri": "https://accounts.google.com/o/oauth2/auth", "token_uri": TOKEN_URL,
                       "redirect_uris": ["http://localhost"]}},
        scopes=_scopes_wanted())
    print("A browser window opens. Sign in with the Google account whose Drive gets the weekly copy.")
    creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
    if not creds.refresh_token:
        print("Google didn't send a refresh token. Remove the app's access at myaccount.google.com, "
              "under Security, then Your connections to third-party apps, and run this again.")
        return 1
    print("\nCopy these three values into GitHub Secrets, then close this window.")
    print("Never paste them into a file in the repo.\n")
    print(f"  GOOGLE_CLIENT_ID = {client_id}")
    print(f"  GOOGLE_CLIENT_SECRET = {secret}")
    print(f"  GOOGLE_REFRESH_TOKEN = {creds.refresh_token}\n")
    return 0
