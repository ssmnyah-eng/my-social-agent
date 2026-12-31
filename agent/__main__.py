# Copyright (c) 2026, owner named in LICENSE. All rights reserved. Not for resale. See LICENSE and NOTICE.
"""Command line for the agent. Run `python -m agent help` for the list."""
from __future__ import annotations

import argparse
import getpass
import os
import sys

from . import check, library, paths, plan as planner, post
from .config import Settings

HELP = """Commands (run from the repo's top folder):
  python -m agent check              List everything still blank and write SETUP-TODO.md
  python -m agent plan               Show which skills are due today, in order, and why
  python -m agent run                Run the due skills with the Claude API (needs ANTHROPIC_API_KEY)
  python -m agent run --only research  Run just one skill
  python -m agent post               Hand approved Facebook posts to Facebook's scheduler
  python -m agent post --dry-run     Show what would be scheduled, without sending anything
  python -m agent post-stories       Post the next approved Story frames that are due (3 by default)
  python -m agent approve ID         Approve one post waiting in library/04-review
  python -m agent approve --all      Approve every post waiting in library/04-review
  python -m agent status             Count what's in each library folder
  python -m agent review-sheet       Write library/04-review/REVIEW.md: every post waiting for a yes
  python -m agent photo ID "work truck"  Get a fresh Pexels photo for a post (saved as photo.jpg)
  python -m agent graphic ID         Make a post's image from its template (brand/templates/) and its words
  python -m agent templates          List the templates and whether each one is ready
  python -m agent drive-review       Copy the posts waiting for review to Google Drive (the weekly copy)
  python -m agent email-review       Email the posts newly waiting for your yes (needs review emails turned on)
  python -m agent google-token       Sign in to Google once and get the 3 keys for the Drive copy and review emails
  python -m agent facebook-test      Check that the Facebook keys work (shows the Page's name)
  python -m agent facebook-token     Turn a short Graph API Explorer token into a Page token that doesn't expire
  python -m agent render SLIDE.html OUT.jpg [W H]  Turn a filled-in HTML slide into an image (default 1080 x 1350)
  python -m agent mark-ran SKILL     Record that a skill finished (Claude Code does this after each skill)
"""


def cmd_status(_):
    for stage, folder in paths.STAGES.items():
        pk = library.list_packages(stage)
        print(f"  {folder}: {len(pk)} post packages" if stage not in ("research", "reports")
              else f"  {folder}: {len(list((paths.LIBRARY / folder).glob('*')))} files")
    return 0


def cmd_approve(a):
    # Inside GitHub Actions, only the "Approve posts" workflow (which a person starts) may approve.
    if os.environ.get("GITHUB_ACTIONS") == "true" and os.environ.get("AGENT_APPROVE_OK") != "1":
        print("Approving is done by a person with the Approve posts workflow, not during the daily run.")
        return 1
    review = library.list_packages("review")
    picked = review if a.all else [p for p in review if p.id in a.ids or p.folder.name in a.ids]
    if not picked:
        print("Nothing matched in library/04-review." if review else "Nothing is waiting in library/04-review.")
        return 1
    two_step = Settings().two_step_review
    failed = 0
    for p in picked:
        was = p.status
        try:
            library.approve(p, by=a.by, two_step=two_step)
        except library.ApprovalError as e:
            failed += 1
            print(e)
            continue
        if was == "copy_review":
            print(f"Approved the words for {p.id}. The agent makes its pictures next, then it comes back for your yes.")
        else:
            print(f"Approved {p.id}. It will go to Facebook's scheduler on the next posting run.")
    library.write_review_sheet()
    return 1 if failed and failed == len(picked) else 0


def cmd_facebook_test(_):
    from .facebook import FacebookError, FacebookPage
    s = Settings()
    try:
        fb = FacebookPage(version=str(s.get("platforms.facebook.graph_api_version", "v26.0")))
        me = fb.whoami()
    except FacebookError as e:
        print(f"Facebook check failed: {e}")
        return 1
    print(f"Facebook keys work. Page: {me.get('name')} ({me.get('id')})")
    return 0


def cmd_facebook_token(_):
    import requests
    s = Settings()
    v = str(s.get("platforms.facebook.graph_api_version", "v26.0"))
    app_id = os.environ.get("META_APP_ID") or input("Meta App ID: ").strip()
    secret = os.environ.get("META_APP_SECRET") or getpass.getpass("Meta App Secret (hidden): ").strip()
    short = getpass.getpass("Short-lived user token from Graph API Explorer (hidden): ").strip()
    r = requests.get(f"https://graph.facebook.com/{v}/oauth/access_token", params={
        "grant_type": "fb_exchange_token", "client_id": app_id, "client_secret": secret,
        "fb_exchange_token": short}, timeout=60)
    body = r.json()
    if "access_token" not in body:
        print("Facebook didn't accept that:", body.get("error", {}).get("message", body))
        return 1
    pages = requests.get(f"https://graph.facebook.com/{v}/me/accounts",
                         params={"access_token": body["access_token"], "fields": "id,name,access_token,tasks"},
                         timeout=60).json().get("data", [])
    if not pages:
        print("No Pages came back. The person who made the token must be an admin of the Page, "
              "and the token needs pages_show_list and pages_manage_posts.")
        return 1
    print("\nCopy the two values for the Page you want into GitHub Secrets, then close this window.")
    print("Never paste them into a file in the repo.\n")
    for p in pages:
        print(f"Page: {p['name']}\n  FACEBOOK_PAGE_ID = {p['id']}\n  META_PAGE_ACCESS_TOKEN = {p['access_token']}\n")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m agent", add_help=False)
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("help")
    sub.add_parser("check")
    pp = sub.add_parser("plan"); pp.add_argument("--json", action="store_true")
    rp = sub.add_parser("run"); rp.add_argument("--only")
    po = sub.add_parser("post"); po.add_argument("--dry-run", action="store_true")
    ps = sub.add_parser("post-stories"); ps.add_argument("--dry-run", action="store_true")
    apv = sub.add_parser("approve"); apv.add_argument("ids", nargs="*"); apv.add_argument("--all", action="store_true")
    apv.add_argument("--by", default=os.environ.get("APPROVER", ""))
    sub.add_parser("status")
    sub.add_parser("review-sheet")
    ph = sub.add_parser("photo"); ph.add_argument("id"); ph.add_argument("search")
    gr = sub.add_parser("graphic"); gr.add_argument("id"); gr.add_argument("--out", default="image-01.jpg")
    sub.add_parser("templates")
    sub.add_parser("drive-review")
    sub.add_parser("drive-token")
    sub.add_parser("google-token")
    sub.add_parser("email-review")
    sub.add_parser("facebook-test")
    sub.add_parser("facebook-token")
    mr = sub.add_parser("mark-ran"); mr.add_argument("skill")
    rd = sub.add_parser("render"); rd.add_argument("html"); rd.add_argument("out")
    rd.add_argument("size", nargs="*", type=int)
    a = ap.parse_args(argv)

    library.ensure_library()
    if a.cmd in (None, "help"):
        print(HELP); return 0
    if a.cmd == "check":
        return check.main()
    if a.cmd == "plan":
        pl = planner.make_plan()
        print(pl.to_json() if a.json else pl.to_text()); return 0
    if a.cmd == "run":
        from . import engine_api
        return engine_api.run(only=a.only)
    if a.cmd == "post":
        for line in post.run(dry_run=a.dry_run):
            print(line)
        return 0
    if a.cmd == "post-stories":
        for line in post.post_stories(dry_run=a.dry_run):
            print(line)
        return 0
    if a.cmd == "approve":
        return cmd_approve(a)
    if a.cmd == "review-sheet":
        print(f"Wrote {library.write_review_sheet().relative_to(paths.ROOT)}"); return 0
    if a.cmd == "photo":
        from .pexels import PexelsError, find_photo
        try:
            print(find_photo(a.id, a.search))
        except PexelsError as e:
            print(f"Photo search failed: {e}"); return 1
        return 0
    if a.cmd == "graphic":
        from .pexels import PexelsError
        from .templates import TemplateError, make_graphic
        try:
            for line in make_graphic(a.id, out_name=a.out):
                print(line)
        except (TemplateError, PexelsError) as e:
            print(f"Graphic failed: {e}"); return 1
        return 0
    if a.cmd == "templates":
        from .templates import FOLDER, load
        ts = load()
        if not ts:
            print(f"No templates listed in {FOLDER}/templates.yaml yet.")
        for t in ts:
            here = (paths.ROOT / FOLDER / t["file"]).is_file()
            state = "ready" if t.get("ready") is True and here else ("image missing" if not here else "not ready yet")
            print(f"  {t['file']}: {state}, text: {', '.join((t.get('text') or {}).keys())}"
                  + (", has a photo spot" if t.get("photo") else "") + (", for any post" if t.get("any_post") else ""))
        return 0
    if a.cmd == "drive-review":
        from .drive import DriveError, copy_review
        try:
            for line in copy_review():
                print(line)
        except DriveError as e:
            print(f"Drive copy failed: {e}"); return 1
        return 0
    if a.cmd == "email-review":
        from .email_review import EmailError, send_review
        try:
            for line in send_review():
                print(line)
        except EmailError as e:
            print(f"Review email failed: {e}"); return 1
        return 0
    if a.cmd in ("drive-token", "google-token"):
        from .drive import make_token
        return make_token()
    if a.cmd == "status":
        return cmd_status(a)
    if a.cmd == "facebook-test":
        return cmd_facebook_test(a)
    if a.cmd == "facebook-token":
        return cmd_facebook_token(a)
    if a.cmd == "render":
        from pathlib import Path
        from .render import html_to_image
        w, h = (a.size + [1080, 1350])[:2] if len(a.size) != 1 else (a.size[0], 1350)
        out = Path(a.out).resolve()
        if paths.LIBRARY.resolve() not in out.parents:
            print("Images go inside a package folder in library/."); return 1
        html_to_image(Path(a.html), out, w, h)
        print(f"Saved {out.relative_to(paths.ROOT)}"); return 0
    if a.cmd == "mark-ran":
        if a.skill not in planner.ORDER:
            print("Unknown skill. One of: " + ", ".join(planner.ORDER)); return 1
        planner.mark_ran(a.skill); print(f"Recorded: {a.skill} ran."); return 0
    print(HELP); return 1


if __name__ == "__main__":
    sys.exit(main())
