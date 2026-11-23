"""Persistence wiring: checkpointer + long-term memory (PostgreSQL when configured)."""

from dataclasses import dataclass

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.postgres import PostgresSaver
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.memory import InMemoryStore, MemoryStore, PostgresMemoryStore


@dataclass
class Persistence:
    checkpointer: BaseCheckpointSaver
    memory: MemoryStore
    backend: str
    pool: ConnectionPool | None = None

    def close(self) -> None:
        if self.pool is not None:
            self.pool.close()


def create_persistence(database_url: str | None) -> Persistence:
    if not database_url:
        return Persistence(MemorySaver(), InMemoryStore(), "memory")

    # LangGraph's Postgres saver requires autocommit connections that return dict rows.
    pool = ConnectionPool(
        conninfo=database_url,
        max_size=10,
        kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row},
        open=True,
    )
    checkpointer = PostgresSaver(pool)
    checkpointer.setup()
    memory = PostgresMemoryStore(pool)
    memory.setup()
    return Persistence(checkpointer, memory, "postgres", pool)
