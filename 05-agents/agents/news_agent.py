"""News agent: top headlines, or news about a topic."""

from agents.base import AgentResult, fetch

SERVER = "news"
TTL = 300  # news is cached for 5 minutes
LIMIT = 5


def run(topic: str | None, trace: list[str]) -> AgentResult:
    if topic:
        result = fetch(SERVER, "search_news", {"topic": topic, "limit": LIMIT}, TTL, trace)
    else:
        result = fetch(SERVER, "get_top_headlines", {"limit": LIMIT}, TTL, trace)
    if result.data is not None:
        result.data = {**result.data, "topic": topic}
        if not result.data["articles"]:
            return AgentResult(error=f"No news found about '{topic}'." if topic else "No headlines found.")
    return result