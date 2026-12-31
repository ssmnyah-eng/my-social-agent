# Agent

The code that runs the skills in order:
intake → audience-voice → research → planning → scripts → video / carousels / static-posts / pins / stories → quality-check → posting → reporting → engagement

| File | What it does |
|---|---|
| `__main__.py` | The commands: `python -m agent help` lists them |
| `check.py` | Finds every blank in the brand forms and settings and writes `SETUP-TODO.md` |
| `plan.py` | Decides which skills are due today and why (research weekly, scripts when posts are planned, and so on) |
| `engine_api.py` | Runs the due skills with the Claude API (`python -m agent run`) |
| `post.py` | The posting step: safety checks, then hands approved posts to Facebook's scheduler |
| `facebook.py` | Talks to Meta's Graph API: text, link, photo, multi-photo and video posts, scheduled ahead |
| `library.py` | Reads and moves post packages between the `library/` folders, and handles approvals |
| `render.py` | Turns HTML slides into images (needs Playwright) |
| `templates.py` | Makes post images from the brand's own templates in `brand/templates/`: places the words, shrinks them to fit |
| `pexels.py` | Finds fresh Pexels stock photos by topic and records the photographer's credit |
| `email_review.py` | Emails the posts waiting for a yes (step 1 words, step 2 finished posts), from the brand owner's Gmail |
| `drive.py` | The optional weekly copy of review posts in Google Drive (its own folder, `drive.file` permission only) |
| `config.py`, `paths.py` | Read the settings and know where everything is |

Two ways to run the skills:
1. **Claude Code** (the daily workflow): Claude Code follows `CLAUDE.md`, which runs `python -m agent plan` and does each due skill. Uses the Claude account's plan.
2. **Claude API** (`python -m agent run`): the same plan, run with an API key, billed per use.

Either way, posting is plain code (`python -m agent post`), never the model.
