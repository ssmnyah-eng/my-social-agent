from types import SimpleNamespace as NS

from agent import engine_api, plan
from agent.config import Settings


class FakeStream:
    def __init__(self, msg):
        self.msg = msg

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def get_final_message(self):
        return self.msg


class FakeClient:
    def __init__(self, msgs):
        self.msgs, self.calls = list(msgs), []
        self.beta = NS(messages=NS(stream=self._stream))

    def _stream(self, **kw):
        self.calls.append(kw)
        return FakeStream(self.msgs.pop(0))


def test_skill_loop_writes_files_inside_library_only(repo):
    s = Settings(repo)
    write_ok = NS(type="tool_use", id="t1", name="write_file",
                  input={"path": "library/01-research/notes.md", "content": "hi"})
    write_bad = NS(type="tool_use", id="t2", name="write_file",
                   input={"path": "../outside.txt", "content": "no"})
    approve = NS(type="tool_use", id="t3", name="write_file",
                 input={"path": "library/03-drafts/x/post.json", "content": '{"status": "approved"}'})
    client = FakeClient([
        NS(stop_reason="tool_use", content=[write_ok, write_bad, approve]),
        NS(stop_reason="end_turn", content=[NS(type="text", text="Done: wrote notes.")]),
    ])
    out = engine_api.run_skill("research", plan.Step("research", "test"), repo, s, client=client)
    assert out == "Done: wrote notes."
    assert (repo / "library/01-research/notes.md").read_text() == "hi"
    assert not (repo.parent / "outside.txt").exists()
    results = [m for m in client.calls[1]["messages"] if m["role"] == "user"][-1]["content"]
    assert results[1]["is_error"] and results[2]["is_error"]   # outside path, and self-approval
    assert any(t.get("name") == "web_search" for t in client.calls[0]["tools"])
