import os

import pytest

from app.memory import InMemoryStore


def test_search_prefers_relevant_then_recent():
    store = InMemoryStore()
    store.add("u", "p", "uses FastAPI for the backend")
    store.add("u", "p", "likes dark mode")
    store.add("u", "p", "deploys to Azure")

    result = store.search("u", "p", "which FastAPI version", limit=2)
    assert result[0] == "uses FastAPI for the backend"
    assert len(result) == 2


def test_memory_is_isolated_per_user_and_project():
    store = InMemoryStore()
    store.add("u1", "p1", "secret one")
    assert store.search("u2", "p1", "secret") == []
    assert store.search("u1", "p2", "secret") == []


def test_content_is_truncated():
    store = InMemoryStore()
    store.add("u", "p", "x" * 5000)
    assert len(store.search("u", "p", "x")[0]) == 1000


@pytest.mark.postgres
@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL not set")
def test_postgres_store_and_checkpointer_roundtrip():
    from app.persistence import create_persistence

    persistence = create_persistence(os.environ["TEST_DATABASE_URL"])
    try:
        store = persistence.memory
        store.add("pg-user", "pg-proj", "prefers strict TypeScript")
        store.add("pg-user", "pg-proj", "unrelated note about lunch")
        hits = store.search("pg-user", "pg-proj", "TypeScript preferences", limit=1)
        assert hits == ["prefers strict TypeScript"]
        assert store.search("other", "pg-proj", "TypeScript") == []
    finally:
        persistence.close()
