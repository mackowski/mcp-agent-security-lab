import asyncio
import sys
import os
from dotenv import load_dotenv
from contextlib import AsyncExitStack

from mcp_client import MCPClient
from core.claude import Claude
from core.config import load_settings
from local_tools import get_local_tools

from core.cli_chat import CliChat
from core.cli import CliApp

load_dotenv()

# Developer config (config.yaml) + secrets (.env)
settings = load_settings()
anthropic_api_key = os.getenv("ANTHROPIC_API_KEY", "")

assert settings.model, "Error: set `model` in config.yaml or CLAUDE_MODEL in .env"
assert anthropic_api_key, (
    "Error: ANTHROPIC_API_KEY cannot be empty. Update .env"
)

# Local MCP servers that can be enabled via `servers:` in config.yaml
LOCAL_SERVERS = {
    "docs": "mcp_server.py",
}


def server_command(script: str) -> tuple[str, list[str]]:
    if os.getenv("USE_UV", "0") == "1":
        return "uv", ["run", script]
    return "python", [script]


async def main():
    claude_service = Claude(model=settings.model, settings=settings)

    unknown = [s for s in settings.servers if s not in LOCAL_SERVERS]
    assert not unknown, f"Unknown servers in config.yaml: {unknown}"
    assert "docs" in settings.servers, "config.yaml: `docs` server is required"

    local_tools = get_local_tools(settings.tools)

    extra_scripts = sys.argv[1:]
    clients = {}

    async with AsyncExitStack() as stack:
        for name in settings.servers:
            command, args = server_command(LOCAL_SERVERS[name])
            clients[name] = await stack.enter_async_context(
                MCPClient(command=command, args=args)
            )
        doc_client = clients["docs"]

        for i, server_script in enumerate(extra_scripts):
            client_id = f"client_{i}_{server_script}"
            client = await stack.enter_async_context(
                MCPClient(command="uv", args=["run", server_script])
            )
            clients[client_id] = client

        chat = CliChat(
            doc_client=doc_client,
            clients=clients,
            claude_service=claude_service,
            local_tools=local_tools,
        )

        cli = CliApp(chat)
        await cli.initialize()
        await cli.run()


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    asyncio.run(main())
