import numpy as np
import pytest

from ai.agents.copilot import Copilot
from ai.rag.index import RagIndex, split_markdown
from ai.tools.platform import TOOLS, PlatformContext
from ai.vlm.describe import VlmLog, parse


class FakeEmbedder:
    """Bag-of-letters vectors: texts sharing words score higher. Enough to test ranking and caching."""

    calls = 0

    def embed(self, texts):
        FakeEmbedder.calls += 1
        out = []
        for t in texts:
            v = np.zeros(64, dtype=np.float32)
            for w in t.lower().split():
                v[hash(w) % 64] += 1
            out.append(v / max(np.linalg.norm(v), 1e-9))
        return np.stack(out)


def test_split_markdown_keeps_title_and_heading():
    chunks = split_markdown(
        "docs/x.md", "# Runbook: camera offline\n\n## Check first\nIs the phone awake and streaming now?\n"
    )
    assert chunks[0].heading == "Runbook: camera offline > Check first"
    assert "phone awake" in chunks[0].text


def test_rag_finds_the_relevant_runbook_and_caches(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "a.md").write_text(
        "# Camera offline\n\n## Fix\nrestart the phone stream camera offline wifi\n"
    )
    (tmp_path / "docs" / "b.md").write_text(
        "# Zone over capacity\n\n## Respond\nopen another desk queue capacity zone\n"
    )
    idx = RagIndex(tmp_path, FakeEmbedder(), tmp_path / "cache.npz")
    idx.build()
    assert idx.size == 2
    assert idx.search("zone over capacity queue")[0].source == "docs/b.md"
    before = FakeEmbedder.calls
    RagIndex(tmp_path, FakeEmbedder(), tmp_path / "cache.npz").build()  # unchanged files: cache hit
    assert FakeEmbedder.calls == before


def test_vlm_parse_is_defensive():
    s, n, f, ok = parse(
        '{"summary": "Busy hall", "people_estimate": 12, '
        '"observations": [{"what": "Bag alone", "concern": true}, {"what": ""}]}'
    )
    assert (s, n, ok) == ("Busy hall", 12, True)
    assert [(x.what, x.concern) for x in f] == [("Bag alone", True)]
    s, n, f, ok = parse("not json at all")
    assert ok is False and f == [] and n is None and s == "not json at all"


def test_vlm_findings_need_review_and_can_be_dismissed():
    class Vision:
        vision_model = "fake-vl"

        def vision(self, prompt, jpeg):
            assert "Never describe a person's face" in prompt
            return '{"summary": "Quiet", "people_estimate": 0, "observations": []}'

    log = VlmLog(Vision())
    obs = log.describe("c1", "Cam", b"jpeg")
    assert obs.review == "needs_review"
    assert log.review(obs.id, "dismissed").review == "dismissed"
    with pytest.raises(ValueError):
        log.review(obs.id, "approve-all")
    with pytest.raises(KeyError):
        log.review("nope", "confirmed")


class ScriptedLlm:
    chat_model = "fake-chat"

    def __init__(self, replies):
        self.replies, self.seen = list(replies), []

    def chat(self, messages, tools=None):
        self.seen.append((messages, tools))
        return self.replies.pop(0)


class StubCameras:
    reid = None

    def list(self):
        return []

    def zones(self):
        return []


class StubMonitor:
    def alerts(self):
        return [], []


def test_copilot_calls_tools_and_cites_them():
    llm = ScriptedLlm([
        {"content": "", "tool_calls": [{"function": {"name": "get_zones", "arguments": {}}}]},
        {"content": "<think>x</think>Data shows: no zones are set up."},
    ])  # fmt: skip
    ctx = PlatformContext(StubCameras(), StubMonitor(), None, None)
    answer = Copilot(llm, ctx).ask("How busy are the zones?")
    assert answer.answer == "Data shows: no zones are set up."
    assert [(c.kind, c.name) for c in answer.citations] == [("tool", "get_zones")]
    tool_msg = llm.seen[1][0][-1]
    assert tool_msg["role"] == "tool" and '"zones": []' in tool_msg["content"]


def test_copilot_survives_unknown_tools_and_stops_after_the_limit():
    loop = {"content": "", "tool_calls": [{"function": {"name": "drop_tables", "arguments": "{}"}}]}
    llm = ScriptedLlm([loop] * 4 + [{"content": "Done."}])
    answer = Copilot(llm, PlatformContext(StubCameras(), StubMonitor(), None, None)).ask("x")
    assert answer.answer == "Done."
    assert llm.seen[-1][1] is None  # the last round offers no tools, forcing an answer
    assert "unknown tool" in llm.seen[1][0][-1]["content"]


def test_every_tool_is_read_only_and_described():
    for name, (_, spec) in TOOLS.items():
        assert spec["function"]["name"] == name
        assert not any(w in name for w in ("set", "delete", "update", "create", "clear"))
    assert (
        TOOLS["get_history"][0](PlatformContext(StubCameras(), StubMonitor(), None, None))["available"]
        is False
    )
