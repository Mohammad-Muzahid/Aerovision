"""AI Assistant conversations: saved per user, reopened, continued with memory, deleted."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from ai.agents.copilot import Answer
from backend.main import create_app
from backend.services.conversations import MEMORY_TURNS, ConversationStore


class RememberingCopilot:
    """Stands in for the model: records the history it was given and answers with a counter."""

    def __init__(self) -> None:
        self.histories: list[list[dict[str, str]]] = []

    def ask(self, question: str, history: list[dict[str, str]] | None = None) -> Answer:
        self.histories.append(list(history or []))
        return Answer(f"answer {len(self.histories)} to: {question}", [], "fake-model", 0.1, 1)


def app_with_fake_model(settings: Any, cameras: Any) -> tuple[TestClient, RememberingCopilot]:
    s = settings.model_copy(update={"ai_enabled": True, "ollama_url": "http://127.0.0.1:1"})
    client = TestClient(create_app(s, cameras))
    fake = RememberingCopilot()
    service = client.app.state.copilot  # type: ignore[attr-defined]
    service.copilot = fake
    service.state = "ready"
    service.refresh = lambda: None
    service.start = lambda: None  # no model server in tests
    return client, fake


def test_a_conversation_is_saved_reopened_and_continued_with_memory(settings, cameras):
    client, fake = app_with_fake_model(settings, cameras)
    with client as c:
        first = c.post("/api/v1/ai/ask", json={"question": "Which zone is busiest?"}).json()
        cid = first["conversation_id"]
        assert fake.histories[0] == []
        second = c.post("/api/v1/ai/ask", json={"question": "And yesterday?", "conversation_id": cid}).json()
        assert second["conversation_id"] == cid
        # the model saw the first exchange: that is its memory
        assert fake.histories[1] == [
            {"role": "user", "content": "Which zone is busiest?"},
            {"role": "assistant", "content": "answer 1 to: Which zone is busiest?"},
        ]
        listed = c.get("/api/v1/ai/conversations").json()
        assert [(x["id"], x["title"], x["messages"]) for x in listed] == [(cid, "Which zone is busiest?", 4)]
        opened = c.get(f"/api/v1/ai/conversations/{cid}").json()["messages"]
        assert [m["role"] for m in opened] == ["user", "assistant", "user", "assistant"]
        assert opened[1]["meta"]["model"] == "fake-model"
        # a new question without an id starts a second conversation with no memory of the first
        other = c.post("/api/v1/ai/ask", json={"question": "Cameras offline?"}).json()["conversation_id"]
        assert other != cid and fake.histories[2] == []
        assert c.patch(f"/api/v1/ai/conversations/{cid}", json={"title": "Busy zones"}).status_code == 200
        assert c.delete(f"/api/v1/ai/conversations/{other}").status_code == 200
        assert [x["title"] for x in c.get("/api/v1/ai/conversations").json()] == ["Busy zones"]
        assert c.get(f"/api/v1/ai/conversations/{other}").status_code == 404
        assert c.post("/api/v1/ai/ask", json={"question": "x", "conversation_id": other}).status_code == 404
        # survives a restart: the store is a file
    client2, _ = app_with_fake_model(settings, cameras)
    with client2 as c:
        assert [x["title"] for x in c.get("/api/v1/ai/conversations").json()] == ["Busy zones"]


def test_store_keeps_users_apart_and_limits_memory(tmp_path):
    store = ConversationStore(tmp_path / "c.db")
    cid = store.start("amira", "q0")
    for n in range(MEMORY_TURNS + 6):
        store.add("amira", cid, "user" if n % 2 == 0 else "assistant", f"m{n}")
    memory = store.memory("amira", cid)
    assert len(memory) == MEMORY_TURNS and memory[-1]["content"] == f"m{MEMORY_TURNS + 5}"
    assert store.summaries("omar") == []
    try:
        store.messages("omar", cid)
    except KeyError:
        pass
    else:
        raise AssertionError("another user could read the conversation")
    long = store.start("amira", "word " * 40)
    assert len(next(c for c in store.summaries("amira") if c.id == long).title) <= 80
