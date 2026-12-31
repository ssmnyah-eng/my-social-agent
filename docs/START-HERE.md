# Start here

This page explains how the agent works and how to set it up for a brand, test it, and go live. Every step is listed. Do the parts in order.

- Part 1: How the agent works
- Part 2: Make the brand's own copy
- Part 3: Fill in the brand
- Part 4: Connect the Facebook Page
- Part 5: Connect a Claude account so it runs by itself
- Part 6: Test it before anything posts
- Part 7: Go live
- Part 8: Every week
- Part 9: Run it on Google Cloud instead
- Part 10: If something goes wrong

---

## Part 1: How the agent works

### The idea
The agent is a social media manager made of small jobs called **skills**. Each skill does one job, like finding topics or writing captions. Every skill has its own instruction file (`skills/<name>/SKILL.md`). The **runner** decides which skills are due each day and runs them in order. Posts move through a **library** of 7 folders, from idea to posted, like files moving across a desk.

### The parts
| Part | Where | What it does |
|---|---|---|
| Brand forms | `brand/` | Everything about the brand: how it sounds, who it's for, what it posts about, words to avoid, how it looks. Every skill reads these first. |
| Settings | `config/settings.yaml` | Which platforms are on, how many posts a week, posting times, test mode, approval on or off. |
| Skills | `skills/` | The 14 jobs, each with 7 parts: job, inputs, tools, steps, examples, output, checks. |
| Lead agent | `CLAUDE.md` | The instructions Claude follows to run a day: check setup, get the plan, run each skill, write a summary. |
| Runner code | `agent/` | The plan (what's due today), the setup check, the posting code and the Facebook connection. |
| Library | `library/` | The 7 folders posts move through. |
| Daily run | `.github/workflows/social-agent.yml` | Starts the whole thing once a day, by itself. |
| Approve button | `.github/workflows/approve-posts.yml` | How a person says yes to posts. |
| Stories runs | `.github/workflows/stories.yml` | Posts approved Stories twice a day, 3 each time. |

### The library folders
| Folder | What's in it |
|---|---|
| `01-research` | Research notes, the monthly plan, the weekly calendar, the brand's intake answers |
| `02-ideas` | Post ideas, ranked |
| `03-drafts` | Posts being written and designed |
| `04-review` | Finished posts waiting for a person's yes. `REVIEW.md` shows all of them on one page. |
| `05-approved` | Approved posts waiting to go to Facebook |
| `06-posted` | Posts handed to Facebook's scheduler, with the Facebook post ID |
| `07-reports` | Weekly reports, the posting log and each day's run summary |

### What happens each day
1. **The daily run starts** at 8 AM New York time (9 AM in summer).
2. **Setup check.** It lists anything still blank in `SETUP-TODO.md`. If the brand forms are blank, nothing gets made until they're filled in.
3. **The plan.** The code decides what's due today and why:
   - **intake**: only once, to fill in the brand forms from the brand's answers
   - **audience-voice**: once a month, collects the audience's real words
   - **research**: once a week, finds topics and turns them into ideas
   - **planning**: after research, builds the week's calendar
   - **scripts**: writes the words for each planned post
   - **video, carousels, static-posts, pins, stories**: make the pictures and videos
   - **quality-check**: checks every draft against the brand and the rules
   - **posting**: sends approved posts to Facebook
   - **reporting**: once a week, measures what worked
   - **engagement**: replies to comments (not automatic yet, see below)
4. **Claude runs the due skills** one by one, following each SKILL.md.
5. **Posts that pass quality-check go to `04-review`** and wait for a person's yes (when approval is on).
6. **A person approves** them with the Approve posts button.
7. **The posting code hands approved posts to Facebook's own scheduler.** Facebook then publishes each one at its time. Nothing has to be running at that moment.
8. **Stories are different:** Facebook can't hold them for later, so the Stories workflow runs at 10 AM and 4 PM (New York, winter time) and posts 3 approved Story frames each time. To change the times, edit the two `cron` lines in `.github/workflows/stories.yml` (they're in UTC) and `run_times` in `config/settings.yaml`. To change how many, edit `per_run`.
9. **The run saves everything** back to the repo, so the next day picks up where it left off.

### Safety built into the code
- Nothing posts unless a person approved it (when approval is on).
- If a post changes after it was approved, it goes back for a new yes.
- A post is never sent to Facebook twice.
- A post that uses a word from the "never" lists in `brand/words.md` goes back to review.
- **Test mode** (on by default) does everything except send posts to Facebook.
- Keys and tokens live only in GitHub Secrets, never in the repo.

### What's not automatic yet
- **Engagement** (replying to comments) still needs a person to run it in Claude Code.
- **Posting to Instagram and Pinterest** is in the skills but not in the posting code yet. Only Facebook posts and Facebook Stories go out by themselves.
- **Liking and commenting on other pages before posting** stays manual. Doing it automatically breaks Facebook's rules.
- **Videos** come from the team's video editor, as the video skill says.

---

## Part 2: Make the brand's own copy

The template stays yours. Each brand gets its own private copy.

**First time only, in your template repo:**
1. Open `my-social-agent` on GitHub, click **Settings**, then **General**.
2. Tick **Template repository**. (This makes the **Use this template** button appear.)
3. Your name is already in `LICENSE` and `NOTICE`. If it changes, edit both files and commit. Every copy made after that carries the new name, your terms and the template's ID.

**About ownership:** `LICENSE` says the agent is yours, that the brand may use its own copy for its own brand, and that it can't be sold, shared or turned into a product without your written permission. Every code file points to it, and the copy carries a Template ID that shows it came from your template. None of this can stop someone from copying files: it's a written record that the work is yours. What protects you is the brand owner agreeing to these terms in writing, for example in a short agreement you both sign. Private repos are free on GitHub's free plan, so the brand's copy can be private at no cost.

**For each brand:**
1. Sign in to GitHub as the person who will own the brand's copy (the brand owner's account, so the copy is theirs).
2. Open the template repo `my-social-agent` on GitHub.
3. Click **Use this template**, then **Create a new repository**.
4. Fill in the new repo:
   1. **Owner:** the brand owner's account.
   2. **Name:** the brand's name plus `-social-agent`.
   3. **Visibility:** **Private**.
5. Click **Create repository**.
6. Add yourself so you can work on it:
   1. In the new repo, click **Settings**.
   2. Click **Collaborators** in the left menu.
   3. Click **Add people**, type your GitHub username, and send the invite.
   4. Accept the invite from your email or GitHub notifications.

Note: if the template repo is public, anyone with the link can read your skills and code. To keep your method yours, set the template to Private (template repo → **Settings** → **General** → **Danger Zone** → **Change visibility**). Private templates can only be copied by people with access to them, so you'd make each brand's copy yourself and then transfer it (copy → **Settings** → **General** → **Danger Zone** → **Transfer ownership**).

---

## Part 3: Fill in the brand

`SETUP-TODO.md` in the brand's copy lists every blank, file by file, with the line number. There are two ways to fill them in.

**Way 1: by hand**
1. Open `SETUP-TODO.md` and go step by step.
2. For each blank, open the file it names, go to the line, and replace the brackets and everything inside them with the real answer. Example: `- Tone: [e.g. warm, direct, playful]` becomes `- Tone: friendly and direct`.
3. To edit a file on GitHub: open it, click the pencil icon, make the change, click **Commit changes**.
4. Put the logo files in `brand/assets/` and the font files in `brand/assets/fonts/`, named the way `brand/brand-kit.yaml` says.
5. In `config/settings.yaml`, for a Facebook-only brand:
   1. Under `instagram:`, set `enabled: false`.
   2. Under `pinterest:`, set `enabled: false`.
   3. Under `facebook:`, set `share_instagram_posts: false`.
   4. Under `facebook:` → `posts_per_week:`, put how many of each kind a week, like `text: 2`, `image: 3`, `carousel: 1`, `video: 1`.
   5. Under `facebook:` → `posting_times:`, put the times, like `["12:00"]`.
6. In the "confirm or change" list at the bottom of `SETUP-TODO.md`, keep each starting value or type a new one, then take its brackets off. Example: `reel: [3]` becomes `reel: 3`.
7. The next run rewrites `SETUP-TODO.md` with whatever is still blank.

**Way 2: let the agent fill it in**
1. Send the brand the questions in `skills/intake/templates/intake-form.md`.
2. Save their answers as `library/01-research/intake-answers.md` in the brand's copy.
3. On the next run, the intake skill fills in the brand forms from the answers and lists anything it couldn't fill in `library/01-research/intake-gaps.md`.
4. Read what it wrote in `brand/` and fix anything that's off.

### Optional: the brand's own post templates

Templates are background images with no words on them (a whiteboard, lined paper, a text message screen). The agent picks one by its file name, adds the words, and saves the finished post image. All of them go in one folder: `brand/templates/` in the brand's copy.

The agent can't open a Canva or Google Drive folder link by itself: reading Canva would need its own Canva app connection, and its Drive permission only covers files it made. So each template goes into the repo as an image.

1. **Make each template in Canva** with no words in the spot where the post's words go. Keep doodles (arrows, circles) at the edges, since the agent places words but doesn't draw.
2. **Download it as a picture:** in Canva, **Share** → **Download** → **File type: PNG** → **Download**.
3. **Name the file for the kind of post it's for**, for example `whiteboard money math.png` or `lined paper tips.png`.
4. **Upload it:** in the brand's copy on GitHub, open the `brand/templates` folder → **Add file** → **Upload files** → drag the pictures in → **Commit changes**.
5. **Say where the words go:** open `brand/templates/templates.yaml` (pencil icon). For each template:
   1. `file:` is the exact file name.
   2. Under `text:`, each piece of text gets a `box:` of four numbers: left, top, width, height, in pixels from the picture's top-left corner. In Canva, click an element, then **Position**: the **Arrange** tab shows its width (W), height (H), X and Y. The template size in `size:` must match the Canva design size.
   3. Set the font, `size` and spacing. Any Google Font works by its name. Any other font (like Linotype Feltpen) needs its file in `brand/assets/fonts/`, named in `font_file:`, and only if the brand is allowed to use it.
   4. For lined paper, set `line_height_px:` to the space between two lines, so the words sit on the lines.
   5. If the template has a spot for a stock photo, add `photo: {box: [left, top, width, height]}`.
   6. Set `ready: true`, then **Commit changes**.
6. Run `python -m agent templates` (or check the next daily run's log) to see which templates are ready.

`templates.yaml` already has three filled in to start from: whiteboard money math, lined paper tips, and a two-person text message (its bubbles are already marked; the bubbles don't stretch, so each message stays about one line).

### Optional: stock photos from Pexels

With this on, the agent searches Pexels (free) for photos by topic, like "contractor on a job site" or "work truck", for templates with a photo spot. It skips photos the brand already used and puts the photographer's credit on the review page.

1. Go to pexels.com and click **Join**. Sign up with the brand owner's email.
2. Go to pexels.com/api and ask for a key. Fill in the short form it shows (what it's for: the brand's social media posts). The key shows right away.
3. Copy the key and save it in the brand's copy: **Settings** → **Secrets and variables** → **Actions** → **New repository secret**, name `PEXELS_API_KEY`. Never paste it into a file.
4. In `config/settings.yaml`, under `photos:` → `pexels:`:
   1. Set `enabled: true`.
   2. Under `suggested_searches:`, list searches that fit the brand, like `["contractor on a job site", "work truck", "tools on a workbench", "man on the phone in a truck"]`.
5. For stock photos only, set `brand_photos_first: false`.
6. Commit.

Stock photos of people are never paired with a quote or a review, as if that person said it.

---

## Part 4: Connect the Facebook Page

The agent schedules posts through Meta's **Graph API**. It needs two things: the Page's ID and a Page access token. Do this signed in as a Facebook account that is an admin of the Page.

### Make a Meta app
1. Go to **developers.facebook.com** and log in with the Page admin's Facebook account.
2. If it asks, register as a developer (accept Meta's developer terms; that's the Page owner's step).
3. Click **My Apps**, then **Create App**.
4. Give it a name, like the brand's name plus "Social Agent".
5. When it asks what the app is for, pick the option for managing a Facebook Page (it's named like "Manage everything on your Page"). If it asks for an app type, pick **Business**.
6. Finish creating the app. Leave it in **Development** mode. Because the Page admin is also the app's admin, the app can post to that Page without Meta's App Review.

### Get the Page token
1. Open the **Graph API Explorer** (developers.facebook.com → **Tools** → **Graph API Explorer**).
2. On the right, under **Meta App**, pick the app you just made.
3. Under **User or Page**, pick **Get User Access Token**.
4. Under **Permissions**, add these:
   1. `pages_show_list`
   2. `pages_read_engagement`
   3. `pages_manage_posts`
   4. `publish_video` (only if the brand will post videos)
5. Click **Generate Access Token**, log in, and choose the brand's Page when Facebook asks which Pages to allow.
6. Make the token long-lived:
   1. Click the small **i** next to the token, then **Open in Access Token Tool**.
   2. Click **Extend Access Token** at the bottom, and copy the new token.
7. Get the Page token:
   1. Back in the Graph API Explorer, paste the extended token into the **Access Token** box.
   2. In the request box, type `me/accounts?fields=id,name,access_token` and click **Submit**.
   3. Find the brand's Page in the answer. Its `id` is the **Page ID**. Its `access_token` is the **Page token**. A Page token made from an extended token doesn't expire.
8. (Other way, for someone comfortable with a terminal: run `python -m agent facebook-token` in the brand's copy and paste the short token from step 5. It prints the Page ID and the Page token.)

### Save them as GitHub Secrets
1. In the brand's copy on GitHub, click **Settings**.
2. Click **Secrets and variables**, then **Actions**.
3. Click **New repository secret**.
4. Name: `FACEBOOK_PAGE_ID`. Secret: the Page ID. Click **Add secret**.
5. Click **New repository secret** again.
6. Name: `META_PAGE_ACCESS_TOKEN`. Secret: the Page token. Click **Add secret**.
7. Don't paste either one anywhere else, not in a file, a chat or an email.

The Page token stops working if the person who made it changes their Facebook password or stops being a Page admin. Then do "Get the Page token" again and update the secret.

---

## Part 5: Connect a Claude account so it runs by itself

The daily run uses **Claude Code**, signed in with the brand owner's Claude account. It runs on that account's Claude plan, so it needs a paid plan (Pro, Max, Team or Enterprise).

### Install the Claude GitHub App on the brand's copy
1. Go to **github.com/apps/claude**.
2. Click **Install** (or **Configure** if it's already installed).
3. Pick the account that owns the brand's copy.
4. Choose **Only select repositories**, pick the brand's copy, and click **Install**.

### Make the Claude token
1. On a computer, install Claude Code, following the setup page at **code.claude.com**.
2. Open a terminal and run `claude setup-token`.
3. Sign in with the brand owner's Claude account when the browser opens.
4. Copy the long token it prints.
5. In the brand's copy on GitHub: **Settings** → **Secrets and variables** → **Actions** → **New repository secret**.
6. Name: `CLAUDE_CODE_OAUTH_TOKEN`. Secret: the token. Click **Add secret**.

(Other way: if the brand would rather pay per use than use the Claude plan, add a secret named `ANTHROPIC_API_KEY` with a key from **platform.claude.com** instead, and run the workflow with the `claude-api` option. That bills the Claude Console account.)

### Turn on the daily run
1. In the brand's copy, click **Actions**.
2. If GitHub asks, click **I understand my workflows, go ahead and enable them**.
3. You'll see three workflows: **Social agent (daily)**, **Approve posts** and **Tests**. The daily one now runs by itself every morning.

---

## Part 6: Test it before anything posts

`test_mode: true` in `config/settings.yaml` means the agent does everything except send posts to Facebook. Keep it on for these tests.

### Test 1: in Claude Code on the web (the brand owner's Claude account)
1. Go to **claude.ai/code** signed in with the brand owner's Claude account.
2. Connect GitHub if it asks, and pick the brand's copy.
3. Type: `Install the tools with pip install -r requirements.txt, then run python -m agent check and python -m agent plan, and explain what they say.`
4. Read the answer. It tells you what's still blank and which skills would run today.
5. When the forms are filled in, type: `Run today's cycle exactly as CLAUDE.md says under "Running a cycle". Don't approve or post anything.`
6. Look at what it made in `library/02-ideas`, `03-drafts` and `04-review`.
7. If something sounds off, fix the brand form it came from and run it again.

### Test 2: the real daily run, by hand
1. In the brand's copy, click **Actions**, then **Social agent (daily)**.
2. Click **Run workflow**, keep `claude-code`, and click the green **Run workflow** button.
3. Click the run when it appears, then the **run** job, to watch each step.
4. Check these steps:
   1. **Setup check**: shows what's still blank, and "Facebook keys work. Page: ..." with the Page's name.
   2. **Run today's skills**: Claude's work.
   3. **Schedule approved posts on Facebook**: starts with "Test mode is on", then lists what it would have scheduled.
5. Open `library/04-review/REVIEW.md` to read the posts waiting for a yes.

### Test 3: approve in test mode
(Stories: after approving a Story, click **Actions** → **Stories (twice a day)** → **Run workflow**. In test mode it lists the Story frames it would have posted.)

1. Click **Actions**, then **Approve posts**, then **Run workflow**.
2. In **Post IDs**, type one post's ID from `REVIEW.md` (or `all`). Add your name.
3. Click **Run workflow**.
4. In the run, the **Schedule on Facebook** step shows "would schedule ... for (day and time)". Nothing went to Facebook.

---

## Part 7: Go live

1. Open `config/settings.yaml` in the brand's copy.
2. Change `test_mode: true` to `test_mode: false` and commit.
3. Approve one post with **Approve posts** (Part 6, Test 3).
4. In the run, the last step should say "scheduled on Facebook for (day and time) (post ...)".
5. Check it on Facebook: open **Meta Business Suite** → **Planner** (or **Content** → **Scheduled**). The post should be there at its time.
6. If you want to stop a scheduled post, delete it there. Then delete its folder in `library/06-posted` too, so the reports stay right.

---

## Part 8: Every week

With `two_step_review: true` in `config/settings.yaml` (the starting setting), every post gets two yeses: one for its words, then one for the finished post with its pictures. Nothing is scheduled until both are given. With `false`, posts come to you once, finished.

1. **Each morning** the daily run writes new posts and puts them in `library/04-review`.
2. **Read** `library/04-review/REVIEW.md`. It has two parts:
   1. **Step 1: the words.** Posts with their words only. No pictures are made yet.
   2. **Step 2: finished posts.** Posts whose words you approved, now with their pictures.
3. **To change a post:** open its folder in `04-review`, edit `post.json` (the `caption` line, or the words in `hook`, `slides` or `script`), and commit.
4. **To drop a post:** delete its folder.
5. **To approve:** **Actions** → **Approve posts** → **Run workflow** → type the IDs or `all` → **Run workflow**. The same button works for both steps: it approves whatever each post is waiting for.
   1. **Words approved:** the post goes back to the agent, which makes its pictures on the next daily run and puts it back in `04-review` under Step 2.
   2. **Finished post approved:** it goes to Facebook's scheduler right away, and again every morning.
6. If a post's words change after you approved them, it asks for your yes on the words again before it can be approved.
7. **Once a week**, read the newest report in `library/07-reports`.
8. **Daily summaries** of what ran are in `library/07-reports/run_YYYY-MM-DD.md`.
9. To turn approval off so posts go out without a person's yes, set `approval_required: false` in `config/settings.yaml`. Only do this once you trust what it makes.

### Optional: a weekly copy in Google Drive

Every Monday and Thursday morning, this puts the posts waiting for review into the brand owner's Google Drive: a folder named `Review YYYY-MM-DD` with a Google Doc of the words and details, plus the post pictures. With the two-step review, the doc has the words to approve (Step 1) and the finished posts (Step 2) in their own parts. To change the days, edit the `cron` line in `.github/workflows/drive-review.yml`. Approving still happens on GitHub (step 5 above); notes left in Drive don't reach the agent.

The agent asks Google only for permission to see and change the files and folders it makes itself, nothing else in the Drive. So the first run makes its own folder, **Social agent weekly review**, in **My Drive**, and uses it every week after. You can move that folder anywhere in the Drive.

A Google Drive **project** link (`drive.google.com/drive/project/...`) can't be used as the folder: a project is a list of sources for Gemini, not a folder, and nothing can be uploaded into one. Once the agent's folder exists, add it to the project as a source (step 6 below).

Do these steps signed in to the Google account whose Drive gets the copy (the brand owner's).

1. **Make a Google Cloud project.**
   1. Go to console.cloud.google.com.
   2. Click the project picker at the top, then **New project**.
   3. Name it (for example, Social agent) and click **Create**. Make sure it's the selected project at the top.
2. **Turn on the Drive API.**
   1. Menu → **APIs & Services** → **Library**.
   2. Search for **Google Drive API**, open it and click **Enable**.
3. **Set up the sign-in screen.**
   1. Menu → **APIs & Services** → **OAuth consent screen** (this opens **Google Auth Platform**), then **Get started**.
   2. **App name:** Social agent. **User support email:** the owner's email. Click **Next**.
   3. **Audience:** **External**. Click **Next**.
   4. **Contact information:** the owner's email. Click **Next**, agree to the policy, and click **Create**.
   5. Open **Data Access** → **Add or remove scopes**. Tick the one ending in `/auth/drive.file` (search for `drive.file` if it isn't shown). Click **Update**, then **Save**.
   6. Open **Audience** → under **Publishing status**, click **Publish app**, then **Confirm**. Leaving it in Testing makes the sign-in stop working after 7 days.
4. **Make the app's keys.**
   1. Open **Clients** → **Create client**.
   2. **Application type:** **Desktop app**. **Name:** Social agent. Click **Create**.
   3. Copy the **Client ID** and **Client secret** somewhere private for the next step. Don't put them in the repo.
5. **Sign in once and get the third key** (on your own computer, with Python 3 installed):
   1. On the brand's copy on GitHub: **Code** → **Download ZIP**, then unzip it.
   2. Open a terminal in the unzipped folder.
   3. Run `pip install PyYAML requests google-auth-oauthlib`.
   4. Run `python -m agent google-token`.
   5. Paste the Client ID, then the Client secret (it stays hidden as you paste).
   6. A browser opens. Sign in with the owner's Google account.
   7. If Google says it hasn't verified the app, click **Advanced**, then **Go to Social agent**. It's the owner's own app, so this is expected.
   8. Click **Continue** or **Allow**.
   9. The terminal shows three values: `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` and `GOOGLE_REFRESH_TOKEN`.
6. **Save the three keys** in the brand's copy: **Settings** → **Secrets and variables** → **Actions** → **New repository secret**, once for each, with the exact names above. Then close the terminal. Never paste them into a file.
7. **Turn it on.** In `config/settings.yaml`, under `review_copy:` → `google_drive:`, set `enabled: true`. Leave `folder_id` blank. Commit.
8. **Run it once by hand:** **Actions** → **Review copy in Google Drive** → **Run workflow**. Open the run: the log shows the new folder's link and the review page's link.
9. **Optional, to see it in a Drive project:** open the project in Drive, add sources, and pick the **Social agent weekly review** folder.

### Optional: review emails

After each daily run, the agent emails whatever is newly waiting for a yes, from the Gmail of the same Google account: one email with the words to approve (step 1), and one with the finished posts, pictures attached (step 2). Each post is emailed once per step. Approving still happens on GitHub (step 5 near the top of this part); replies to the emails don't reach the agent.

It uses the same Google sign-in as the Drive copy, plus permission to send mail (not to read it). If you already did the Drive steps above, do steps 1, 2, 4 and 5 below and then run the sign-in again, because the saved sign-in doesn't include sending mail yet.

1. **Turn on the Gmail API:** in the same Google Cloud project, Menu → **APIs & Services** → **Library** → search **Gmail API** → **Enable**.
2. **Add the send permission:** **Google Auth Platform** → **Data Access** → **Add or remove scopes** → tick the one ending in `/auth/gmail.send` → **Update** → **Save**.
3. **Do the Drive steps 1 to 6 above** if you haven't yet (project, sign-in screen, keys, sign-in, saving the 3 keys).
4. **Turn the emails on:** in `config/settings.yaml`, under `review_copy:` → `email:`, set `enabled: true`, and commit. (Turn this on before step 5, so the sign-in asks for the send permission.)
5. **Sign in again:** run `python -m agent google-token` on your computer (same as Drive step 5), sign in with the same Google account, allow sending email, and replace `GOOGLE_REFRESH_TOKEN` in GitHub Secrets with the new value.
6. **Say who gets the emails:** add a repository secret named `REVIEW_EMAIL_TO` with the address (several addresses work, separated by commas). It's a secret so the address isn't written in the repo.
7. The next daily run emails what's waiting. To try it right away: **Actions** → **Social agent (daily)** → **Run workflow**.

---

## Part 9: Run it on Google Cloud instead

Use this only if the brand wants it off GitHub Actions. On Google Cloud the skills run with the Claude API (`python -m agent run`), not a Claude plan, so it's billed per use: either a Claude Console API key, or Claude on Google Cloud's Vertex AI, billed to the Google Cloud account.

1. Make or pick a Google Cloud project, signed in as the brand owner, and turn on billing.
2. Turn on these services in the project: **Cloud Run**, **Cloud Scheduler**, **Secret Manager**, **Artifact Registry** and **Cloud Build**. (For Claude on Vertex AI, also **Vertex AI**, and enable the Claude model in Vertex AI's Model Garden.)
3. Make a GitHub token that can only touch the brand's copy:
   1. GitHub → your picture → **Settings** → **Developer settings** → **Personal access tokens** → **Fine-grained tokens** → **Generate new token**.
   2. **Repository access:** only the brand's copy.
   3. **Permissions:** **Contents**: Read and write.
   4. Generate it and copy it.
4. Save the keys in **Secret Manager** (one secret each): `GITHUB_TOKEN`, `FACEBOOK_PAGE_ID`, `META_PAGE_ACCESS_TOKEN`, and `ANTHROPIC_API_KEY` (skip this one with Vertex AI).
5. For Vertex AI, in the brand's `config/settings.yaml`, set `claude:` → `provider: "vertex"`.
6. Build the runner. In **Cloud Shell**, get a copy of the brand's repo (`git clone` it), go into its folder, and run these two commands, with the project's ID in place of `PROJECT_ID`:
   1. `gcloud artifacts repositories create social-agent --repository-format=docker --location=us-central1`
   2. `gcloud builds submit --config deploy/google-cloud/cloudbuild.yaml --substitutions=_IMAGE=us-central1-docker.pkg.dev/PROJECT_ID/social-agent/runner .`
7. Make the Cloud Run job: **Cloud Run** → **Jobs** → **Create job** → pick the image you built.
   1. **Variables:** `REPO` = owner/name of the brand's copy. For Vertex AI also `GOOGLE_CLOUD_PROJECT` = the project ID and `CLOUD_ML_REGION` = `global`.
   2. **Secrets:** expose each Secret Manager secret from step 4 as an environment variable with the same name.
   3. **Task timeout:** 60 minutes.
8. Run the job once by hand (**Execute**) with `test_mode: true`, and read its logs.
9. Schedule it: **Cloud Scheduler** → **Create job** → frequency `0 8 * * *`, time zone America/New_York, target: the Cloud Run job.
10. Turn off the GitHub daily run so they don't both run: in the brand's copy, **Actions** → **Social agent (daily)** → the **...** menu → **Disable workflow**.

---

## Part 10: If something goes wrong

| What you see | What it means | What to do |
|---|---|---|
| "the brand forms still have N blanks" | Nothing gets made until the brand is set up | Work through `SETUP-TODO.md` (Part 3) |
| "FACEBOOK_PAGE_ID and META_PAGE_ACCESS_TOKEN must both be set" | The Facebook secrets are missing | Part 4, "Save them as GitHub Secrets" |
| "Skipped the Drive copy: ... not set" | The Google keys for the weekly Drive copy are missing | Part 8, "Optional: a weekly copy in Google Drive", steps 5 and 6 |
| "Google didn't accept the saved sign-in" | The Drive sign-in was taken back, or the app was left in Testing | Check step 3.6 in Part 8, then run `python -m agent google-token` again and replace `GOOGLE_REFRESH_TOKEN` |
| "That's a Google Drive project link, not a folder link" | `folder_id` holds a project link | Leave `folder_id` blank in `config/settings.yaml` |
| "Skipped the review email: ... not set" | A Google key or `REVIEW_EMAIL_TO` is missing | Part 8, "Optional: review emails" |
| "Gmail refused (403)" | The Google sign-in doesn't include sending mail | Part 8, "Optional: review emails", steps 1, 2, 4 and 5 |
| "Google Drive said 404" | `folder_id` points to a folder the agent didn't make | Leave `folder_id` blank |
| "The Page access token is expired or wrong" | The token stopped working | Part 4, "Get the Page token" again, then update the secret |
| "The token is missing a permission" | A permission wasn't ticked | Part 4, step 4 of "Get the Page token": add the permissions and make a new token |
| "sent back to 04-review (needs a fresh approval)" | The post changed after it was approved | Read it in `REVIEW.md` and approve it again |
| "sent back to 04-review (uses ...)" | The post uses a word from the never lists | Edit the caption, then approve it |
| "waiting, more than 30 days ahead" | Facebook only takes posts up to 30 days ahead | Nothing; a later run schedules it |
| "waiting, the image files aren't in the package yet" | The picture wasn't made | The next run's media skills make it; if it keeps happening, check the run's log |
| The daily run fails at "Run today's skills" | The Claude token or the Claude GitHub App isn't set up | Part 5 |
| "Approving is done by a person" | Something tried to approve during the daily run | Approve with the Approve posts workflow |

---
© 2026, owner named in `LICENSE`. All rights reserved. Not for resale. See `LICENSE` and `NOTICE`.
