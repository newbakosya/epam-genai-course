"""Optional LLM layer. The app works without it.

If LLM_API_KEY is set in .env, the orchestrator asks the model to read the
question (any wording, any language) and to write the final answer. Any
failure returns None and the orchestrator falls back to the rules.
Works with any OpenAI-compatible endpoint; the default is Google Gemini.
"""

import json
import os

import httpx

from agents.intent import Intent

DEFAULT_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai"
DEFAULT_MODEL = "gemini-3.5-flash-lite"
TIMEOUT = 20

INTENT_PROMPT = """You route questions for a weather and news assistant.
Reply with JSON only, no other text:
{"kind": "weather" | "news" | "both" | "unknown",
 "city": string or null,        // city for weather, in English
 "topic": string or null,       // news topic, null means top headlines
 "day_offset": integer,         // 0 = now or today, 1 = tomorrow, 2 = day after
 "days": integer}               // 1 = one day, 2-7 = forecast for several days
Use the previous context for follow-ups like "and tomorrow?" or "what about Paris?".
Previous context: %s"""

ANSWER_PROMPT = """You are a weather and news assistant. Answer the user's question in 2-4 sentences,
in the user's language, using ONLY the data below. Do not invent facts. Do not list every article,
the app shows the full data under your answer.
Data: %s"""


def is_enabled() -> bool:
    return bool(os.environ.get("LLM_API_KEY"))


def chat(system: str, user: str) -> str:
    response = httpx.post(
        os.environ.get("LLM_BASE_URL", DEFAULT_BASE_URL) + "/chat/completions",
        headers={"Authorization": f"Bearer {os.environ['LLM_API_KEY']}"},
        json={
            "model": os.environ.get("LLM_MODEL", DEFAULT_MODEL),
            "temperature": 0,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        },
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"]


def parse_intent(message: str, context: dict) -> Intent | None:
    if not is_enabled():
        return None
    try:
        raw = chat(INTENT_PROMPT % json.dumps(context), message)
        # models like to wrap JSON in ```json ... ```; keep only the {...} part
        data = json.loads(raw[raw.index("{"):raw.rindex("}") + 1])
        if data.get("kind") not in ("weather", "news", "both", "unknown"):
            return None
        return Intent(
            kind=data["kind"],
            city=data.get("city") or None,
            topic=data.get("topic") or None,
            day_offset=max(0, min(int(data.get("day_offset") or 0), 6)),
            days=max(1, min(int(data.get("days") or 1), 7)),
        )
    except Exception:
        return None  # no network, bad key, broken JSON: use the rules instead


def write_answer(question: str, data: dict) -> str | None:
    if not is_enabled():
        return None
    try:
        return chat(ANSWER_PROMPT % json.dumps(data, ensure_ascii=False), question).strip()
    except Exception:
        return None