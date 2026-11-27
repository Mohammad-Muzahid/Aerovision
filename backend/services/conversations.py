"""Saved AI Assistant conversations, one list per signed-in user, so a chat can be reopened and continued.

Stored in SQLite (``data/conversations.db``, owner-only). Each question and answer is kept with its time and
the answer's metadata (model, seconds, sources). When a conversation continues, the last ``MEMORY_TURNS``
messages are handed back to the assistant as context, so it remembers what was said earlier in that chat.

With sign-in switched off every conversation belongs to ``local``.
"""

from __future__ import annotations

import json
import os
import secrets
import sqlite3
import threading
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

MEMORY_TURNS = 20  # messages (questions + answers) given back to the assistant
MAX_CONVERSATIONS = 200  # per user; the oldest are removed beyond this
TITLE_LEN = 80


@dataclass(frozen=True)
class ConversationSummary:
    id: str
    title: str
    created_at: str
    updated_at: str
    messages: int


@dataclass(frozen=True)
class Message:
    role: str
    content: str
    at: str
    meta: dict[str, Any] | None


class ConversationNotFoundError(KeyError):
    pass


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class ConversationStore:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        fresh = not path.exists()
        self._db = sqlite3.connect(str(path), check_same_thread=False, isolation_level=None)
        if fresh:
            os.chmod(path, 0o600)
        self._lock = threading.Lock()
        self._db.executescript(
            """
            pragma journal_mode=wal;
            pragma foreign_keys=on;
            create table if not exists conversations (
              id text primary key, owner text not null, title text not null,
              created_at text not null, updated_at text not null);
            create index if not exists conversations_owner on conversations (owner, updated_at);
            create table if not exists messages (
              id integer primary key autoincrement,
              conversation_id text not null references conversations(id) on delete cascade,
              role text not null, content text not null, at text not null, meta text);
            create index if not exists messages_conversation on messages (conversation_id, id);
            """
        )

    def summaries(self, owner: str) -> list[ConversationSummary]:
        with self._lock:
            rows = self._db.execute(
                "select c.id, c.title, c.created_at, c.updated_at, count(m.id) from conversations c "
                "left join messages m on m.conversation_id = c.id where c.owner = ? "
                "group by c.id order by c.updated_at desc",
                (owner,),
            ).fetchall()
        return [ConversationSummary(*r) for r in rows]

    def messages(self, owner: str, conversation_id: str) -> list[Message]:
        with self._lock:
            self._own(owner, conversation_id)
            rows = self._db.execute(
                "select role, content, at, meta from messages where conversation_id = ? order by id",
                (conversation_id,),
            ).fetchall()
        return [Message(r, c, a, json.loads(m) if m else None) for r, c, a, m in rows]

    def memory(self, owner: str, conversation_id: str) -> list[dict[str, str]]:
        """The last ``MEMORY_TURNS`` messages, oldest first, as the assistant's history."""
        return [
            {"role": m.role, "content": m.content}
            for m in self.messages(owner, conversation_id)[-MEMORY_TURNS:]
        ]

    def start(self, owner: str, first_question: str) -> str:
        title = " ".join(first_question.split())
        if len(title) > TITLE_LEN:
            title = title[: TITLE_LEN - 1].rstrip() + "…"
        cid = secrets.token_hex(8)
        now = _now()
        with self._lock:
            self._db.execute(
                "insert into conversations values (?, ?, ?, ?, ?)", (cid, owner, title, now, now)
            )
            self._db.execute(
                "delete from conversations where owner = ? and id not in "
                "(select id from conversations where owner = ? order by updated_at desc limit ?)",
                (owner, owner, MAX_CONVERSATIONS),
            )
        return cid

    def add(self, owner: str, conversation_id: str, role: str, content: str,
            meta: dict[str, Any] | None = None) -> None:  # fmt: skip
        now = _now()
        with self._lock:
            self._own(owner, conversation_id)
            self._db.execute(
                "insert into messages (conversation_id, role, content, at, meta) values (?, ?, ?, ?, ?)",
                (conversation_id, role, content, now, json.dumps(meta, default=str) if meta else None),
            )
            self._db.execute("update conversations set updated_at = ? where id = ?", (now, conversation_id))

    def rename(self, owner: str, conversation_id: str, title: str) -> None:
        with self._lock:
            self._own(owner, conversation_id)
            self._db.execute(
                "update conversations set title = ? where id = ?",
                (title.strip()[:TITLE_LEN], conversation_id),
            )

    def delete(self, owner: str, conversation_id: str) -> None:
        with self._lock:
            self._own(owner, conversation_id)
            self._db.execute("delete from conversations where id = ?", (conversation_id,))

    def close(self) -> None:
        self._db.close()

    def _own(self, owner: str, conversation_id: str) -> None:  # caller holds the lock
        row = self._db.execute(
            "select 1 from conversations where id = ? and owner = ?", (conversation_id, owner)
        ).fetchone()
        if row is None:
            raise ConversationNotFoundError(conversation_id)
