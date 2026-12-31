import json

import pytest

from agent import pexels, templates


class Resp:
    def __init__(self, status=200, body=None, content=b""):
        self.status_code = status
        self._body = body or {}
        self.content = content

    def json(self):
        return self._body


class FakePexels:
    def __init__(self, photos):
        self.photos = photos
        self.calls = []

    def get(self, url, **kw):
        self.calls.append((url, kw))
        if url == pexels.SEARCH:
            return Resp(200, {"photos": self.photos})
        return Resp(200, content=b"jpegbytes")


PHOTOS = [
    {"id": 1, "url": "https://www.pexels.com/photo/1/", "photographer": "A", "photographer_url": "u",
     "alt": "truck", "src": {"large2x": "https://images.pexels.com/photos/1/a.jpeg"}},
    {"id": 2, "url": "https://www.pexels.com/photo/2/", "photographer": "B", "photographer_url": "u",
     "alt": "tools", "src": {"large2x": "https://images.pexels.com/photos/2/b.jpeg"}},
]


def pexels_on(root):
    p = root / "config/settings.yaml"
    p.write_text(p.read_text().replace("  pexels:\n    enabled: false", "  pexels:\n    enabled: true", 1))


def make_pkg(root, name="2027-01-04_facebook_image_test", data=None, stage="03-drafts"):
    f = root / "library" / stage / name
    f.mkdir(parents=True)
    d = {"id": name, "platform": "facebook", "format": "image", "status": "draft", "media": []}
    d.update(data or {})
    (f / "post.json").write_text(json.dumps(d))
    return f


def test_pexels_off_by_default(repo):
    make_pkg(repo)
    with pytest.raises(pexels.PexelsError, match="off"):
        pexels.find_photo("2027-01-04_facebook_image_test", "work truck", root=repo,
                          env={"PEXELS_API_KEY": "k"}, session=FakePexels(PHOTOS))


def test_pexels_saves_photo_and_credit_and_skips_used(repo):
    pexels_on(repo)
    folder = make_pkg(repo)
    # Photo 1 was used on an older post, so photo 2 is picked.
    make_pkg(repo, "2026-12-01_facebook_image_old", {"credits": [{"source": "pexels", "id": 1}]}, "06-posted")
    s = FakePexels(PHOTOS)
    line = pexels.find_photo("2027-01-04_facebook_image_test", "work truck", root=repo,
                             env={"PEXELS_API_KEY": "k"}, session=s)
    assert "by B on Pexels" in line
    data = json.loads((folder / "post.json").read_text())
    assert data["photo"] == "photo.jpg" and data["credits"][0]["id"] == 2
    assert (folder / "photo.jpg").read_bytes() == b"jpegbytes"
    assert s.calls[0][1]["headers"]["Authorization"] == "k"


def test_pexels_needs_key_and_refuses_odd_links(repo):
    pexels_on(repo)
    make_pkg(repo)
    with pytest.raises(pexels.PexelsError, match="PEXELS_API_KEY"):
        pexels.find_photo("2027-01-04_facebook_image_test", "truck", root=repo, env={}, session=FakePexels(PHOTOS))
    bad = [{"id": 9, "src": {"large2x": "https://evil.example/x.jpg"}}]
    with pytest.raises(pexels.PexelsError, match="usable image link"):
        pexels.find_photo("2027-01-04_facebook_image_test", "truck", root=repo,
                          env={"PEXELS_API_KEY": "k"}, session=FakePexels(bad))


def ready_text_template(root):
    (root / "brand/templates/text message conversation.png").write_bytes(b"\x89PNG fake")
    p = root / "brand/templates/templates.yaml"
    t = p.read_text().replace("    ready: false   # set to true once the image is in this folder",
                              "    ready: true", 1)
    p.write_text(t)


def test_templates_need_ready_and_image(repo):
    with pytest.raises(templates.TemplateError, match="none yet"):
        templates.pick("text message", repo)
    ready_text_template(repo)
    assert templates.pick("text message", repo)["file"] == "text message conversation.png"
    with pytest.raises(templates.TemplateError):
        templates.pick("whiteboard money math", repo)   # not ready


def test_graphic_places_words_in_their_boxes(repo):
    ready_text_template(repo)
    folder = make_pkg(repo, data={"graphic": {"template": "text message", "text": {
        "first": "Got 3 calls from that lead <already>", "reply_short": "Wait, what?",
        "reply_long": "Call the people on your own site first."}}})
    seen = {}

    def fake_render(page, out, w, h):
        seen["html"] = page.read_text()
        seen["size"] = (w, h)
        out.write_bytes(b"img")
        return []

    lines = templates.make_graphic("2027-01-04_facebook_image_test", root=repo, render=fake_render)
    html = seen["html"]
    assert seen["size"] == (1080, 1080)
    assert "left:138px;top:297px;width:511px;height:88px" in html
    assert "&lt;already&gt;" in html            # words are escaped, not run as code
    assert "fonts.googleapis.com/css2?family=Inter" in html
    data = json.loads((folder / "post.json").read_text())
    assert data["media"][0]["file"] == "image-01.jpg"
    assert any("Saved image-01.jpg" in x for x in lines)


def test_graphic_flags_words_that_dont_fit(repo):
    ready_text_template(repo)
    folder = make_pkg(repo, data={"graphic": {"template": "text message", "text": {"reply_short": "far too many words here"}}})
    templates.make_graphic("2027-01-04_facebook_image_test", root=repo,
                           render=lambda page, out, w, h: (out.write_bytes(b"i"), ["reply_short"])[1])
    data = json.loads((folder / "post.json").read_text())
    assert "reply_short" in data["checks"]["graphic"]


def test_unset_box_is_reported(repo):
    (repo / "brand/templates/whiteboard money math.png").write_bytes(b"x")
    p = repo / "brand/templates/templates.yaml"
    p.write_text(p.read_text().replace("    ready: false\n    size: [1080, 1350]\n    text:\n      title: {box: null, font: \"Inter\"",
                                       "    ready: true\n    size: [1080, 1350]\n    text:\n      title: {box: null, font: \"Inter\"", 1))
    make_pkg(repo, data={"graphic": {"template": "whiteboard", "text": {"title": "Price for profit"}}})
    with pytest.raises(templates.TemplateError, match="isn't set yet"):
        templates.make_graphic("2027-01-04_facebook_image_test", root=repo, render=lambda *a: [])


def test_template_with_photo_spot_gets_a_pexels_photo(repo):
    ready_text_template(repo)
    p = repo / "brand/templates/templates.yaml"
    p.write_text(p.read_text().replace("    size: [1080, 1080]\n", "    size: [1080, 1080]\n    photo: {box: [0, 0, 1080, 260]}\n", 1))
    folder = make_pkg(repo, data={"graphic": {"template": "text message", "text": {"first": "Hi"},
                                              "photo_search": "work truck"}})

    def finder(pid, search, root=None, env=None):
        (folder / "photo.jpg").write_bytes(b"p")
        d = json.loads((folder / "post.json").read_text()); d["photo"] = "photo.jpg"
        (folder / "post.json").write_text(json.dumps(d))
        return f"Saved photo.jpg ({search})"

    seen = {}
    lines = templates.make_graphic("2027-01-04_facebook_image_test", root=repo, photo_finder=finder,
                                   render=lambda page, out, w, h: (seen.setdefault("h", page.read_text()), [])[1])
    assert "Saved photo.jpg (work truck)" in lines
    assert 'class="photo"' in seen["h"] and "photo.jpg" in seen["h"]


def test_highlight_and_cover(repo):
    (repo / "brand/templates/arrows one-liner.png").write_bytes(b"x")
    p = repo / "brand/templates/templates.yaml"
    p.write_text(p.read_text() + '''
  - file: "arrows one-liner.png"
    ready: true
    size: [1200, 1200]
    cover:
      - {box: [175, 1058, 850, 72], color: "#F4F3E7"}
    text:
      caption: {box: [100, 1060, 1000, 68], font: "Inter", size: 44, align: "center", highlight: "#38B6FF"}
''')
    make_pkg(repo, data={"graphic": {"template": "arrows one liner", "text": {"caption": "Track the cost per job."}}})
    seen = {}
    templates.make_graphic("2027-01-04_facebook_image_test", root=repo,
                           render=lambda page, out, w, h: (seen.setdefault("h", page.read_text()), [])[1])
    h = seen["h"]
    assert 'class="cover"' in h and "#F4F3E7" in h
    assert "background:#38B6FF" in h and "Track the cost per job." in h


def test_paid_font_falls_back_to_free_google_font(repo):
    spec = {"font": "Linotype Feltpen", "font_file": "assets/fonts/feltpen.ttf", "fallback_font": "Caveat", "weight": 700}
    heads, family = templates._font_css(spec, repo)
    assert family.startswith('"Linotype Feltpen", "Caveat"')
    assert any("family=Caveat:wght@700" in h for h in heads)
    (repo / "brand/assets/fonts").mkdir(parents=True, exist_ok=True)
    (repo / "brand/assets/fonts/feltpen.ttf").write_bytes(b"font")
    heads, _ = templates._font_css(spec, repo)
    assert any("@font-face" in h and "feltpen.ttf" in h for h in heads)


def test_business_name_comes_from_the_brand_kit(repo):
    ready_text_template(repo)
    p = repo / "brand/templates/templates.yaml"
    p.write_text(p.read_text().replace("      reply_short:", "      business_name: {box: [240, 960, 600, 44], size: 24}\n      reply_short:", 1))
    kit = repo / "brand/brand-kit.yaml"
    kit.write_text(kit.read_text().replace('brand_name: "[BRAND NAME]"', 'brand_name: "Test Brand Co"', 1))
    make_pkg(repo, data={"graphic": {"template": "text message", "text": {"first": "Hi"}}})
    seen = {}
    templates.make_graphic("2027-01-04_facebook_image_test", root=repo,
                           render=lambda page, out, w, h: (seen.setdefault("h", page.read_text()), [])[1])
    assert "Test Brand Co" in seen["h"]


def test_logo_spot_uses_the_brand_logo(repo):
    ready_text_template(repo)
    p = repo / "brand/templates/templates.yaml"
    p.write_text(p.read_text().replace("    size: [1080, 1080]\n", "    size: [1080, 1080]\n    logo: {box: [470, 930, 140, 140], file: \"assets/logo.jpg\"}\n", 1))
    make_pkg(repo, data={"graphic": {"template": "text message", "text": {"first": "Hi"}}})
    with pytest.raises(templates.TemplateError, match="logo file"):
        templates.make_graphic("2027-01-04_facebook_image_test", root=repo, render=lambda *a: [])
    (repo / "brand/assets").mkdir(exist_ok=True)
    (repo / "brand/assets/logo.jpg").write_bytes(b"jpg")
    seen = {}
    templates.make_graphic("2027-01-04_facebook_image_test", root=repo,
                           render=lambda page, out, w, h: (seen.setdefault("h", page.read_text()), [])[1])
    assert 'class="logo"' in seen["h"] and "logo.jpg" in seen["h"]


def test_chat_bubble_is_redrawn_to_fit_the_words(repo):
    (repo / "brand/templates/text convo.png").write_bytes(b"x")
    p = repo / "brand/templates/templates.yaml"
    p.write_text(p.read_text() + '''
  - file: "text convo.png"
    ready: true
    size: [1080, 1080]
    text:
      second: {box: [138, 717, 511, 88], font: "Inter", size: 40,
               bubble: {box: [108, 698, 571, 128], color: "#E0E1E6", page_color: "#FFFFFF", radius: 22}}
''')
    make_pkg(repo, data={"graphic": {"template": "text convo", "text": {"second": "4 guys beat me to it."}}})
    seen = {}
    templates.make_graphic("2027-01-04_facebook_image_test", root=repo,
                           render=lambda page, out, w, h: (seen.setdefault("h", page.read_text()), [])[1])
    h = seen["h"]
    # the drawn bubble is painted over, and a new one is drawn around the words only
    assert "left:105px;top:695px;width:577px;height:134px;background:#FFFFFF" in h
    assert "display:inline-flex" in h and "background:#E0E1E6" in h and "border-radius:22px" in h
    assert "padding:0 30px" in h and "4 guys beat me to it." in h
