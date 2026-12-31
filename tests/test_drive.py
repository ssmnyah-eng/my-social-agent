import json
from datetime import date

import pytest

from agent import drive
from agent.check import run_check


class FakeResp:
    def __init__(self, status, body):
        self.status_code = status
        self._body = body

    def json(self):
        return self._body


class FakeSession:
    """Records calls and answers like Drive would."""

    def __init__(self, existing=None, token_ok=True):
        self.calls = []
        self.existing = existing or {}   # name -> file
        self.token_ok = token_ok
        self.n = 0

    def post(self, url, **kw):
        self.calls.append(("POST", url, kw))
        if url == drive.TOKEN_URL:
            return FakeResp(200, {"access_token": "at"}) if self.token_ok else FakeResp(400, {"error": "invalid_grant"})
        self.n += 1
        return FakeResp(200, {"id": f"id{self.n}", "name": "x", "webViewLink": f"https://drive.example/id{self.n}"})

    def get(self, url, **kw):
        self.calls.append(("GET", url, kw))
        q = kw["params"]["q"]
        for name, f in self.existing.items():
            if f"name = '{name}'" in q:
                return FakeResp(200, {"files": [f]})
        return FakeResp(200, {"files": []})


def turn_on(root, folder_id=""):
    p = root / "config/settings.yaml"
    t = p.read_text().replace("    enabled: false\n    # Leave folder_id", "    enabled: true\n    # Leave folder_id", 1)
    t = t.replace('folder_id: ""', f'folder_id: "{folder_id}"', 1)
    p.write_text(t)


def add_review_post(root, with_image=True, big=False):
    folder = root / "library/04-review/2027-01-04_facebook_image_test"
    folder.mkdir(parents=True)
    data = {"id": "test-1", "platform": "facebook", "format": "image", "status": "needs_review",
            "caption": "Cost per lead is the wrong number.", "media": [{"file": "slide1.png"}] if with_image else []}
    (folder / "post.json").write_text(json.dumps(data))
    if with_image:
        (folder / "slide1.png").write_bytes(b"x" * (drive.MAX_FILE_BYTES + 1 if big else 10))


KEYS = {"GOOGLE_CLIENT_ID": "cid", "GOOGLE_CLIENT_SECRET": "sec", "GOOGLE_REFRESH_TOKEN": "rt"}


def test_folder_links_and_ids():
    assert drive.folder_id_from("https://drive.google.com/drive/folders/1AbC_def-123456?usp=sharing") == "1AbC_def-123456"
    assert drive.folder_id_from("1AbC_def-123456") == "1AbC_def-123456"
    assert drive.folder_id_from("") == ""
    with pytest.raises(drive.DriveError, match="project"):
        drive.folder_id_from("https://drive.google.com/drive/project/118nucYj_g7axH7WjFmopO4jKrCYyx-o?usp=sharing")


def test_off_by_default_does_nothing(repo):
    s = FakeSession()
    out = drive.copy_review(repo, env=KEYS, session=s)
    assert "off" in out[0] and not s.calls


def test_missing_keys_skip(repo):
    turn_on(repo)
    out = drive.copy_review(repo, env={}, session=FakeSession())
    assert "GOOGLE_REFRESH_TOKEN" in out[0]


def test_makes_own_folder_then_week_folder_doc_and_pictures(repo):
    turn_on(repo)
    add_review_post(repo)
    s = FakeSession()
    out = drive.copy_review(repo, env=KEYS, today=date(2027, 1, 4), session=s)
    posts = [c for c in s.calls if c[0] == "POST" and c[1] != drive.TOKEN_URL]
    # top folder, week folder, one picture, one doc
    assert len(posts) == 4
    assert posts[0][2]["json"]["name"] == "Social agent weekly review"
    assert posts[1][2]["json"]["name"] == "Review 2027-01-04"
    doc_body = posts[3][2]["data"]
    assert drive.GOOGLE_DOC.encode() in doc_body and b"Cost per lead is the wrong number." in doc_body
    assert any("Copied 1 posts and 1 files" in line for line in out)
    # The keys never show up in what's printed.
    assert not any(v in " ".join(out) for v in KEYS.values())


def test_same_day_is_not_copied_twice(repo):
    turn_on(repo)
    s = FakeSession(existing={"Social agent weekly review": {"id": "top"}, "Review 2027-01-04": {"id": "wk"}})
    out = drive.copy_review(repo, env=KEYS, today=date(2027, 1, 4), session=s)
    assert "already in Drive" in out[-1]


def test_big_files_stay_on_github(repo):
    turn_on(repo)
    add_review_post(repo, big=True)
    s = FakeSession()
    drive.copy_review(repo, env=KEYS, today=date(2027, 1, 4), session=s)
    posts = [c for c in s.calls if c[0] == "POST" and c[1] != drive.TOKEN_URL]
    assert len(posts) == 3   # top folder, week folder, doc; no picture
    assert b"Too big to copy" in posts[-1][2]["data"]


def test_bad_sign_in_says_what_to_do(repo):
    turn_on(repo)
    with pytest.raises(drive.DriveError, match="google-token"):
        drive.copy_review(repo, env=KEYS, session=FakeSession(token_ok=False))


def test_check_lists_google_keys_and_refuses_project_link(repo):
    turn_on(repo)
    r = run_check(repo, env={"GITHUB_ACTIONS": "true"})
    assert "GOOGLE_REFRESH_TOKEN" in [n for n, _ in r.missing_secrets]
    turn_on(repo, folder_id="https://drive.google.com/drive/project/118nucYj_g7axH7WjFmopO4jKrCYyx-o")
    r = run_check(repo, env={"GITHUB_ACTIONS": "true"})
    assert any("project" in p for p in r.problems)


def test_review_emails_send_each_step_once(repo):
    import base64
    from email import message_from_bytes
    from agent import email_review
    p = repo / "config/settings.yaml"
    p.write_text(p.read_text().replace("  email:\n    enabled: false", "  email:\n    enabled: true", 1))
    add_review_post(repo)        # a finished post with a picture (step 2)
    words = repo / "library/04-review/2027-01-05_facebook_text_words"
    words.mkdir(parents=True)
    words.joinpath("post.json").write_text(json.dumps({"id": "words-1", "status": "copy_review",
                                                       "caption": "Only the words so far.", "media": []}))
    s = FakeSession()
    env = {**KEYS, "REVIEW_EMAIL_TO": "owner@example.com"}
    out = email_review.send_review(repo, env=env, session=s)
    sends = [c for c in s.calls if c[1] == email_review.SEND]
    assert len(sends) == 2 and "Emailed step 1: 1 posts." in out and "Emailed step 2: 1 posts." in out
    msgs = [message_from_bytes(base64.urlsafe_b64decode(c[2]["json"]["raw"])) for c in sends]
    assert msgs[0]["To"] == "owner@example.com" and "Step 1" in msgs[0]["Subject"]
    assert any(part.get_filename() for part in msgs[1].walk())     # step 2 carries the picture
    # Nothing new: no second email.
    s2 = FakeSession()
    assert email_review.send_review(repo, env=env, session=s2) == ["No new posts to email."]


def test_review_email_needs_address(repo):
    from agent import email_review
    p = repo / "config/settings.yaml"
    p.write_text(p.read_text().replace("  email:\n    enabled: false", "  email:\n    enabled: true", 1))
    assert "REVIEW_EMAIL_TO" in email_review.send_review(repo, env=KEYS, session=FakeSession())[0]
    with pytest.raises(email_review.EmailError):
        email_review.recipients({"REVIEW_EMAIL_TO": "not an address"})
