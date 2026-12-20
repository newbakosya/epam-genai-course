"""Orchestrator logic with fake MCP answers: routing, context, errors, cache."""

import pytest

from agents import base, cache
from agents.mcp_client import MCPToolError
from agents.orchestrator import Orchestrator


class FakeMCP:
    """Stands in for call_tool, so tests need no servers and no internet."""

    def __init__(self):
        self.calls = []
        self.down = set()  # names of servers that "do not answer"

    def __call__(self, server, tool, arguments):
        self.calls.append((server, tool, arguments))
        if server in self.down:
            raise MCPToolError(f"{server} is unavailable")
        if tool == "get_current_weather":
            if arguments["city"] == "Qwerty":
                raise MCPToolError("City not found: Qwerty")
            return {"city": arguments["city"], "country": "Testland", "time": "2026-12-20T16:00",
                    "temperature_c": -12, "feels_like_c": -18, "humidity_percent": 80,
                    "precipitation_mm": 0, "wind_kmh": 14, "conditions": "Light snow"}
        if tool == "get_forecast":
            days = [{"date": f"2026-12-{20 + i}", "conditions": "Rain", "temp_max_c": 5, "temp_min_c": 1,
                     "rain_chance_percent": 80, "precipitation_mm": 2} for i in range(arguments["days"])]
            return {"city": arguments["city"], "country": "Testland", "days": days}
        articles = [{"title": "Headline", "summary": "Text", "url": "https://example.com",
                     "publisher": "Example", "published": "today"}]
        return {"source": "Google News RSS", "note": "", "articles": articles}


@pytest.fixture
def mcp(monkeypatch):
    fake = FakeMCP()
    monkeypatch.setattr(base, "call_tool", fake)
    monkeypatch.delenv("LLM_API_KEY", raising=False)  # test the rules, not the LLM
    cache.clear()
    return fake


def test_weather_goes_to_weather_server_only(mcp):
    reply = Orchestrator().handle("What's the weather in Astana?")
    assert reply.weather["city"] == "Astana"
    assert reply.news is None
    assert [call[0] for call in mcp.calls] == ["weather"]


def test_news_goes_to_news_server_only(mcp):
    reply = Orchestrator().handle("News about AI")
    assert reply.news["topic"] == "AI"
    assert reply.weather is None
    assert mcp.calls == [("news", "search_news", {"topic": "AI", "limit": 5})]


def test_both_calls_two_servers(mcp):
    reply = Orchestrator().handle("Weather in Paris and news about football")
    assert reply.weather and reply.news
    assert [call[0] for call in mcp.calls] == ["weather", "news"]


def test_asks_for_city_then_uses_the_answer(mcp):
    bot = Orchestrator()
    assert "Which city" in bot.handle("What's the weather like?").text
    assert mcp.calls == []
    assert bot.handle("Astana").weather["city"] == "Astana"


def test_follow_up_keeps_city(mcp):
    bot = Orchestrator()
    bot.handle("What's the weather in Astana?")
    reply = bot.handle("and tomorrow?")
    assert reply.weather["kind"] == "forecast"
    assert reply.weather["city"] == "Astana"
    assert reply.weather["days"][0]["date"] == "2026-12-21"


def test_follow_up_changes_city(mcp):
    bot = Orchestrator()
    bot.handle("What's the weather in Astana?")
    assert bot.handle("what about Tokyo?").weather["city"] == "Tokyo"


def test_unknown_city_gives_clear_error(mcp):
    reply = Orchestrator().handle("weather in Qwerty")
    assert reply.weather is None
    assert reply.errors == ["Weather: City not found: Qwerty"]


def test_one_service_down_other_still_answers(mcp):
    mcp.down.add("news")
    reply = Orchestrator().handle("Weather in Paris and news about football")
    assert reply.weather["city"] == "Paris"
    assert reply.news is None
    assert reply.errors == ["News: news is unavailable"]


def test_second_identical_question_comes_from_cache(mcp):
    bot = Orchestrator()
    bot.handle("What's the weather in Astana?")
    bot.handle("What's the weather in Astana?")
    assert len(mcp.calls) == 1


def test_stale_cache_is_used_when_service_is_down(mcp, monkeypatch):
    bot = Orchestrator()
    bot.handle("What's the weather in Astana?")
    monkeypatch.setattr("agents.weather_agent.TTL", 0)  # make the saved answer "old"
    mcp.down.add("weather")
    reply = bot.handle("What's the weather in Astana?")
    assert reply.weather["city"] == "Astana"
    assert "last saved answer" in reply.notes[0]


def test_small_talk_gets_help(mcp):
    reply = Orchestrator().handle("hello")
    assert "weather" in reply.text and mcp.calls == []