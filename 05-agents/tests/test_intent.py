"""Rule-based intent parsing: no network, no API keys."""

import pytest

from agents.intent import find_follow_up, parse


@pytest.mark.parametrize("question, kind, city", [
    ("What's the weather in Astana?", "weather", "Astana"),
    ("Will it rain tomorrow in New York?", "weather", "New York"),
    ("Do I need an umbrella in London today?", "weather", "London"),
    ("forecast for Berlin this week", "weather", "Berlin"),
    ("What are the latest headlines?", "news", None),
    ("weather and news in Almaty", "both", "Almaty"),
    ("hello there", "unknown", None),
])
def test_kind_and_city(question, kind, city):
    intent = parse(question)
    assert intent.kind == kind
    assert intent.city == city


@pytest.mark.parametrize("question, topic", [
    ("News about artificial intelligence", "artificial intelligence"),
    ("AI news", "AI"),
    ("What are the latest headlines?", None),
    ("What's the weather in Paris and the latest news about football?", "football"),
])
def test_news_topic(question, topic):
    assert parse(question).topic == topic


@pytest.mark.parametrize("question, day_offset, days", [
    ("weather in Astana", 0, 1),
    ("Will it rain tomorrow in London?", 1, 1),
    ("weather in London for the next 3 days", 0, 3),
    ("forecast for Berlin this week", 0, 7),
])
def test_days(question, day_offset, days):
    intent = parse(question)
    assert (intent.day_offset, intent.days) == (day_offset, days)


def test_follow_up_subject():
    assert find_follow_up("what about Tokyo?") == "Tokyo"
    assert find_follow_up("and in Paris?") == "Paris"
    assert find_follow_up("and tomorrow?") is None
    assert find_follow_up("thanks") is None