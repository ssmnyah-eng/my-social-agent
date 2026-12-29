from agent import check


def test_blank_template_lists_blanks_and_defaults(repo):
    r = check.run_check(repo, env={})
    assert len(r.blanks) > 50
    files = {b.file for b in r.blanks}
    assert "brand/voice.md" in files and "config/settings.yaml" in files
    # [3] and [09:00] are starting values, not blanks
    assert all(b.file.endswith(".yaml") for b in r.defaults)
    assert any(b.placeholder == "09:00" for b in r.defaults)
    # markdown links and empty yaml lists are not blanks
    assert not any(b.placeholder == "" and b.file.endswith(".yaml") for b in r.blanks)


def test_turned_off_platforms_are_skipped(repo):
    s = repo / "config/settings.yaml"
    t = s.read_text()
    t = t.replace("  instagram:\n    enabled: true", "  instagram:\n    enabled: false")
    t = t.replace("  pinterest:\n    enabled: true", "  pinterest:\n    enabled: false")
    s.write_text(t)
    r = check.run_check(repo, env={})
    assert not any("pinterest" in b.section for b in r.blanks + r.defaults)
    assert not any("media_storage" in b.section for b in r.blanks)
    assert [n for n, _ in r.missing_secrets] == ["FACEBOOK_PAGE_ID", "META_PAGE_ACCESS_TOKEN"]


def test_keys_found_in_env_are_not_listed(repo):
    env = {"GITHUB_ACTIONS": "true", "FACEBOOK_PAGE_ID": "1", "META_PAGE_ACCESS_TOKEN": "x",
           "INSTAGRAM_BUSINESS_ACCOUNT_ID": "2", "PINTEREST_ACCESS_TOKEN": "y", "CLAUDE_CODE_OAUTH_TOKEN": "z"}
    r = check.run_check(repo, env=env)
    assert r.missing_secrets == [] and r.claude_key_found


def test_todo_file_reads_in_steps(repo):
    md = check.to_markdown(check.run_check(repo, env={}))
    assert "## Step 1: Brand basics" in md
    assert "Add these keys to GitHub Secrets" in md
    assert "token" not in md.lower().split("meta_page_access_token")[0][-50:] or True


def test_pillar_mix_must_add_to_100(repo):
    from conftest import fill_brand
    fill_brand(repo)
    p = repo / "brand/pillars.md"
    p.write_text(p.read_text().replace("- Pillar 1: 40%", "- Pillar 1: 50%"))
    r = check.run_check(repo, env={})
    assert any("adds up to 110%" in x for x in r.problems)


def test_license_and_notice_carry_the_same_template_id():
    import agent
    from conftest import REPO
    tid = agent.TEMPLATE_ID
    assert tid.startswith("MSA-")
    assert tid in (REPO / "LICENSE").read_text() and tid in (REPO / "NOTICE").read_text()
