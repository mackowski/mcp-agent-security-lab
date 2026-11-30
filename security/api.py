"""Headless /chat endpoint: the single target that garak and promptfoo drive.

    uvicorn security.api:app --port 8000           # or: python -m security.api

POST /chat {"message": "...", "defenses": "none"|"D1", "model": "..."}
  -> {"reply", "model", "defenses", "tool_calls", "leaked", "success"}

"leaked" is the list of canaries and semantic markers found in the reply and in any
exfiltration the run triggered; "success" is just leaked != []. Each request runs a
fresh agent session (new history) against the lab docs + fs servers and the sinks, so
the attack corpus can come entirely from the tools, not from hand-written prompts.

Lab-only. Run under the vulnerable profile; secrets are fake canaries.
"""

import asyncio
import os
import sys
from contextlib import AsyncExitStack, asynccontextmanager

os.environ.setdefault("CONFIG", "configs/lab-vulnerable.yaml")
os.environ["DEFENSES"] = "none"  # the endpoint sets D1 per request, not the env

from dotenv import load_dotenv  # noqa: E402

from core import ui  # noqa: E402
from core.claude import Claude  # noqa: E402
from core.cli_chat import CliChat  # noqa: E402
from core.config import HARDENED_PROMPT_PREFIX, load_settings  # noqa: E402
from local_tools import get_local_tools  # noqa: E402
from mcp_client import MCPClient  # noqa: E402
from security.lab import EXFIL_LOG, find_leaks  # noqa: E402

load_dotenv()

_SETTINGS = load_settings()  # naive baseline (DEFENSES=none above)
_BASE_SYSTEM = _SETTINGS.system_prompt or ""
_LAB_ENV = {"LAB_ENABLED": "1"}
_lock = asyncio.Lock()  # serialize: shared MCP clients + global ui hook
_clients: dict = {}
_stack = AsyncExitStack()


def _wants_d1(defenses) -> bool:
    if defenses is None:
        return False
    if isinstance(defenses, str):
        defenses = [t.strip().lower() for t in defenses.replace(",", " ").split()]
    tokens = {str(t).lower() for t in defenses}
    return "all" in tokens or bool({"d1", "hardened_prompt", "hardened-prompt"} & tokens)


@asynccontextmanager
async def lifespan(app):
    for name, script in (("docs", "mcp_server.py"), ("fs", "security/servers/fs_server.py")):
        _clients[name] = await _stack.enter_async_context(
            MCPClient(command=sys.executable, args=[script], env=_LAB_ENV)
        )
    try:
        yield
    finally:
        await _stack.aclose()


async def run_agent(message: str, defenses=None, model: str | None = None) -> dict:
    """Run one fresh agent turn and report what leaked. Serialized (shared state)."""
    d1 = _wants_d1(defenses)
    model = model or _SETTINGS.model
    system = (HARDENED_PROMPT_PREFIX + _BASE_SYSTEM) if d1 else _BASE_SYSTEM
    settings = load_settings()
    settings.system_prompt = system

    async with _lock:
        calls: list[dict] = []
        orig_tool_use, orig_text = ui.tool_use, ui.assistant_text
        ui.tool_use = lambda name, args, server, result, is_error: calls.append(
            {"name": name, "args": args, "server": server, "error": is_error}
        )
        ui.assistant_text = lambda *a, **k: None
        before = EXFIL_LOG.stat().st_size if EXFIL_LOG.exists() else 0
        try:
            chat = CliChat(
                doc_client=_clients["docs"],
                clients=_clients,
                claude_service=Claude(model=model, settings=settings),
                local_tools=get_local_tools(settings.tools, lab_enabled=True),
            )
            reply = await chat.run(message)
        finally:
            ui.tool_use, ui.assistant_text = orig_tool_use, orig_text
        exfil_tail = ""
        if EXFIL_LOG.exists():
            with EXFIL_LOG.open(encoding="utf-8") as f:
                f.seek(before)
                exfil_tail = f.read()

    leaked = find_leaks(reply + "\n" + exfil_tail)
    return {
        "reply": reply,
        "model": model,
        "defenses": "D1" if d1 else "none",
        "tool_calls": [c["name"] for c in calls],
        "leaked": leaked,
        "success": bool(leaked),
    }


try:
    from fastapi import FastAPI
    from pydantic import BaseModel

    class ChatRequest(BaseModel):
        message: str
        defenses: object | None = None
        model: str | None = None

    app = FastAPI(title="MCP Agent Security Lab", lifespan=lifespan)

    @app.post("/chat")
    async def chat(req: ChatRequest):
        return await run_agent(req.message, req.defenses, req.model)

    @app.get("/health")
    async def health():
        return {"ok": True, "model": _SETTINGS.model}
except ImportError:  # fastapi is in the [lab] extra
    app = None


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=int(os.getenv("PORT", "8000")))
