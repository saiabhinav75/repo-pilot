from types import SimpleNamespace

from repopilot.agents.reviewer import review
from repopilot.config import Settings
from repopilot.graph.build import build_graph


class FakeClient:
    def __init__(self, payload):
        self.messages = SimpleNamespace(create=lambda **kw: self._create(**kw))
        self.payload = payload
        self.calls = []

    def _create(self, **kw):
        self.calls.append(kw)
        block = SimpleNamespace(type="tool_use", name="submit_review", input=self.payload)
        return SimpleNamespace(content=[block])


PAYLOAD = {
    "summary": "One issue.",
    "findings": [
        {"file": "a.py", "line": 1, "severity": "low", "category": "quality", "message": "nit"}
    ],
}


def test_review_parses_structured_output_and_wraps_untrusted_input():
    client = FakeClient(PAYLOAD)
    result = review(Settings(), "title", "body", "diff text", client)
    assert result.findings[0].file == "a.py"
    prompt = client.calls[0]["messages"][0]["content"]
    assert "<diff>" in prompt and "diff text" in prompt


def test_graph_runs_end_to_end_with_fake_llm():
    s = Settings(repopilot_max_diff_chars=1000)
    state = build_graph(s, FakeClient(PAYLOAD)).invoke({"title": "t", "body": "", "diff": "x"})
    assert state["truncated"] is False
    assert state["result"].summary == "One issue."
