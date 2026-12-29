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


def test_new_brand_starts_with_the_research_brief(repo):
    p = plan.make_plan(repo, now=NOW)
    assert [s.skill for s in p.steps] == ["research"] and "brand research brief" in p.steps[0].why
    assert "picks a theme" in p.stopped


def test_plan_stops_while_brand_is_blank(repo):
    (repo / "library/01-research/brand-research.md").write_text("brief")
    p = plan.make_plan(repo, now=NOW)
    assert p.steps == [] and "brand forms still have" in p.stopped


def test_plan_runs_intake_when_answers_exist(repo):
    (repo / "library/01-research/brand-research.md").write_text("brief")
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
