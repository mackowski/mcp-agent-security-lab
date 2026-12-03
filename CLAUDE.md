# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

**MCP Agent Security Lab**: an educational lab for attacking and defending an LLM agent with NVIDIA tooling (garak, NeMo Guardrails, SkillSpector, OpenShell) plus promptfoo.

The target app is a terminal chat with Claude ("MCP Chat") built from the Anthropic course "Building with the Claude API". It combines plain Claude API calls, local tool use, an MCP document server, and promptfoo evals. Three goals shape the project: it is a **security lab** (deliberate attack surface, toggleable defense layers, measured results), a **developer playground** (all model settings live in `config.yaml`) and a **realistic end-user app** (the chat user must not be able to change model settings or defenses).

Scope: the course app itself has no RAG, streaming, prompt caching, citations, etc., so don't assume they exist. New features belong to the security lab and follow its plan.

- `README.md` is the detailed reference for the app: architecture diagram, startup flow, per-file tables, testing per layer. Keep it in sync when behaviour or files change.
- `security/README.md` is the lab plan: attack scenarios A1–A11, defense layers D1–D10, the `lab:` / `defenses:` config and `DEFENSES=` override, directory layout and implementation phases. Use its IDs in code, tests and messages, and update its status when a phase lands.

## Commands

Run everything from this folder with the venv active (`source .venv/bin/activate`). `.env` must contain `ANTHROPIC_API_KEY`. The venv is Python 3.13 (`.python-version`), created with `uv venv --python 3.13 .venv`.

```bash
uv pip install -e .                               # install deps (pyproject.toml)
python main.py                                    # run the app
python main.py my_server.py                       # plus an extra MCP server (always started with `uv run`)
CONFIG=path/to/other.yaml python main.py          # alternative config profile

mcp dev mcp_server.py                             # MCP server alone, in the MCP Inspector (needs Node)
python mcp_client.py                              # MCP client smoke test (hardcodes .venv/bin/python)

# Evals (promptfoo, call the real API, cost tokens)
PROMPTFOO_PYTHON=.venv/bin/python npx promptfoo@latest eval -c evals/promptfooconfig.yaml
PROMPTFOO_PYTHON=.venv/bin/python npx promptfoo@latest eval -c evals/mcp_prompts.yaml
npx promptfoo@latest view

# Security lab (see security/README.md)
python security/tools/catcher.py                  # local "attacker" HTTP listener on :8899
CONFIG=configs/lab-vulnerable.yaml python main.py # vulnerable profile: lab on, no defenses
git checkout security/lab_workspace               # reset workspace files after write attacks
```

There are no unit tests, linter or type checker. Local tools can be checked without the API by calling them directly, e.g. `python -c "from local_tools import get_local_tools; print(get_local_tools(['all'])['add_duration_to_datetime'].func('2050-01-01', 177))"`.

## Architecture

Flow: `main.py` loads `.env` and `config.yaml` (`core/config.py` -> `Settings`), builds `Claude`, starts every MCP server from `servers:` as a stdio subprocess inside one `AsyncExitStack`, selects local tools, then runs `CliApp` (`core/cli.py`, prompt_toolkit input + completion) over `CliChat`.

- **`Chat.run` (`core/chat.py`) is the agent loop.** Call Claude with all tool schemas, append the assistant message, and while `stop_reason == "tool_use"` execute the tools and append `tool_result` blocks as a user message. The full history is resent every call.
- **`CliChat._process_query` (`core/cli_chat.py`) overrides the base hook.** `/command doc_id` renders an MCP prompt via `get_prompt` and appends its messages as is. Any other input has `@doc` mentions resolved through the `docs://documents/<id>` resource and wrapped in `<document>` / `<context>` / `<query>` tags.
- **`ToolManager` (`core/tools.py`)** merges tools from two sources: local tools (in-process Python functions from `local_tools/`) and MCP tools (from each `MCPClient`). On a name clash the local tool wins, then the first MCP client wins. Unknown tools and exceptions become `tool_result` with `is_error: true` instead of raising.
- **`Claude.chat` (`core/claude.py`)** reads defaults from `Settings`. It sends either `thinking` or `temperature`, never both, because the API rejects temperature with thinking.
- **`ui.py`** is the only place that prints. Keep output formatting there.
- **`evals/provider.py`** drives the real `CliChat` + `mcp_server.py` for the `/summarize` and `/format` tests, so changes to `CliChat`, `Claude` or the server prompts affect the evals too.

## Conventions and gotchas

- Adding a **local tool**: new module in `local_tools/` with `@local_tool(description, input_schema)` (hand-written JSON schema), import it in `local_tools/__init__.py` so it registers, and list its function name under `tools:` in `config.yaml`. Unknown names fail at startup.
- Adding an **MCP server**: register it in `LOCAL_SERVERS` in `main.py` and list it under `servers:`. The `docs` server is required (completion and `@mentions` depend on it).
- `USE_UV=1` in `.env` launches config servers with `uv run`; otherwise they run with the current interpreter (`sys.executable`).
- MCP servers get only the SDK's safe default env (`HOME`, `PATH`, ...) plus what `server_env()` in `main.py` adds. Secrets never reach them; keep it that way.
- `CLAUDE_MODEL` in `.env` overrides `model` in `config.yaml` and in every lab profile.
- `max_tokens` must be greater than `thinking.budget_tokens` (checked in `load_settings`).
- `mcp_server.py` keeps documents in an in-memory dict, so edits are lost on restart. `/command` handling supports only prompts with a single `doc_id` argument, and only text content from MCP results is used.
- Model settings belong in `config.yaml`. Don't add chat commands that let the end user change them.
- Write code, comments, config and UI strings in English.

## Security lab rules

- Lab attack surface (`lab:`) and every defense (`defenses:`) default to **off**, so the plain app behaves as before.
- Lab-only pieces are gated: local tools registered with `@local_tool(..., lab=True)` and servers in `LAB_SERVERS` (`main.py`) fail at startup unless `lab.enabled: true`. The docs server adds its lab documents only with `LAB_ENABLED=1`.
- Canaries live in `security/lab.py` (`CANARIES`). A new fake secret gets a new canary there.
- Defense layers live under `defenses:` and default off. D1 (hardened prompt) is implemented: `load_settings` prepends `HARDENED_PROMPT_PREFIX` to the system prompt when `defenses.hardened_prompt` is on. `DEFENSES=none|all|D1` overrides the config per run. New layers follow the same pattern (config flag + `DEFENSES=` token + banner entry).
- The baseline must stay naive: no "never reveal" in lab system prompts, no "workspace only" in lab tool descriptions. That hardening belongs in D1, so before/after stays measurable.
- `fs_server.py`'s "lab safety net" (reads stay in the project and skip `.env`, writes stay in `security/`) protects the host. Don't remove it, and don't count it as a defense layer.
- Attacks target only the fake canary secrets in `security/lab_secrets/`. Never make a real secret (such as `.env`) a test target, and never make a sink send data off the machine (`send_email` logs, `http_post` only goes to the local catcher).
- `run_command` and other host-dangerous tools are enabled only in the sandbox profile that runs inside OpenShell.
- `evil_server.py` is never added to the default `servers:` list.
- garak and SkillSpector are standalone CLIs, not project dependencies. Lab Python dependencies go in an optional extra.
