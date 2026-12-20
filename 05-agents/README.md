# Weather & News Agents

A Streamlit chat app that answers questions about current weather and latest news.
An orchestrator reads the question, decides which agent should handle it, and each
agent gets its data from its own MCP server.

The app runs with no API keys. Two optional keys make it better (see "Optional keys").

## What it can do

- Current weather and a forecast for up to 7 days for any city (Open-Meteo)
- Top headlines and news on a topic
- Both in one question: "Weather in Tokyo and news about technology"
- Follow-up questions: "and tomorrow?", "what about Paris?"
- Asks back when something is missing: "Which city are you interested in?"
- Clear error messages, a partial answer if one service is down
- Response caching

## Architecture

```
User question
     |
     v
 app.py (Streamlit chat UI)
     |
     v
 Orchestrator  (agents/orchestrator.py)
   1. understand: LLM if a key is set, otherwise rules (agents/intent.py)
   2. route: weather / news / both
   3. join the answers, keep the conversation context
     |                         |
     v                         v
 WeatherAgent              NewsAgent
     |                         |
     +--- cache (TTL) ---------+
     |                         |
     v  MCP over stdio         v  MCP over stdio
 weather_server.py         news_server.py
     |                         |
     v                         v
 Open-Meteo API            GNews API -> Google News RSS (fallback)
```

Each MCP server is a separate Python process. The app starts it, sends one tool call
over stdin/stdout and reads the answer. The servers are listed in `mcp_config/servers.json`.

| MCP server | Tools |
|---|---|
| weather | `get_current_weather(city)`, `get_forecast(city, days)` |
| news | `get_top_headlines(limit)`, `search_news(topic, limit)` |

## Project structure

```
app.py                  Streamlit UI
agents/
  orchestrator.py       understand -> route -> join, conversation context
  intent.py             rule-based query parsing
  llm.py                optional LLM parsing and answer writing
  weather_agent.py      picks the weather tool and arguments
  news_agent.py         picks the news tool and arguments
  base.py               cache -> MCP call -> stale data fallback
  cache.py              in-memory cache with TTL
  mcp_client.py         MCP client (stdio)
mcp_config/servers.json MCP server list
mcp_servers/
  weather_server.py     Open-Meteo MCP server
  news_server.py        News MCP server
tests/                  27 unit tests, no network needed
check_servers.py        manual check of each MCP server on its own
```

## Setup

Python 3.10 or newer.

```
python -m venv .venv
.venv\Scripts\activate          (Windows)
source .venv/bin/activate       (macOS / Linux)
pip install -r requirements.txt
streamlit run app.py
```

The app opens at http://localhost:8501.

Check the MCP servers separately: `python check_servers.py`

Run the tests: `python -m pytest -q`

## Usage examples

| Question | What happens |
|---|---|
| What's the weather in Astana? | WeatherAgent, current weather card |
| Will it rain tomorrow in London? | WeatherAgent, forecast for tomorrow |
| and for the next 3 days? | city is taken from the context |
| What are the latest headlines? | NewsAgent, top headlines |
| News about artificial intelligence | NewsAgent, topic search |
| Weather in Tokyo and news about technology | both agents |
| How is the weather? | the app asks which city |
| weather in Qwertyuiop | "City not found" message, no crash |

Under every answer there is a "How the agents handled this" block with the steps
the orchestrator took.

## Optional keys

Copy `.env.example` to `.env` and fill in what you have. Both are optional.

| Key | What it adds | Without it |
|---|---|---|
| `GNEWS_API_KEY` (free at gnews.io) | GNews as the news source, articles come with summaries | Google News RSS, headlines without summaries |
| `LLM_API_KEY` (any OpenAI-compatible API, Gemini by default) | understands any wording and language, writes a short answer | keyword rules, English only |

The sidebar shows which mode is active.

## Error handling and fallbacks

- GNews fails or has no key -> the news server switches to Google News RSS.
- LLM fails or has no key -> the orchestrator switches to the rules.
- A service is down but we have an older answer -> the old answer is shown with a note.
- One of two services is down -> the other part of the answer is still shown.
- City not found, server did not start, timeout (30 s) -> a readable message in the chat.

## Assumptions and limitations

- **MCP servers are my own.** I wrote two small servers with the official `mcp` Python SDK
  instead of using a ready-made Open-Meteo server. Ready-made ones need Node.js, and I wanted
  the project to run with Python only.
- **News without a key.** GNews, TheNews API and NewsAPI all require a key, also on the free
  tier. I chose GNews as the main source and added Google News RSS so that the app still
  works with no keys at all.
- GNews free tier: 100 requests a day, articles are delayed by about 12 hours.
- Without an LLM key the query parser knows English only and common phrasings.
- A new server process is started for every tool call. It is simple and stable, but each
  uncached call takes about a second.
- The cache lives in memory and is cleared when the app restarts. Weather is cached for
  10 minutes, news for 5 minutes.
- The first match from Open-Meteo geocoding is used, so a rare city with a common name
  may resolve to the wrong place.
- Forecast is limited to 7 days.

## Glossary

- **MCP (Model Context Protocol)**: a standard way for an app to call external tools.
- **MCP server**: a process that offers tools. **MCP client**: the code that calls them.
- **Tool**: one function of a server, for example `get_forecast`.
- **stdio transport**: client and server talk through the process's standard input and output.
- **Intent**: what the user wants: weather, news, or both.
- **Orchestrator**: the part that reads the intent and sends the work to the right agent.
- **TTL (time to live)**: how long a cached answer counts as fresh.
- **Fallback**: a backup path that is used when the main one fails.

## Demo video

See `video_link.txt`.