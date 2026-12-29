from datetime import datetime, timedelta, timezone

import pytest

from agent.facebook import FacebookError, FacebookPage


class FakeResp:
    def __init__(self, status, body):
        self.status_code, self._body = status, body
        self.ok = status < 400
        self.text = str(body)

    def json(self):
        return self._body


class FakeSession:
    def __init__(self, replies):
        self.replies, self.calls = list(replies), []

    def request(self, method, url, data=None, params=None, files=None, timeout=None):
        self.calls.append({"method": method, "url": url, "data": data, "params": params, "files": files})
        return self.replies.pop(0)


WHEN = datetime(2030, 1, 6, 17, 0, tzinfo=timezone.utc)


def page(replies):
    s = FakeSession(replies)
    return FacebookPage("123", "SECRET-TOKEN", session=s, sleep=lambda _: None), s


def test_text_post_is_scheduled_not_published():
    fb, s = page([FakeResp(200, {"id": "123_9"})])
    res = fb.schedule(message="hello", when=WHEN)
    c = s.calls[0]
    assert c["url"].endswith("/v26.0/123/feed")
    assert c["data"]["published"] == "false"
    assert c["data"]["scheduled_publish_time"] == int(WHEN.timestamp())
    assert res.post_id == "123_9" and res.kind == "text"


def test_photo_and_multi_photo(tmp_path):
    a, b = tmp_path / "a.jpg", tmp_path / "b.jpg"
    a.write_bytes(b"x"); b.write_bytes(b"y")
    fb, s = page([FakeResp(200, {"id": "p1", "post_id": "123_1"})])
    assert fb.schedule(message="m", when=WHEN, images=[a]).post_id == "123_1"
    assert s.calls[0]["url"].endswith("/123/photos") and s.calls[0]["data"]["published"] == "false"

    fb, s = page([FakeResp(200, {"id": "m1"}), FakeResp(200, {"id": "m2"}), FakeResp(200, {"id": "123_2"})])
    res = fb.schedule(message="m", when=WHEN, images=[a, b])
    assert s.calls[0]["data"]["temporary"] == "true"
    feed = s.calls[2]["data"]
    assert feed["attached_media[0]"] == '{"media_fbid":"m1"}' and feed["attached_media[1]"] == '{"media_fbid":"m2"}'
    assert res.kind == "multi-photo"


def test_video_goes_to_video_host(tmp_path):
    v = tmp_path / "v.mp4"; v.write_bytes(b"x")
    fb, s = page([FakeResp(200, {"id": "vid1"})])
    fb.schedule(message="m", when=WHEN, video=v)
    assert s.calls[0]["url"].startswith("https://graph-video.facebook.com/v26.0/123/videos")


def test_bad_token_is_not_retried_and_is_hidden():
    fb, s = page([FakeResp(400, {"error": {"code": 190, "message": "Bad token SECRET-TOKEN"}})])
    with pytest.raises(FacebookError) as e:
        fb.schedule(message="m", when=WHEN)
    assert e.value.permanent and len(s.calls) == 1
    assert "SECRET-TOKEN" not in str(e.value)


def test_busy_error_is_retried():
    fb, s = page([FakeResp(400, {"error": {"code": 4, "message": "busy"}}), FakeResp(200, {"id": "ok"})])
    assert fb.schedule(message="m", when=WHEN).post_id == "ok"
    assert len(s.calls) == 2


def test_window():
    now = datetime(2030, 1, 1, tzinfo=timezone.utc)
    assert FacebookPage.fit_window(now + timedelta(days=31), now)[0] is None
    t, note = FacebookPage.fit_window(now - timedelta(hours=1), now)
    assert t == now + timedelta(minutes=15) and note
    assert FacebookPage.fit_window(now + timedelta(days=2), now) == (now + timedelta(days=2), "")


def test_missing_keys():
    with pytest.raises(FacebookError):
        FacebookPage("", "")
