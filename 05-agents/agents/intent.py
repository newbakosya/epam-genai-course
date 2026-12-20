"""Understand the user's question: what they want and about what.

Default: simple rules (keywords + regular expressions), so the app works with
no API keys. If an LLM key is set, agents/llm.py does the same job better and
this file is the fallback.
"""

import re
from dataclasses import dataclass

WEATHER_WORDS = [
    "weather", "temperature", "forecast", "rain", "snow", "wind", "sunny", "cloudy",
    "umbrella", "cold", "hot", "warm", "degrees", "humid", "storm",
]
NEWS_WORDS = ["news", "headline", "headlines", "article", "articles", "happening"]
STOP_WORDS = {"today", "tomorrow", "now", "right", "this", "next", "for", "and", "or", "on", "please", "at", "in", "about"}
NOT_A_CITY = {"the", "a", "an", "next", "today", "tomorrow", "now", "week", "weekend", "general", "it", "there"}
DAY_NUMBERS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7}


@dataclass
class Intent:
    kind: str = "unknown"      # weather | news | both | unknown
    city: str | None = None
    topic: str | None = None   # None for news = top headlines
    day_offset: int = 0        # 0 = now/today, 1 = tomorrow
    days: int = 1              # more than 1 = forecast for several days


def has_word(text: str, words: list[str]) -> bool:
    return any(re.search(rf"\b{word}", text) for word in words)


def tidy(value: str) -> str:
    return value.strip(" ?.!,").strip()


def find_city(text: str) -> str | None:
    """Take the words after "in / for / at" until a stop word: "in New York tomorrow" -> New York."""
    tokens = re.findall(r"[\w'\-]+|[?!,;]", text)
    for i, token in enumerate(tokens):
        if token.lower() not in ("in", "for", "at"):
            continue
        words = []
        for word in tokens[i + 1:i + 4]:  # a city name is 1-3 words
            if word.lower() in STOP_WORDS or word in "?!,;":
                break
            words.append(word)
        if words and words[0].lower() not in NOT_A_CITY:
            return " ".join(words).title()
    return None


def find_follow_up(text: str) -> str | None:
    """Short follow-ups: "what about Tokyo?", "and in Paris?" -> the new subject."""
    match = re.match(r"\s*(?:and\s+in|and|what\s+about|how\s+about|in)\s+(.+)", text, re.IGNORECASE)
    if not match:
        return None
    return clean_subject(match.group(1))


def clean_subject(text: str) -> str | None:
    """A bare city or topic: 1-3 words, none of them a stop word."""
    subject = tidy(text)
    words = subject.lower().split()
    if not words or len(words) > 3 or any(word in STOP_WORDS | NOT_A_CITY for word in words):
        return None
    return subject


def find_topic(text: str) -> str | None:
    # "news about AI", "headlines on climate change", "latest on Tesla"
    match = re.search(r"\b(?:about|on|regarding)\s+(.+?)(?=\s+and\s+(?:the\s+)?weather|[?.!]|$)", text, re.IGNORECASE)
    if match:
        return tidy(match.group(1))
    # "AI news", "tech headlines"
    match = re.search(r"\b([\w\-]+)\s+(?:news|headlines)\b", text, re.IGNORECASE)
    if match and match.group(1).lower() not in {"latest", "the", "top", "some", "any", "me", "and", "recent", "breaking", "today's", "todays"}:
        return tidy(match.group(1))
    return None


def find_days(text: str) -> tuple[int, int]:
    """Return (day_offset, days)."""
    match = re.search(r"\b(?:next|for)\s+(\d|two|three|four|five|six|seven)\s+days", text)
    if match:
        number = match.group(1)
        return 0, int(number) if number.isdigit() else DAY_NUMBERS[number]
    if re.search(r"\b(week|7-day)", text) and "weekend" not in text:
        return 0, 7
    if "tomorrow" in text:
        return 1, 1
    return 0, 1


def parse(message: str) -> Intent:
    text = message.lower()
    wants_weather = has_word(text, WEATHER_WORDS)
    wants_news = has_word(text, NEWS_WORDS)

    intent = Intent()
    if wants_weather and wants_news:
        intent.kind = "both"
    elif wants_weather:
        intent.kind = "weather"
    elif wants_news:
        intent.kind = "news"

    intent.day_offset, intent.days = find_days(text)
    if wants_news:
        intent.topic = find_topic(message)
    intent.city = find_city(message)
    # "news in Astana" with no weather words: the place is the news topic
    if intent.kind == "news" and intent.topic is None and intent.city:
        intent.topic = intent.city
    return intent