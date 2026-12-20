"""Orchestrator: reads the question, picks the agents, joins their answers.

It also keeps the conversation context (last city, last topic, last intent),
so follow-ups like "and tomorrow?" or "what about Paris?" work.
"""

from dataclasses import dataclass, field

from agents import llm, news_agent, weather_agent
from agents.intent import Intent, clean_subject, find_follow_up, parse

HELP_TEXT = (
    "I can tell you the weather and the latest news. Try: "
    "\"What's the weather in Astana?\", \"Will it rain tomorrow in London?\", "
    "\"Latest headlines\" or \"News about AI\"."
)


@dataclass
class Reply:
    text: str                      # short answer shown first
    weather: dict | None = None    # data for the weather card
    news: dict | None = None       # data for the news list
    errors: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    trace: list[str] = field(default_factory=list)  # what the orchestrator did, step by step


class Orchestrator:
    def __init__(self):
        self.last_kind: str | None = None
        self.last_city: str | None = None
        self.last_topic: str | None = None
        self.waiting_for_city: Intent | None = None  # set after we ask "Which city?"

    # ---------- step 1: understand ----------

    def understand(self, message: str, trace: list[str]) -> Intent:
        context = {"last_kind": self.last_kind, "last_city": self.last_city, "last_topic": self.last_topic}

        # we asked "Which city?" and the user answered with just a name
        if self.waiting_for_city is not None:
            pending, self.waiting_for_city = self.waiting_for_city, None
            answer = parse(message)
            city = answer.city or (clean_subject(message) if answer.kind == "unknown" else None)
            if city:
                pending.city = city.title()
                trace.append(f"Follow-up answer: city = {pending.city}")
                return pending

        intent = llm.parse_intent(message, context)
        if intent is not None:
            trace.append(f"Intent by LLM: {intent}")
        else:
            intent = parse(message)
            trace.append(f"Intent by rules: {intent}")
            self.apply_context(message, intent, trace)

        if intent.kind in ("weather", "both") and not intent.city:
            intent.city = self.last_city
        return intent

    def apply_context(self, message: str, intent: Intent, trace: list[str]) -> None:
        """Rules only: a short follow-up inherits the previous intent."""
        if intent.kind != "unknown" or self.last_kind is None:
            return
        subject = find_follow_up(message)
        day_changed = (intent.day_offset, intent.days) != (0, 1)
        if not subject and not day_changed:
            return
        intent.kind = self.last_kind
        intent.topic = self.last_topic
        if subject and self.last_kind == "news":
            intent.topic = subject
        elif subject:
            intent.city = subject.title()
        trace.append(f"Follow-up, reused previous intent: {intent}")

    # ---------- step 2: route, step 3: join ----------

    def handle(self, message: str) -> Reply:
        reply = Reply(text="")
        intent = self.understand(message, reply.trace)

        if intent.kind == "unknown":
            reply.text = HELP_TEXT
            return reply

        if intent.kind in ("weather", "both") and not intent.city:
            self.waiting_for_city = intent
            reply.text = "Which city are you interested in?"
            reply.trace.append("No city in the question or in the context -> asked a follow-up question")
            return reply

        if intent.kind in ("weather", "both"):
            reply.trace.append("Route -> WeatherAgent")
            result = weather_agent.run(intent.city, intent.day_offset, intent.days, reply.trace)
            self.collect(result, reply, "weather", "Weather")
        if intent.kind in ("news", "both"):
            reply.trace.append("Route -> NewsAgent")
            result = news_agent.run(intent.topic, reply.trace)
            self.collect(result, reply, "news", "News")

        # remember the context for the next turn
        self.last_kind = intent.kind
        if reply.weather:  # a city that was not found must not stick in the context
            self.last_city = intent.city
        self.last_topic = intent.topic

        reply.text = self.write_text(message, reply)
        return reply

    @staticmethod
    def collect(result, reply: Reply, slot: str, label: str) -> None:
        if result.error:
            reply.errors.append(f"{label}: {result.error}")
            return
        setattr(reply, slot, result.data)
        if result.note and result.note != "cache":
            reply.notes.append(f"{label}: {result.note}")
        if result.data.get("note"):
            reply.notes.append(f"{label}: {result.data['note']}")

    @staticmethod
    def write_text(message: str, reply: Reply) -> str:
        if reply.weather is None and reply.news is None:
            return "Sorry, I could not get the data this time."
        answer = llm.write_answer(message, {"weather": reply.weather, "news": reply.news})
        if answer:
            reply.trace.append("Answer text written by LLM")
            return answer
        parts = []
        if reply.weather:
            parts.append(weather_sentence(reply.weather))
        if reply.news:
            about = f" about {reply.news['topic']}" if reply.news.get("topic") else ""
            parts.append(f"Here are the latest headlines{about} ({reply.news['source']}).")
        return " ".join(parts)


def weather_sentence(weather: dict) -> str:
    place = f"{weather['city']}, {weather['country']}".strip(", ")
    if weather["kind"] == "current":
        return (
            f"Right now in {place}: {weather['temperature_c']}°C "
            f"(feels like {weather['feels_like_c']}°C), {weather['conditions'].lower()}, "
            f"wind {weather['wind_kmh']} km/h."
        )
    if len(weather["days"]) == 1:
        day = weather["days"][0]
        return (
            f"{place} on {day['date']}: {day['conditions'].lower()}, "
            f"{day['temp_min_c']}°C to {day['temp_max_c']}°C, "
            f"chance of precipitation {day['rain_chance_percent']}%."
        )
    return f"Here is the {len(weather['days'])}-day forecast for {place}."