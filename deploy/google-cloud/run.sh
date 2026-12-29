#!/usr/bin/env bash
# One daily run on Google Cloud: get the brand's repo, run the skills, schedule posts, save the library.
# Needs these environment variables (set them from Secret Manager, never in a file):
#   REPO                     owner/name of the brand's repo
#   GITHUB_TOKEN             a fine-grained GitHub token with Contents: read and write on that repo only
#   FACEBOOK_PAGE_ID, META_PAGE_ACCESS_TOKEN
#   ANTHROPIC_API_KEY        or, with claude.provider: "vertex" in settings.yaml, GOOGLE_CLOUD_PROJECT (+ CLOUD_ML_REGION)
set -euo pipefail
: "${REPO:?Set REPO to the brand repo, like owner/name}"
: "${GITHUB_TOKEN:?Set GITHUB_TOKEN}"
git clone --quiet --depth 1 "https://x-access-token:${GITHUB_TOKEN}@github.com/${REPO}.git" /work
cd /work
python -m agent check || true
python -m agent run || true
python -m agent post
python -m agent review-sheet
git config user.name "social-agent"
git config user.email "social-agent@users.noreply.github.com"
git add library SETUP-TODO.md brand config/settings.yaml skills/engagement/templates/replies.md
git diff --cached --quiet || git commit -q -m "Agent run $(date -u +%Y-%m-%d) (Google Cloud)"
git push -q
