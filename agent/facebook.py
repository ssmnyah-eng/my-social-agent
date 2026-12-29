# Copyright (c) 2026, owner named in LICENSE. All rights reserved. Not for resale. See LICENSE and NOTICE.
"""Facebook Page posting and scheduling through Meta's Graph API.

Scheduling uses Facebook's own scheduler: the post is sent with published=false and a
scheduled_publish_time, and Facebook publishes it at that time. Nothing has to be running
when it goes live. Meta's Pages API docs: the time must be 10 minutes to 30 days ahead.

Needs two keys from the environment (GitHub Secrets), never from a file:
    FACEBOOK_PAGE_ID         the Page's ID
    META_PAGE_ACCESS_TOKEN   a long-lived Page access token with pages_manage_posts
"""
from __future__ import annotations

import os
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

GRAPH = "https://graph.facebook.com"
GRAPH_VIDEO = "https://graph-video.facebook.com"
MIN_AHEAD = timedelta(minutes=10)
MAX_AHEAD = timedelta(days=30)

# Graph API error codes that retrying won't fix.
PERMANENT_CODES = {
    190: "The Page access token is expired or wrong. Make a new one (docs/START-HERE.md, Part 4).",
    200: "The token is missing a permission. It needs pages_manage_posts and pages_read_engagement.",
    10: "The app doesn't have permission for this. Check the app's permissions in Meta's developer site.",
    100: "Facebook rejected something in the post (a bad link, file or time).",
    506: "Facebook says this is a duplicate of a recent post. Change the text.",
}


# Codes that mean "busy, try again later".
TRANSIENT_CODES = {1, 2, 4, 17, 32, 341, 613}


class FacebookError(Exception):
    def __init__(self, message: str, code: int | None = None, permanent: bool = False):
        super().__init__(message)
        self.code = code
        self.permanent = permanent


@dataclass
class Scheduled:
    post_id: str
    scheduled_for: datetime
    kind: str


def _redact(text: str, token: str) -> str:
    return text.replace(token, "[token hidden]") if token else text


class FacebookPage:
    def __init__(self, page_id: str | None = None, token: str | None = None,
                 version: str = "v26.0", session: requests.Session | None = None,
                 retries: int = 3, sleep=time.sleep):
        self.page_id = page_id or os.environ.get("FACEBOOK_PAGE_ID", "")
        self.token = token or os.environ.get("META_PAGE_ACCESS_TOKEN", "")
        self.version = version if version.startswith("v") else f"v{version}"
        self.http = session or requests.Session()
        self.retries = retries
        self.sleep = sleep
        if not self.page_id or not self.token:
            raise FacebookError(
                "FACEBOOK_PAGE_ID and META_PAGE_ACCESS_TOKEN must both be set as GitHub Secrets "
                "(or in your terminal) before the agent can post.", permanent=True)

    # ---- low level ----
    def _url(self, path: str, video: bool = False) -> str:
        return f"{GRAPH_VIDEO if video else GRAPH}/{self.version}/{path.lstrip('/')}"

    def _call(self, method: str, path: str, *, data=None, params=None, files=None, video=False) -> dict:
        data = dict(data or {})
        params = dict(params or {})
        if method == "GET":
            params["access_token"] = self.token
        else:
            data["access_token"] = self.token
        last: FacebookError | None = None
        for attempt in range(self.retries):
            try:
                resp = self.http.request(method, self._url(path, video), data=data or None,
                                         params=params or None, files=files, timeout=120)
            except requests.RequestException as e:
                last = FacebookError(_redact(f"Couldn't reach Facebook: {e}", self.token))
            else:
                body = {}
                try:
                    body = resp.json()
                except ValueError:
                    pass
                if resp.ok and "error" not in body:
                    return body
                err = body.get("error", {}) if isinstance(body, dict) else {}
                code = err.get("code")
                msg = _redact(err.get("message") or resp.text[:300], self.token)
                hint = PERMANENT_CODES.get(code)
                permanent = code not in TRANSIENT_CODES and resp.status_code < 500
                last = FacebookError(f"{msg}" + (f" ({hint})" if hint else ""), code, permanent)
                if permanent:
                    raise last
            if attempt < self.retries - 1:
                self.sleep(2 ** attempt * 5)   # 5s, 10s, 20s
        raise last or FacebookError("Facebook didn't answer.")

    # ---- checks ----
    def whoami(self) -> dict:
        """Confirms the token works for this Page. Returns the Page's name and ID."""
        return self._call("GET", self.page_id, params={"fields": "id,name"})

    def scheduled_posts(self) -> list[dict]:
        body = self._call("GET", f"{self.page_id}/scheduled_posts",
                          params={"fields": "id,message,scheduled_publish_time"})
        return body.get("data", [])

    # ---- timing ----
    @staticmethod
    def fit_window(when: datetime, now: datetime | None = None) -> tuple[datetime | None, str]:
        """Returns (time to send, note). None means 'too far ahead, try on a later run'."""
        now = now or datetime.now(timezone.utc)
        if when.tzinfo is None:
            raise ValueError("Scheduled times must include a time zone.")
        if when - now > MAX_AHEAD:
            return None, "more than 30 days ahead; it will be scheduled on a later run"
        if when - now < MIN_AHEAD + timedelta(minutes=2):
            return now + MIN_AHEAD + timedelta(minutes=5), "its time had passed or was too close, so it goes out 15 minutes from now"
        return when, ""

    # ---- stories (Meta publishes these right away; they can't be scheduled ahead) ----
    def photo_story(self, image: Path) -> str:
        with open(image, "rb") as f:
            up = self._call("POST", f"{self.page_id}/photos", data={"published": "false"},
                            files={"source": (Path(image).name, f)})
        body = self._call("POST", f"{self.page_id}/photo_stories", data={"photo_id": up["id"]})
        return body.get("post_id", "")

    def video_story(self, video: Path) -> str:
        start = self._call("POST", f"{self.page_id}/video_stories", data={"upload_phase": "start"})
        size = Path(video).stat().st_size
        with open(video, "rb") as f:
            resp = self.http.request("POST", start["upload_url"], data=f.read(), timeout=600,
                                     headers={"Authorization": f"OAuth {self.token}", "offset": "0",
                                              "file_size": str(size)})
        if not resp.ok:
            raise FacebookError(_redact(f"Story video upload failed: {resp.text[:300]}", self.token))
        body = self._call("POST", f"{self.page_id}/video_stories",
                          data={"video_id": start["video_id"], "upload_phase": "finish"})
        return body.get("post_id", "")

    # ---- posting ----
    def schedule(self, *, message: str, when: datetime, link: str = "",
                 images: list[Path] | None = None, video: Path | None = None,
                 title: str = "") -> Scheduled:
        """Schedule one Page post. Picks text, link, photo, multi-photo or video by what's given."""
        ts = int(when.timestamp())
        images = images or []
        if video:
            with open(video, "rb") as f:
                body = self._call("POST", f"{self.page_id}/videos", video=True,
                                  data={"description": message, "title": title, "published": "false",
                                        "scheduled_publish_time": ts},
                                  files={"source": (Path(video).name, f)})
            return Scheduled(body.get("id", ""), when, "video")
        if len(images) == 1:
            with open(images[0], "rb") as f:
                body = self._call("POST", f"{self.page_id}/photos",
                                  data={"caption": message, "published": "false",
                                        "scheduled_publish_time": ts},
                                  files={"source": (Path(images[0]).name, f)})
            return Scheduled(body.get("post_id") or body.get("id", ""), when, "photo")
        if len(images) > 1:
            media_ids = []
            for img in images:
                with open(img, "rb") as f:
                    up = self._call("POST", f"{self.page_id}/photos",
                                    data={"published": "false", "temporary": "true"},
                                    files={"source": (Path(img).name, f)})
                media_ids.append(up["id"])
            data = {"message": message, "published": "false", "scheduled_publish_time": ts}
            for i, mid in enumerate(media_ids):
                data[f"attached_media[{i}]"] = f'{{"media_fbid":"{mid}"}}'
            body = self._call("POST", f"{self.page_id}/feed", data=data)
            return Scheduled(body.get("id", ""), when, "multi-photo")
        data = {"message": message, "published": "false", "scheduled_publish_time": ts}
        if link:
            data["link"] = link
        body = self._call("POST", f"{self.page_id}/feed", data=data)
        return Scheduled(body.get("id", ""), when, "link" if link else "text")
