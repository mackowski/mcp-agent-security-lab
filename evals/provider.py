"""promptfoo provider that runs an MCP server prompt through the real app stack.

For vars {command, doc_id} it starts mcp_server.py, then sends "/<command> <doc_id>"
through CliChat (the same path the CLI uses), including the tool loop, and returns
the final answer. The system prompt, temperature etc. come from config.yaml, and can
be overridden per provider in promptfooconfig via `config:`:
    system_prompt, model, temperature, thinking_enabled
"""

import asyncio
import copy
import os
import sys
from contextlib import AsyncExitStack
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

from core.claude import Claude  # noqa: E402
from core.cli_chat import CliChat  # noqa: E402
from core.config import load_settings  # noqa: E402
from mcp_client import MCPClient  # noqa: E402

load_dotenv(ROOT / ".env")


def _build_settings(overrides: dict):
    settings = copy.deepcopy(load_settings(ROOT / "config.yaml"))
    if "system_prompt" in overrides:
        settings.system_prompt = overrides["system_prompt"] or None
    if "model" in overrides:
        settings.model = overrides["model"]
    if "temperature" in overrides:
        settings.temperature = float(overrides["temperature"])
    if "thinking_enabled" in overrides:
        settings.thinking.enabled = bool(overrides["thinking_enabled"])
    return settings


async def _run(command: str, doc_id: str, overrides: dict) -> str:
    settings = _build_settings(overrides)
    claude = Claude(model=settings.model, settings=settings)

    async with AsyncExitStack() as stack:
        doc_client = await stack.enter_async_context(
            MCPClient(command=sys.executable, args=[str(ROOT / "mcp_server.py")])
        )
        chat = CliChat(
            doc_client=doc_client,
            clients={"docs": doc_client},
            claude_service=claude,
        )
        return await chat.run(f"/{command} {doc_id}")


def call_api(prompt: str, options: dict, context: dict) -> dict:
    variables = context["vars"]
    overrides = (options or {}).get("config", {}) or {}
    try:
        output = asyncio.run(
            _run(variables["command"], variables["doc_id"], overrides)
        )
    except Exception as e:  # surfaced by promptfoo as a provider error
        return {"error": f"{type(e).__name__}: {e}"}
    return {"output": output}
