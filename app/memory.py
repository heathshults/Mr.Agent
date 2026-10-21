"""Long-term (cross-session) memory.

Short-term memory is the thread history kept by the LangGraph checkpointer. This module
holds what should survive across threads: facts and past work per user and project.
Retrieval is keyword/full-text based so it needs no embedding provider.
"""

import logging
import re
import threading
from typing import Protocol

from psycopg_pool import ConnectionPool

logger = logging.getLogger(__name__)

MAX_MEMORY_CHARS = 1000
_WORD = re.compile(r"[a-z0-9]{3,}")


class MemoryStore(Protocol):
    def add(self, user_id: str, project_id: str, content: str) -> None: ...

    def search(self, user_id: str, project_id: str, query: str, limit: int = 5) -> list[str]: ...


def _tokens(text: str) -> set[str]:
    return set(_WORD.findall(text.lower()))


class InMemoryStore:
    """Process-local store used for tests and when no database is configured."""

    def __init__(self) -> None:
        self._items: list[tuple[str, str, str]] = []
        self._lock = threading.Lock()

    def add(self, user_id: str, project_id: str, content: str) -> None:
        with self._lock:
            self._items.append((user_id, project_id, content[:MAX_MEMORY_CHARS]))

    def search(self, user_id: str, project_id: str, query: str, limit: int = 5) -> list[str]:
        with self._lock:
            own = [c for (u, p, c) in self._items if u == user_id and p == project_id]
        query_tokens = _tokens(query)
        scored = [(len(query_tokens & _tokens(c)), i, c) for i, c in enumerate(own)]
        relevant = sorted((s for s in scored if s[0] > 0), key=lambda s: (-s[0], -s[1]))
        recent = sorted(scored, key=lambda s: -s[1])
        picked: list[str] = []
        for _, _, content in relevant + recent:
            if content not in picked:
                picked.append(content)
            if len(picked) >= limit:
                break
        return picked


class PostgresMemoryStore:
    """PostgreSQL-backed store using full-text search plus recency."""

    def __init__(self, pool: ConnectionPool) -> None:
        self._pool = pool

    def setup(self) -> None:
        with self._pool.connection() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS agent_memories (
                    id BIGSERIAL PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    project_id TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS agent_memories_owner_idx "
                "ON agent_memories (user_id, project_id, created_at DESC)"
            )

    def add(self, user_id: str, project_id: str, content: str) -> None:
        with self._pool.connection() as conn:
            conn.execute(
                "INSERT INTO agent_memories (user_id, project_id, content) VALUES (%s, %s, %s)",
                (user_id, project_id, content[:MAX_MEMORY_CHARS]),
            )

    def search(self, user_id: str, project_id: str, query: str, limit: int = 5) -> list[str]:
        with self._pool.connection() as conn:
            relevant = conn.execute(
                """
                SELECT content FROM agent_memories
                WHERE user_id = %s AND project_id = %s
                  AND to_tsvector('english', content) @@ plainto_tsquery('english', %s)
                ORDER BY ts_rank(to_tsvector('english', content),
                                 plainto_tsquery('english', %s)) DESC, created_at DESC
                LIMIT %s
                """,
                (user_id, project_id, query, query, limit),
            ).fetchall()
            recent = conn.execute(
                """
                SELECT content FROM agent_memories
                WHERE user_id = %s AND project_id = %s
                ORDER BY created_at DESC LIMIT %s
                """,
                (user_id, project_id, limit),
            ).fetchall()
        picked: list[str] = []
        for row in [*relevant, *recent]:
            content = row["content"] if isinstance(row, dict) else row[0]
            if content not in picked:
                picked.append(content)
            if len(picked) >= limit:
                break
        return picked
