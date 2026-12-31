import json
from datetime import datetime, timezone

from agent import library, plan, post
from agent.facebook import Scheduled
from conftest import fill_brand

NOW = datetime(2030, 1, 1, 12, 0, tzinfo=timezone.utc)


class FakePage:
    def __init__(self):
        self.sent = []

    def schedule(self, **kw):
        self.sent.append(kw)
        return Scheduled("123_" + str(len(self.sent)), kw["when"], "text")


def make_pkg(root, stage, pid, **fields):
    d = library.paths.stage_dir(stage, root) / pid
    d.mkdir(parents=True)
    data = {"id": pid, "status": "needs_review", "platform": "facebook", "format": "text",
            "planned_date": "2030-01-03", "caption": "Hello there", "hashtags": ["tips"]}
    data.update(fields)
    (d / "post.json").write_text(json.dumps(data))
    return library.Package(d, data)


def facebook_only(root):
    s = root / "config/settings.yaml"
    t = s.read_text()
    t = t.replace("  instagram:\n    enabled: true", "  instagram:\n    enabled: false")
    t = t.replace("  pinterest:\n    enabled: true", "  pinterest:\n    enabled: false")
    t = t.replace("test_mode: true", "test_mode: false")
    s.write_text(t)


def test_approved_post_is_scheduled_once(repo):
    facebook_only(repo)
    pkg = make_pkg(repo, "review", "2030-01-03_facebook_text_hello")
    library.approve(pkg, by="test", root=repo)
    fb = FakePage()
    log = post.run(repo, page=fb, now=NOW)
    assert len(fb.sent) == 1 and "#tips" in fb.sent[0]["message"]
    assert "scheduled on Facebook" in log[0]
    done = library.list_packages("posted", repo)[0]
    assert done.data["status"] == "scheduled" and done.data["posted"]["post_id"] == "123_1"
    # second run sends nothing
    post.run(repo, page=fb, now=NOW)
    assert len(fb.sent) == 1


def test_changed_after_approval_goes_back(repo):
    facebook_only(repo)
    pkg = make_pkg(repo, "review", "p1")
    pkg = library.approve(pkg, root=repo)
    pkg.data["caption"] = "Something else"
    pkg.save()
    fb = FakePage()
    post.run(repo, page=fb, now=NOW)
    assert fb.sent == [] and library.list_packages("review", repo)[0].id == "p1"


def test_status_approved_without_approve_command_goes_back_when_approval_is_on(repo):
    facebook_only(repo)
    make_pkg(repo, "approved", "p2", status="approved")
    fb = FakePage()
    post.run(repo, page=fb, now=NOW)
    assert fb.sent == []


def test_banned_words_block_posting(repo):
    facebook_only(repo)
    w = repo / "brand/words.md"
    w.write_text(w.read_text().replace('## Words to never use\n- [ ]', '## Words to never use\n- cheap, scam'))
    pkg = make_pkg(repo, "review", "p3", caption="Not a scam at all")
    library.approve(pkg, root=repo)
    fb = FakePage()
    log = post.run(repo, page=fb, now=NOW)
    assert fb.sent == [] and "scam" in log[0]


def test_image_post_waits_for_its_image(repo):
    facebook_only(repo)
    pkg = make_pkg(repo, "review", "p4", format="image", media=["post.jpg"])
    library.approve(pkg, root=repo)
    log = post.run(repo, page=FakePage(), now=NOW)
    assert "image files aren't in the package yet" in log[0]


def test_plan_stops_while_brand_is_blank(repo):
    p = plan.make_plan(repo, now=NOW)
    assert p.steps == [] and "brand forms still have" in p.stopped


def test_plan_runs_intake_when_answers_exist(repo):
    (repo / "library/01-research/intake-answers.md").write_text("answers")
    p = plan.make_plan(repo, now=NOW)
    assert [s.skill for s in p.steps] == ["intake"]


def test_plan_after_brand_is_filled(repo):
    fill_brand(repo)
    p = plan.make_plan(repo, now=NOW)
    names = [s.skill for s in p.steps]
    assert names[:3] == ["audience-voice", "research", "planning"]
    pkg = make_pkg(repo, "review", "p5")
    library.approve(pkg, root=repo)
    p = plan.make_plan(repo, now=NOW)
    assert any(s.skill == "posting" and s.runs_with == "code" for s in p.steps)


def test_test_mode_sends_nothing(repo):
    facebook_only(repo)
    s = repo / "config/settings.yaml"
    s.write_text(s.read_text().replace("test_mode: false", "test_mode: true"))
    pkg = make_pkg(repo, "review", "p6")
    library.approve(pkg, root=repo)
    fb = FakePage()
    log = post.run(repo, page=fb, now=NOW)
    assert fb.sent == [] and "Test mode is on" in log[0] and "would schedule a text post" in log[1]
    assert library.list_packages("approved", repo)[0].id == "p6"


def test_review_sheet_shows_caption_and_pictures(repo):
    make_pkg(repo, "review", "p7", format="carousel", media=["slide-01.jpg", "slide-02.jpg"], caption="Line one")
    f = library.write_review_sheet(repo)
    text = f.read_text()
    assert "## p7" in text and "> Line one" in text
    assert "![slide-01.jpg](p7/slide-01.jpg)" in text and "![slide-02.jpg](p7/slide-02.jpg)" in text


class FakeStoryPage:
    def __init__(self):
        self.stories = []

    def photo_story(self, image):
        self.stories.append(image.name)
        return f"s{len(self.stories)}"

    def video_story(self, video):
        self.stories.append(video.name)
        return f"v{len(self.stories)}"


def story_pkg(repo, pid, n):
    pkg = make_pkg(repo, "review", pid, format="story", planned_date="2030-01-01",
                   media=[f"story-0{i}.jpg" for i in range(1, n + 1)], caption="")
    for i in range(1, n + 1):
        (pkg.folder / f"story-0{i}.jpg").write_bytes(b"x")
    return library.approve(pkg, root=repo)


def test_stories_post_three_per_run(repo):
    facebook_only(repo)
    story_pkg(repo, "s1", 4)
    story_pkg(repo, "s2", 2)
    fb = FakeStoryPage()
    post.post_stories(repo, page=fb, now=NOW)
    assert fb.stories == ["story-01.jpg", "story-02.jpg", "story-03.jpg"]
    post.post_stories(repo, page=fb, now=NOW)
    assert fb.stories[3:] == ["story-04.jpg", "story-01.jpg", "story-02.jpg"]
    assert {p.id for p in library.list_packages("posted", repo)} == {"s1", "s2"}
    # the regular posting run leaves Stories alone
    story_pkg(repo, "s3", 1)
    fake = FakePage()
    post.run(repo, page=fake, now=NOW)
    assert fake.sent == [] and library.list_packages("approved", repo)[0].id == "s3"


def test_story_api_calls():
    from agent.facebook import FacebookPage
    from test_facebook import FakeResp, FakeSession
    import tempfile, pathlib
    img = pathlib.Path(tempfile.mkdtemp()) / "story-01.jpg"
    img.write_bytes(b"x")
    s = FakeSession([FakeResp(200, {"id": "ph1"}), FakeResp(200, {"success": True, "post_id": "st1"})])
    fb = FacebookPage("123", "T", session=s, sleep=lambda _: None)
    assert fb.photo_story(img) == "st1"
    assert s.calls[0]["data"]["published"] == "false" and s.calls[1]["url"].endswith("/123/photo_stories")
    assert s.calls[1]["data"]["photo_id"] == "ph1"


def _two_step_draft(repo, fmt="image", media=False):
    import json
    folder = repo / "library/03-drafts/2027-01-04_facebook_image_twostep"
    folder.mkdir(parents=True)
    d = {"id": "twostep", "platform": "facebook", "format": fmt, "status": "draft",
         "caption": "Cost per lead is the wrong number.", "planned_date": "2027-01-06",
         "media": [{"file": "image-01.jpg"}]}
    (folder / "post.json").write_text(json.dumps(d))
    if media:
        (folder / "image-01.jpg").write_bytes(b"x")
    return folder


def test_two_step_words_first_then_pictures(repo):
    import json
    from agent import library, plan
    from agent.config import Settings
    fill_brand(repo)
    assert Settings(repo).two_step_review
    folder = _two_step_draft(repo)
    pl = plan.make_plan(repo)
    names = [s.skill for s in pl.steps]
    # No pictures until the words are approved; the words go to quality-check first.
    assert "static-posts" not in names and "quality-check" in names

    # Quality-check sends the words for review.
    d = json.loads((folder / "post.json").read_text()); d["status"] = "copy_review"
    (folder / "post.json").write_text(json.dumps(d))
    pkg = library.move(library.find("twostep", repo), "review", repo)
    sheet = library.write_review_sheet(repo).read_text()
    assert "Step 1: the words" in sheet

    # A person approves the words: back to drafts, and now the pictures are due.
    pkg = library.approve(pkg, by="Boss", root=repo, two_step=True)
    assert pkg.status == "copy_approved" and pkg.stage == "drafts"
    assert "static-posts" in [s.skill for s in plan.make_plan(repo).steps]

    # Pictures made, checked, back for the second yes, then approved.
    (pkg.folder / "image-01.jpg").write_bytes(b"x")
    pkg.data["status"] = "needs_review"; pkg.save()
    pkg = library.move(pkg, "review", repo)
    pkg = library.approve(pkg, by="Boss", root=repo, two_step=True)
    assert pkg.status == "approved" and library.approval_still_valid(pkg)


def test_two_step_words_changed_after_yes_need_a_new_yes(repo):
    import pytest
    from agent import library
    _two_step_draft(repo, media=True)
    pkg = library.find("twostep", repo)
    pkg.data["status"] = "copy_review"; pkg.save()
    pkg = library.approve(pkg, root=repo, two_step=True)
    pkg.data["caption"] = "Different words now."
    pkg.data["status"] = "needs_review"; pkg.save()
    pkg = library.move(pkg, "review", repo)
    with pytest.raises(library.ApprovalError, match="words changed"):
        library.approve(pkg, root=repo, two_step=True)


def test_agent_cannot_approve_words_itself(repo):
    import json
    import pytest
    from agent.config import Settings
    from agent.engine_api import Sandbox
    box = Sandbox(repo, Settings(repo))
    with pytest.raises(PermissionError):
        box.write_file("library/03-drafts/x/post.json", json.dumps({"status": "copy_approved"}))
