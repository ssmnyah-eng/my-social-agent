# Copyright (c) 2026, owner named in LICENSE. All rights reserved. Not for resale. See LICENSE and NOTICE.
"""Stock photos from Pexels (free, needs a free key in the PEXELS_API_KEY secret).

`python -m agent photo PACKAGE "contractor on a job site"` searches Pexels, skips photos
this brand has used before, downloads the best match into the package folder as
photo.jpg, and records who took it under `credits` in post.json. The review sheet shows
the credit and a link to Pexels, as Pexels' API rules ask.
"""
from __future__ import annotations

import os
import time
from pathlib import Path

import requests

from . import library
from .config import Settings

SEARCH = "https://api.pexels.com/v1/search"


class PexelsError(Exception):
    pass


def used_photo_ids(root: Path | None = None) -> set[int]:
    ids = set()
    for p in library.all_packages(root):
        for c in p.data.get("credits") or []:
            if isinstance(c, dict) and c.get("source") == "pexels" and c.get("id"):
                ids.add(int(c["id"]))
    return ids


def search(query: str, key: str, orientation: str = "portrait", per_page: int = 30, session=None) -> list[dict]:
    if not key:
        raise PexelsError("PEXELS_API_KEY isn't set. See docs/START-HERE.md, Part 3.")
    s = session or requests
    params = {"query": query, "per_page": per_page}
    if orientation:
        params["orientation"] = orientation
    for wait in (0, 5, 20):
        if wait:
            time.sleep(wait)
        r = s.get(SEARCH, headers={"Authorization": key}, params=params, timeout=60)
        if r.status_code == 429:
            continue   # over the hourly limit; try again shortly, then give up
        if r.status_code in (401, 403):
            raise PexelsError("Pexels didn't accept the key. Check PEXELS_API_KEY.")
        if r.status_code >= 400:
            raise PexelsError(f"Pexels said {r.status_code}.")
        return r.json().get("photos", [])
    raise PexelsError("Pexels says the hourly limit is used up. Try again in an hour.")


def find_photo(package_id: str, query: str, root: Path | None = None, env: dict | None = None,
               session=None, filename: str = "photo.jpg") -> str:
    """Downloads a fresh Pexels photo for one package. Returns a line to print."""
    env = os.environ if env is None else env
    s = Settings(root)
    on = s.get("photos.pexels.enabled", False)
    if not (on is True or str(on).strip().lower() == "true"):
        raise PexelsError("Pexels is off. Turn it on in config/settings.yaml (photos → pexels → enabled).")
    pkg = library.find(package_id, root)
    if not pkg:
        raise PexelsError(f"No package called {package_id}.")
    if Path(filename).name != filename or Path(filename).suffix.lower() not in (".jpg", ".jpeg"):
        raise PexelsError("The photo's file name must be a plain .jpg name, like photo.jpg.")
    orientation = str(s.get("photos.pexels.orientation", "portrait") or "")
    photos = search(query, env.get("PEXELS_API_KEY", ""), orientation, session=session)
    used = used_photo_ids(root)
    fresh = [p for p in photos if int(p.get("id", 0)) not in used]
    if not fresh:
        raise PexelsError(f"No new photos for '{query}'. Try other words.")
    photo = fresh[0]
    src = photo.get("src") or {}
    # Big enough for a 1080-wide post without being huge.
    url = src.get("large2x") or src.get("original") or src.get("large")
    if not url or not url.startswith("https://images.pexels.com/"):
        raise PexelsError("Pexels sent a photo without a usable image link.")
    img = (session or requests).get(url, timeout=120)
    if img.status_code >= 400:
        raise PexelsError(f"Couldn't download the photo ({img.status_code}).")
    (pkg.folder / filename).write_bytes(img.content)

    credits = [c for c in (pkg.data.get("credits") or []) if not (isinstance(c, dict) and c.get("file") == filename)]
    credits.append({"source": "pexels", "file": filename, "id": photo["id"], "search": query,
                    "photographer": photo.get("photographer", ""), "photographer_url": photo.get("photographer_url", ""),
                    "page": photo.get("url", ""), "alt": photo.get("alt", "")})
    pkg.data["credits"] = credits
    pkg.data["photo"] = filename
    pkg.save()
    return f"Saved {filename} in {pkg.folder.name}: photo by {photo.get('photographer', 'unknown')} on Pexels."
