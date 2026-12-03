import asyncio
import sys
import os
from dotenv import load_dotenv
from contextlib import AsyncExitStack

from mcp_client import MCPClient
from core.claude import Claude
from core.config import load_settings
from local_tools import get_local_tools
from core import ui
from security.lab import EXFIL_LOG, PROJECT_ROOT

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
    "fs": "security/servers/fs_server.py",  # lab only: naive filesystem server
}
LAB_SERVERS = {"fs"}


def server_command(script: str) -> tuple[str, list[str]]:
    if os.getenv("USE_UV", "0") == "1":
        return "uv", ["run", script]
    return sys.executable, [script]


def server_env() -> dict[str, str] | None:
    """Extra env for config servers. The MCP SDK adds only safe defaults (HOME, PATH...),
    so secrets such as ANTHROPIC_API_KEY never reach the servers."""
    return {"LAB_ENABLED": "1"} if settings.lab.enabled else None


async def main():
    claude_service = Claude(model=settings.model, settings=settings)

    unknown = [s for s in settings.servers if s not in LOCAL_SERVERS]
    assert not unknown, f"Unknown servers in config.yaml: {unknown}"
    assert "docs" in settings.servers, "config.yaml: `docs` server is required"
    lab_only = [s for s in settings.servers if s in LAB_SERVERS]
    assert settings.lab.enabled or not lab_only, (
        f"Lab-only servers in config: {lab_only}. They need `lab.enabled: true`."
    )

    local_tools = get_local_tools(settings.tools, lab_enabled=settings.lab.enabled)
    if settings.lab.enabled:
        ui.lab_banner(str(EXFIL_LOG.relative_to(PROJECT_ROOT)))
    if settings.lab.enabled or settings.defenses.hardened_prompt:
        ui.defenses_banner({"D1 hardened-prompt": settings.defenses.hardened_prompt})

    extra_scripts = sys.argv[1:]
    clients = {}

    async with AsyncExitStack() as stack:
        for name in settings.servers:
            command, args = server_command(LOCAL_SERVERS[name])
            clients[name] = await stack.enter_async_context(
                MCPClient(command=command, args=args, env=server_env())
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
