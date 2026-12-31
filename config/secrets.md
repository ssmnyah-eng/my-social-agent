# Keys the Agent Needs

Add each key in **GitHub → Settings → Secrets and variables → Actions** using the exact name below. Never paste a real key into this file or any other file in the repo.

## The minimum for a Facebook-only brand
| Secret name | What it's for |
|---|---|
| `CLAUDE_CODE_OAUTH_TOKEN` | Runs the skills on the Claude account's plan (made with `claude setup-token`). Or use `ANTHROPIC_API_KEY` instead to pay per use. |
| `FACEBOOK_PAGE_ID` | Which Facebook Page to post to |
| `META_PAGE_ACCESS_TOKEN` | The long-lived Page token that lets the agent schedule posts (needs `pages_manage_posts` and `pages_read_engagement`) |

Step-by-step for each one: `docs/START-HERE.md`, Parts 4 and 5. `python -m agent check` lists the ones that are still missing.

## Every key the agent can use
| Secret name | What it's for | Where to get it |
|---|---|---|
| `CLAUDE_CODE_OAUTH_TOKEN` | Claude Code runs every skill on the Claude account's plan | Run `claude setup-token` on a computer signed in to that Claude account |
| `ANTHROPIC_API_KEY` | The other way: `python -m agent run` pays per use | platform.claude.com → API Keys |
| `META_APP_ID` | Only for `python -m agent facebook-token` (making the Page token). Not needed as a secret. | developers.facebook.com → My Apps → your app |
| `META_APP_SECRET` | Same as above. Not needed as a secret. | Same app → App settings → Basic |
| `META_PAGE_ACCESS_TOKEN` | Posting to the Facebook Page and its connected Instagram | Graph API Explorer → long-lived Page token (docs/START-HERE.md, Part 4) |
| `FACEBOOK_PAGE_ID` | Which Facebook Page to post to | Page → About → Page transparency, or Graph API Explorer |
| `INSTAGRAM_BUSINESS_ACCOUNT_ID` | Which Instagram account to post to (must be a Business or Creator account linked to the Page) | Graph API Explorer → `me/accounts?fields=instagram_business_account` |
| `PINTEREST_ACCESS_TOKEN` | Pinterest posting | developers.pinterest.com → My apps |
| `PEXELS_API_KEY` | Free stock photos for templates with a photo spot (`python -m agent photo`) | pexels.com/api (docs/START-HERE.md, Part 3) |
| `GOOGLE_SERVICE_ACCOUNT_JSON` | Reading and saving files in the brand's Drive folders | Google Cloud Console → IAM → Service accounts → Keys (share the brand's Drive folders with the service account's email) |
| `GOOGLE_CLIENT_ID` | The review copy in Google Drive and the review emails (both optional) | Google Cloud Console → Google Auth Platform → Clients (docs/START-HERE.md, Part 8) |
| `GOOGLE_CLIENT_SECRET` | Same as above | Same client |
| `GOOGLE_REFRESH_TOKEN` | Same as above: the owner's one-time Google sign-in | Run `python -m agent google-token` on your own computer |
| `REVIEW_EMAIL_TO` | Who gets the review emails (one address, or several with commas) | Your own email address |
| `MEDIA_STORAGE_KEY` | Uploading media to the public storage the platforms download from | Your storage provider |

## Plug-in slots (add when connected)
| Secret name | What it's for |
|---|---|
| `TIKTOK_ACCESS_TOKEN` | TikTok posting (needs TikTok's app review for direct posting) |
| `YOUTUBE_CLIENT_SECRET_JSON` | YouTube Shorts uploads |
| `LINKEDIN_ACCESS_TOKEN` | LinkedIn posting |
| `SCHEDULER_APP_KEY` | A scheduling app, if one is used instead of direct posting |
| `VIDEO_EDITOR_KEY` | The team's video editor, if it needs a key |
