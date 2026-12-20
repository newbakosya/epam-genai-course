"""Tiny in-memory cache with a time limit (TTL).

Fresh entries save a slow MCP call. Old entries are kept too: if a service is
down, the agent can show the last known answer instead of nothing.
"""

import json
import time

_store: dict[str, tuple[float, dict]] = {}  # key -> (saved_at, value)


def make_key(server: str, tool: str, arguments: dict) -> str:
    return f"{server}:{tool}:{json.dumps(arguments, sort_keys=True)}"


def get_fresh(key: str, ttl_seconds: int) -> dict | None:
    entry = _store.get(key)
    if entry and time.time() - entry[0] < ttl_seconds:
        return entry[1]
    return None


def get_stale(key: str) -> dict | None:
    entry = _store.get(key)
    return entry[1] if entry else None


def put(key: str, value: dict) -> None:
    _store[key] = (time.time(), value)


def clear() -> None:
    _store.clear()