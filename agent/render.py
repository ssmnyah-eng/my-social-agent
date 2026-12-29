# Copyright (c) 2026, owner named in LICENSE. All rights reserved. Not for resale. See LICENSE and NOTICE.
"""Turns an HTML slide (from the skills' templates) into a JPG or PNG with Playwright.

Install once:  pip install playwright && python -m playwright install chromium
"""
from __future__ import annotations

from pathlib import Path


def html_to_image(html_file: Path, out_file: Path, width: int = 1080, height: int = 1350) -> Path:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as e:
        raise RuntimeError("Playwright isn't installed. Run: pip install playwright && "
                           "python -m playwright install chromium") from e
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": width, "height": height})
        page.goto(Path(html_file).resolve().as_uri())
        page.wait_for_load_state("networkidle")
        kind = "jpeg" if out_file.suffix.lower() in (".jpg", ".jpeg") else "png"
        page.screenshot(path=str(out_file), type=kind, full_page=False,
                        **({"quality": 92} if kind == "jpeg" else {}))
        browser.close()
    return out_file
