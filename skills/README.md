# Skills

Each folder teaches the agent one job. The agent runs them in this order:

1. **intake** → sets up a new brand (once per brand)
2. **audience-voice** → saves the audience's exact words in `brand/phrase-bank.md` (monthly)
3. **research** → finds topics and turns them into post ideas
4. **planning** → builds the monthly plan and weekly calendar, picks which ideas get made
5. **scripts** → writes the words for each post
6. **video** (handoff to the team's editor), **carousels**, **static-posts**, **pins**, **stories** → build the media
7. **quality-check** → approves, sends back for fixes, or holds each post
8. **posting** → publishes approved posts on schedule
9. **reporting** → measures results and writes the weekly report
10. **engagement** → handles comments and messages

## Rules every skill follows
- Read the `brand/` files before creating anything.
- Read `config/settings.yaml` for platforms, schedule and limits.
- Never put API keys in files. Keys come from GitHub Secrets.
- Pass work along as a **post package** (below).

## The post package
Every post is one folder named `YYYY-MM-DD_platform_format_short-title` with:
- `post.json` — everything about the post
- the media files (video, images)

`post.json` looks like this:

```json
{
  "id": "2026-11-03_instagram_reel_morning-routine",
  "status": "idea | draft | editing | copy_review | copy_approved | needs_review | approved | scheduled | posted | failed",
  "pillar": "Pillar name from brand/pillars.md",
  "platform": "instagram | facebook | pinterest | tiktok | youtube | linkedin",
  "format": "reel | carousel | pin | story | image | text | video",
  "static_type": "tip | quote | stat | offer | testimonial",
  "goal": "reach | trust | sales",
  "planned_date": "",
  "idea": { "angle": "", "why_now": "", "source": "" },
  "hook": "",
  "script": [ { "scene": 1, "on_screen_text": "", "seconds": 3 } ],
  "slides": [ { "slide": 1, "heading": "", "body": "" } ],
  "caption": "",
  "hashtags": [],
  "cta": "",
  "title": "",
  "description": "",
  "link": "",
  "board": "",
  "alt_text": [],
  "media": [],
  "credits": [],
  "scheduled_time": "",
  "checks": {},
  "posted": { "post_id": "", "permalink": "", "time": "" },
  "results": {}
}
```

Only the fields that fit the format get filled in.

**Graphics from the brand's templates:** when `brand/templates/` has a ready template for the post, a media skill fills in `graphic` instead of drawing the image itself, then runs `python -m agent graphic ID`:

```json
"graphic": {"template": "whiteboard money math", "text": {"title": "...", "body": "..."}, "photo_search": "work truck"}
```

`template` is the template's file name (or enough of it to pick it). `text` has one entry for each text box the template lists in `brand/templates/templates.yaml`. `photo_search` is only needed when the template has a photo spot: a few plain words for Pexels. The code saves `image-01.jpg`, adds it to `media`, and puts the photo's credit in `credits`. `python -m agent templates` lists the templates that are ready. Templates marked `any_post: true` fit any kind of post; the others fit the kind of post in their file name.

**Facebook formats:** `text` (words only, with an optional `link`), `image` (one picture), `carousel` (several pictures in one post), `video`/`reel` (one video). `media` lists the file names inside the package folder, in order, for example `["slide-01.jpg", "slide-02.jpg"]`. `scheduled_time` is an ISO time with the time zone, for example `2027-01-06T12:00:00-05:00`; if it's blank, the posting code uses `planned_date` and the first Facebook posting time in `settings.yaml`.

**Two-step review:** when `two_step_review` is true in `config/settings.yaml`, the words are approved before any pictures are made. `copy_review` means the words wait for a yes in 04 Review. `copy_approved` means a person said yes to the words and the package is back in 03 Drafts for its pictures. Media skills only build packages with `status: "copy_approved"`, and never change their words. See CLAUDE.md, Approval.

**Approval:** the `approval` field is written only by `python -m agent approve` (or the Approve posts workflow). It holds a fingerprint of the post, so a post that changes after it was approved has to be approved again.

## Where packages live

In this repo the stages are the `library/` folders (`library/01-research` to `library/07-reports`). If `storage` in `settings.yaml` is set to `drive`, the same stages are Google Drive folders instead.
| Folder | Status |
|---|---|
| 01 Research | raw research notes |
| 02 Ideas | `idea` |
| 03 Drafts | `draft` |
| 04 Review | `needs_review` |
| 05 Approved | `approved` |
| 06 Posted | `scheduled` or `posted` |
| 07 Reports | weekly reports and learnings |
