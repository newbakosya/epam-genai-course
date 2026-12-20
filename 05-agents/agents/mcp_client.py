"""One small function to call a tool on one of our MCP servers.

The servers are described in mcp_config/servers.json. For every call we start
the server as a subprocess, talk MCP over stdin/stdout, read the answer and
stop the server. It is slower than keeping a connection open, but simple and
safe inside Streamlit, and the cache in the agents hides the cost.
"""

import asyncio
import json
import os
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "mcp_config" / "servers.json"
CALL_TIMEOUT = 30  # seconds for the whole call


class MCPToolError(Exception):
    """The tool answered with an error, or the server could not be reached."""


def load_config() -> dict:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


async def _call(server_name: str, tool: str, arguments: dict) -> dict:
    config = load_config()[server_name]
    # the subprocess gets a minimal environment, so API keys must be passed explicitly
    env = {name: os.environ[name] for name in config["pass_env"] if os.environ.get(name)}
    params = StdioServerParameters(
        command=sys.executable,  # the same Python (and venv) the app runs in
        args=[str(ROOT / config["script"])],
        env=env,
    )
    async with Client(params, read_timeout_seconds=CALL_TIMEOUT) as client:
        result = await client.call_tool(tool, arguments)
    text = result.content[0].text if result.content else ""
    if result.is_error:
        # the SDK prefixes tool errors with "Error executing tool <name>: "
        if text.startswith("Error executing tool") and ": " in text:
            text = text.split(": ", 1)[1]
        raise MCPToolError(text or "Unknown tool error")
    return json.loads(text)


def call_tool(server_name: str, tool: str, arguments: dict) -> dict:
    """Synchronous wrapper: Streamlit code is sync, the MCP SDK is async."""
    try:
        return asyncio.run(asyncio.wait_for(_call(server_name, tool, arguments), CALL_TIMEOUT))
    except MCPToolError:
        raise
    except asyncio.TimeoutError:
        raise MCPToolError(f"The {server_name} server did not answer in {CALL_TIMEOUT} seconds")
    except Exception as error:  # server did not start, broken JSON, etc.
        raise MCPToolError(f"Could not reach the {server_name} server ({type(error).__name__})")