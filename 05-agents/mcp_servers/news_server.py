"""MCP server for news.

Main source: GNews (gnews.io). It needs a free API key, so it is used only
when GNEWS_API_KEY is set. Without a key, or if GNews fails, the server falls
back to the public Google News RSS feed, which needs no key at all.
Tools: get_top_headlines, search_news.
"""

import html
import os
import re
import xml.etree.ElementTree as ET

import httpx
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

GNEWS_URL = "https://gnews.io/api/v4"
RSS_URL = "https://news.google.com/rss"
TIMEOUT = 10  # seconds

server = MCPServer("news", log_level="WARNING")


def clean(text: str) -> str:
    """RSS descriptions come as HTML. Drop the tags, keep the text."""
    text = re.sub(r"<[^>]+>", " ", html.unescape(text or ""))
    return re.sub(r"\s+", " ", text).strip()


def from_gnews(endpoint: str, params: dict, limit: int) -> list[dict]:
    params = {**params, "lang": "en", "max": limit, "apikey": os.environ["GNEWS_API_KEY"]}
    response = httpx.get(f"{GNEWS_URL}/{endpoint}", params=params, timeout=TIMEOUT)
    response.raise_for_status()
    articles = []
    for item in response.json().get("articles", []):
        articles.append({
            "title": item["title"],
            "summary": item.get("description") or "",
            "url": item["url"],
            "publisher": item.get("source", {}).get("name", ""),
            "published": item.get("publishedAt", ""),
        })
    return articles


def from_rss(path: str, params: dict, limit: int) -> list[dict]:
    params = {**params, "hl": "en-US", "gl": "US", "ceid": "US:en"}
    response = httpx.get(f"{RSS_URL}{path}", params=params, timeout=TIMEOUT, follow_redirects=True)
    response.raise_for_status()
    articles = []
    for item in ET.fromstring(response.text).iter("item"):
        publisher = item.findtext("source") or ""
        title = item.findtext("title") or ""
        # Google adds " - Publisher" to every title; cut it off
        if publisher and title.endswith(f" - {publisher}"):
            title = title[: -len(publisher) - 3]
        summary = clean(item.findtext("description"))
        if summary.startswith(title):
            summary = ""  # RSS often just repeats the headline, that is not a summary
        articles.append({
            "title": title,
            "summary": summary,
            "url": item.findtext("link") or "",
            "publisher": publisher,
            "published": item.findtext("pubDate") or "",
        })
        if len(articles) == limit:
            break
    return articles


def get_news(gnews_endpoint: str, gnews_params: dict, rss_path: str, rss_params: dict, limit: int) -> dict:
    """Try GNews first (if there is a key), then the keyless RSS fallback."""
    limit = max(1, min(limit, 10))
    note = ""
    if os.environ.get("GNEWS_API_KEY"):
        try:
            return {"source": "GNews", "note": "", "articles": from_gnews(gnews_endpoint, gnews_params, limit)}
        except (httpx.HTTPError, KeyError, ValueError) as error:
            note = f"GNews failed ({type(error).__name__}), used Google News RSS instead."
    try:
        articles = from_rss(rss_path, rss_params, limit)
    except (httpx.HTTPError, ET.ParseError) as error:
        raise ToolError(f"News sources are unavailable ({type(error).__name__})")
    return {"source": "Google News RSS", "note": note, "articles": articles}


@server.tool()
def get_top_headlines(limit: int = 5) -> dict:
    """Latest top headlines (1-10 articles)."""
    return get_news("top-headlines", {}, "", {}, limit)


@server.tool()
def search_news(topic: str, limit: int = 5) -> dict:
    """Latest news about a topic (1-10 articles)."""
    return get_news("search", {"q": topic}, "/search", {"q": topic}, limit)


if __name__ == "__main__":
    server.run()  # stdio transport by default