"""Manual check of each MCP server on its own, without the agents and the UI.

Run:  python check_servers.py
"""

import asyncio
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters

CHECKS = [
    ("mcp_servers/weather_server.py", "get_current_weather", {"city": "Astana"}),
    ("mcp_servers/weather_server.py", "get_forecast", {"city": "London", "days": 2}),
    ("mcp_servers/weather_server.py", "get_current_weather", {"city": "Qwertyuiop"}),
    ("mcp_servers/news_server.py", "get_top_headlines", {"limit": 2}),
    ("mcp_servers/news_server.py", "search_news", {"topic": "artificial intelligence", "limit": 2}),
]


async def check(script: str, tool: str, arguments: dict) -> None:
    # start the server as a subprocess and talk to it over stdin/stdout
    params = StdioServerParameters(command=sys.executable, args=[script])
    async with Client(params) as client:
        tools = await client.list_tools()
        result = await client.call_tool(tool, arguments)
    status = "ERROR" if result.is_error else "OK"
    print(f"\n[{status}] {script} -> {tool}({arguments})")
    print("  tools on this server:", [t.name for t in tools.tools])
    print("  answer:", result.content[0].text[:600])


for script, tool, arguments in CHECKS:
    if Path(script).exists():
        asyncio.run(check(script, tool, arguments))
    else:
        print(f"\n[SKIP] {script} is not created yet")