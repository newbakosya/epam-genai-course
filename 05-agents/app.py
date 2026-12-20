"""Streamlit chat UI for the Weather & News multi-agent app.

Run:  streamlit run app.py
"""

import os

import streamlit as st
from dotenv import load_dotenv

from agents import cache, llm
from agents.orchestrator import Orchestrator, Reply

load_dotenv()  # optional keys from .env; the app works without them

st.set_page_config(page_title="Weather & News Agents", page_icon="🌦️")

EXAMPLES = [
    "What's the weather in Astana?",
    "Will it rain tomorrow in London?",
    "What are the latest headlines?",
    "News about artificial intelligence",
    "Weather in Tokyo and news about technology",
]

# Streamlit reruns this file on every action; session_state keeps data between reruns
if "orchestrator" not in st.session_state:
    st.session_state.orchestrator = Orchestrator()
    st.session_state.history = []  # list of ("user", text) or ("assistant", Reply)


def show_weather(weather: dict) -> None:
    place = f"{weather['city']}, {weather['country']}".strip(", ")
    if weather["kind"] == "current":
        st.subheader(f"Weather now: {place}")
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Temperature", f"{weather['temperature_c']} °C")
        col2.metric("Feels like", f"{weather['feels_like_c']} °C")
        col3.metric("Humidity", f"{weather['humidity_percent']} %")
        col4.metric("Wind", f"{weather['wind_kmh']} km/h")
        st.caption(f"{weather['conditions']} · precipitation {weather['precipitation_mm']} mm · local time {weather['time']}")
        return
    st.subheader(f"Forecast: {place}")
    rows = []
    for day in weather["days"]:
        rows.append({
            "Date": day["date"],
            "Conditions": day["conditions"],
            "Min °C": day["temp_min_c"],
            "Max °C": day["temp_max_c"],
            "Precipitation chance %": day["rain_chance_percent"],
            "Precipitation mm": day["precipitation_mm"],
        })
    st.dataframe(rows, hide_index=True, width="stretch")


def show_news(news: dict) -> None:
    title = f"News: {news['topic']}" if news.get("topic") else "Top headlines"
    st.subheader(title)
    for number, article in enumerate(news["articles"], start=1):
        st.markdown(f"**{number}. [{article['title']}]({article['url']})**")
        if article["summary"]:
            st.write(article["summary"])
        st.caption(" · ".join(part for part in (article["publisher"], article["published"]) if part))
    st.caption(f"Source: {news['source']}")


def show_reply(reply: Reply) -> None:
    st.write(reply.text)
    for error in reply.errors:
        st.error(error)
    for note in reply.notes:
        st.info(note)
    if reply.weather:
        show_weather(reply.weather)
    if reply.news:
        show_news(reply.news)
    if reply.trace:
        with st.expander("How the agents handled this"):
            for step in reply.trace:
                st.text(step)


def ask(question: str) -> None:
    st.session_state.history.append(("user", question))
    with st.spinner("Agents are working..."):
        try:
            reply = st.session_state.orchestrator.handle(question)
        except Exception as error:  # last safety net: the chat must never crash
            reply = Reply(text="Something went wrong on my side.", errors=[f"{type(error).__name__}: {error}"])
    st.session_state.history.append(("assistant", reply))


with st.sidebar:
    st.header("Weather & News Agents")
    st.write("Ask about the weather, the news, or both in one question.")
    st.markdown(
        f"- Query understanding: **{'LLM + rules fallback' if llm.is_enabled() else 'rules (no API key)'}**\n"
        f"- News source: **{'GNews + RSS fallback' if os.environ.get('GNEWS_API_KEY') else 'Google News RSS (no API key)'}**\n"
        "- Weather source: **Open-Meteo (no API key)**"
    )
    st.subheader("Try an example")
    for example in EXAMPLES:
        if st.button(example, width="stretch"):
            ask(example)
    if st.button("Clear chat and cache"):
        st.session_state.orchestrator = Orchestrator()
        st.session_state.history = []
        cache.clear()

question = st.chat_input("Ask about weather or news...")
if question:
    ask(question)

if not st.session_state.history:
    st.title("🌦️ Weather & News Agents")
    st.write("Type a question below or pick an example on the left.")

for role, content in st.session_state.history:
    with st.chat_message(role):
        if role == "user":
            st.write(content)
        else:
            show_reply(content)