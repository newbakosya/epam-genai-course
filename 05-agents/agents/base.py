"""Shared logic of the two worker agents: cache -> MCP call -> stale fallback."""

from agents import cache
from agents.mcp_client import MCPToolError, call_tool


class AgentResult:
    """What an agent gives back to the orchestrator."""

    def __init__(self, data: dict | None = None, error: str = "", note: str = ""):
        self.data = data    # parsed tool answer, None if it failed
        self.error = error  # message for the user if it failed
        self.note = note    # e.g. "cache", "stale data"


def fetch(server: str, tool: str, arguments: dict, ttl_seconds: int, trace: list[str]) -> AgentResult:
    key = cache.make_key(server, tool, arguments)
    cached = cache.get_fresh(key, ttl_seconds)
    if cached is not None:
        trace.append(f"{server}.{tool}{arguments} -> cache hit")
        return AgentResult(data=cached, note="cache")
    try:
        data = call_tool(server, tool, arguments)
    except MCPToolError as error:
        stale = cache.get_stale(key)
        if stale is not None:
            trace.append(f"{server}.{tool}{arguments} -> failed ({error}), showing older data")
            return AgentResult(data=stale, note=f"Live data is unavailable ({error}). Showing the last saved answer.")
        trace.append(f"{server}.{tool}{arguments} -> failed ({error})")
        return AgentResult(error=str(error))
    cache.put(key, data)
    trace.append(f"{server}.{tool}{arguments} -> ok")
    return AgentResult(data=data)