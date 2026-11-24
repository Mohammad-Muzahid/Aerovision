"""Retrieval over the project's runbooks and documentation (RAG).

Markdown files under ``docs/`` are split into sections (one per heading, long sections cut at about
``CHUNK_CHARS``), embedded with the local embedding model and searched by cosine similarity. The index is
cached in ``data/rag_index.npz`` and rebuilt only when a file changes (content hash).

Each hit carries its file and heading, so an answer can cite exactly where guidance came from.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import numpy as np

log = logging.getLogger("aerovision.rag")
CHUNK_CHARS = 1200
MIN_SCORE = 0.35  # below this a hit is not relevant enough to show


class Embedder(Protocol):
    def embed(self, texts: list[str]) -> np.ndarray: ...


@dataclass(frozen=True)
class Chunk:
    source: str  # path relative to the project root
    heading: str
    text: str


@dataclass(frozen=True)
class Hit:
    source: str
    heading: str
    text: str
    score: float


def split_markdown(source: str, text: str) -> list[Chunk]:
    chunks: list[Chunk] = []
    title = source
    heading = ""
    buf: list[str] = []

    def flush() -> None:
        body = "\n".join(buf).strip()
        while body:
            part, body = body[:CHUNK_CHARS], body[CHUNK_CHARS:]
            if len(part.strip()) > 20:  # noqa: PLR2004  skip headings with no content
                chunks.append(Chunk(source, f"{title} > {heading}" if heading else title, part.strip()))

    for line in text.splitlines():
        m = re.match(r"^(#{1,3})\s+(.*)", line)
        if m:
            flush()
            buf = []
            if m.group(1) == "#":
                title, heading = m.group(2).strip(), ""
            else:
                heading = m.group(2).strip()
            continue
        buf.append(line)
    flush()
    return chunks


class RagIndex:
    def __init__(
        self, root: Path, embedder: Embedder, cache: Path, folders: tuple[str, ...] = ("docs",)
    ) -> None:
        self._root = root
        self._embedder = embedder
        self._cache = cache
        self._folders = folders
        self._chunks: list[Chunk] = []
        self._vectors = np.zeros((0, 0), dtype=np.float32)
        self._lock = threading.Lock()
        self.files = 0

    def _sources(self) -> list[Path]:
        return sorted(p for f in self._folders for p in (self._root / f).rglob("*.md") if p.is_file())

    def build(self) -> None:
        """Loads the cache if every file is unchanged, else re-embeds. Safe to call again after doc edits."""
        files = self._sources()
        digest = hashlib.sha256()
        for p in files:
            digest.update(str(p.relative_to(self._root)).encode())
            digest.update(p.read_bytes())
        key = digest.hexdigest()
        if self._cache.is_file():
            try:
                data = np.load(self._cache, allow_pickle=False)
                if str(data["key"]) == key:
                    chunks = [Chunk(**c) for c in json.loads(str(data["chunks"]))]
                    with self._lock:
                        self._chunks, self._vectors, self.files = chunks, data["vectors"], len(files)
                    return
            except (OSError, ValueError, KeyError):
                log.warning("rag cache unreadable, rebuilding")
        chunks = [c for p in files for c in split_markdown(str(p.relative_to(self._root)), p.read_text())]
        texts = [f"{c.heading}\n{c.text}" for c in chunks]
        batches = [self._embedder.embed(texts[i : i + 32]) for i in range(0, len(texts), 32)]
        vectors = np.concatenate(batches) if batches else np.zeros((0, 0), dtype=np.float32)
        self._cache.parent.mkdir(parents=True, exist_ok=True)
        np.savez(self._cache, key=key, vectors=vectors, chunks=json.dumps([c.__dict__ for c in chunks]))
        with self._lock:
            self._chunks, self._vectors, self.files = chunks, vectors, len(files)
        log.info("rag index built", extra={"files": len(files), "chunks": len(chunks)})

    @property
    def size(self) -> int:
        return len(self._chunks)

    def search(self, query: str, k: int = 4) -> list[Hit]:
        with self._lock:
            chunks, vectors = self._chunks, self._vectors
        if not chunks:
            return []
        q = self._embedder.embed([query])[0]
        scores = vectors @ q
        order = np.argsort(-scores)[:k]
        return [
            Hit(chunks[i].source, chunks[i].heading, chunks[i].text, round(float(scores[i]), 3))
            for i in order
            if scores[i] >= MIN_SCORE
        ]
