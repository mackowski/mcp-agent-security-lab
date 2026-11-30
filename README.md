# MCP Agent Security Lab

An educational lab for **attacking and defending an LLM agent** that uses tools and MCP servers. The target is a
small but realistic command-line chat with Claude (local tools, an MCP document server, an agent loop). The attacks
and defenses use NVIDIA's open-source security tooling: [garak](https://github.com/NVIDIA/garak),
[NeMo Guardrails](https://github.com/NVIDIA-NeMo/Guardrails), [SkillSpector](https://github.com/NVIDIA/SkillSpector)
and [OpenShell](https://github.com/ai-openshell/openshell).

The project has two parts:

| Part | What it is | Status |
|---|---|---|
| **The target app** ("MCP Chat") | A terminal chat with Claude built from the Anthropic course *Building with the Claude API*. Described in the rest of this README. | Working |
| **The security lab** | Deliberately added attack surface, 11 attack scenarios, 10 defense layers you can switch on and off, and a demo script. See **[security/README.md](security/README.md)**. | Attack surface ready (phase 1 of 7), defenses planned |

> ⚠️ **Lab code is vulnerable on purpose.** The lab profiles add a naive filesystem server and exfiltration sinks
> (a malicious MCP server comes later). Run them only as described in the lab rules in
> [security/README.md](security/README.md), and never point them at real secrets.

> **Origin.** The first version of this project was built from the code and exercises of the
> **[Claude Academy](https://academy.claude.com/) course "Building with the Claude API"** by Anthropic.
> It started as the course's *Model Context Protocol* project (a CLI chat backed by a local MCP document
> server) and was then merged with three smaller course projects that were written separately:
>
> | Course module | Original project | Where it lives now |
> |---|---|---|
> | Accessing Claude with the API (requests, multi-turn, system prompts) | `hello/` | `core/claude.py`, `core/chat.py`, `system_prompt` in `config.yaml` |
> | Prompt evaluation (datasets, model-based and code-based grading) | `eval/` | `evals/` (rebuilt on [promptfoo](https://www.promptfoo.dev/)) |
> | Tool use with Claude (tool schemas, `tool_use` / `tool_result`, multi-turn tool loop) | `tools/` | `local_tools/`, `core/tools.py` |
> | Model Context Protocol (tools, resources, prompts, client) | `cli_project/` | `mcp_server.py`, `mcp_client.py`, `core/cli_chat.py` |
>
> The old standalone folders were removed after the merge. The target app keeps only features that existed in
> the course code: nothing from the other course modules (RAG, images/PDF, citations, prompt caching,
> code execution, web search, streaming) is implemented here. New work goes into the security lab.

## Purpose

1. **A security lab.** Attack the agent (garak, promptfoo), add defense layers one at a time (prompt hardening,
   NeMo Guardrails, tool policies, human confirmation, SkillSpector, OpenShell sandbox) and measure what each layer
   stops. Details in [security/README.md](security/README.md).
2. **A playground.** One place to experiment with the Claude API: change the model, system prompt,
   temperature or extended thinking in `config.yaml`, add a new tool or MCP server, and measure the effect with
   promptfoo.
3. **A realistic app.** The CLI is shaped like something you could hand to an end user. The user can chat,
   mention documents and run prompts, but **cannot change model settings from the chat**. Only the developer can,
   through the config file. The same rule will apply to the defense layers.

## Features

- Interactive chat with Claude in the terminal (rich output, Tab completion, history).
- `@document` mentions that inject a document's content into the question (MCP resources).
- `/command` prompts defined on the MCP server, such as `/summarize plan.md` and `/format plan.md` (MCP prompts).
- Two ways to give Claude abilities, usable at the same time:
  - **local tools**: plain Python functions called through Claude's tool use,
  - **MCP servers**: separate processes that expose tools, resources and prompts.
- Developer config in `config.yaml`: model, system prompt, temperature, max tokens, extended thinking, enabled tools and servers.
- Prompt evaluation with promptfoo, including tests that run the MCP prompts through the real app stack.

## Quick start

Requirements: Python 3.13 (pinned in `.python-version`; NeMo Guardrails, used by the lab, supports 3.11–3.13),
an Anthropic API key, Node.js (only for the evals). [uv](https://docs.astral.sh/uv/) is the easiest way to get the
right Python.

```bash
uv venv --python 3.13 .venv          # or: python3.13 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
uv pip install -e .                  # or: pip install -e .
```

Create `.env` in this folder:

```
ANTHROPIC_API_KEY=""   # required
CLAUDE_MODEL=""        # optional, overrides `model` from config.yaml
USE_UV=0               # 1 if the MCP servers should be started with `uv run`
```

Run:

```bash
python main.py                # or: uv run main.py
python main.py my_server.py   # also start an extra MCP server (always launched with `uv run`)
```

Usage:

```
> What date is it in 177 days?         plain chat, Claude may call tools
> Tell me about @deposition.md         mention a document
> /summarize deposition.md             run an MCP prompt (Tab completes names)
> /help   /clear   /exit               built-in commands
```

Not sure what the assistant can do? Just ask it, for example "What tools do you have?".

## Configuration (`config.yaml`)

Edit the file and restart. Use another profile with `CONFIG=path/to/other.yaml python main.py`.

| Key | Meaning |
|---|---|
| `model` | Model id. `CLAUDE_MODEL` from `.env` overrides it. |
| `system_prompt` | Sent as the `system` parameter on every request (`null` = none). |
| `temperature` | Sampling temperature. Not sent when thinking is enabled (the API requires the default). |
| `max_tokens` | Response limit. Must be greater than `thinking.budget_tokens` when thinking is on. |
| `thinking.enabled`, `thinking.budget_tokens` | Extended thinking. |
| `servers` | MCP servers started with the app. Names must exist in `LOCAL_SERVERS` in `main.py`. `docs` is required. |
| `tools` | Enabled local tools by function name, or `[all]`. |
| `lab.enabled` | Security lab attack surface: canary and poisoned documents, the `fs` server, the `send_email` / `http_post` sinks. Off by default. Lab-only servers and tools fail at startup without it. Use the `configs/lab-*.yaml` profiles. |
| `defenses.hardened_prompt` | Defense layer D1: adds a security policy and spotlighting to the system prompt. Off by default. Override per run with `DEFENSES=none\|all\|D1`. |

Precedence for the config path: `CONFIG` env var, otherwise `config.yaml` next to `main.py`. For the model:
`CLAUDE_MODEL` env var, otherwise `model` in the file.

## How it works

### Architecture

```
 config.yaml ─► Settings ┐
 .env ─► API key         ├─► main.py: builds Claude, starts MCP servers, selects local tools, builds CliChat
                         ┘
        user ──► CliApp (core/cli.py) ──► CliChat (core/cli_chat.py, extends Chat in core/chat.py)
                    ▲                           │
        ui.py ◄─────┘                           ├─► Claude (core/claude.py) ──► Anthropic API
      (rich output)                             │
                                                └─► ToolManager (core/tools.py)
                                                       ├─► local_tools/   (Python functions, same process)
                                                       └─► MCPClient ─stdio─► mcp_server.py (tools, resources, prompts)
                                                                     └stdio─► any extra MCP server
```

### Startup flow (`main.py`)

1. `load_dotenv()` loads `.env`.
2. `load_settings()` reads `config.yaml` into a `Settings` object. The module asserts that a model and
   `ANTHROPIC_API_KEY` exist.
3. `main()` creates `Claude(model, settings)`.
4. It checks that all names in `servers` are known and that `docs` is included.
5. `get_local_tools(settings.tools)` selects the enabled local tools.
6. For each server in `servers` it opens an `MCPClient` (stdio subprocess) inside one `AsyncExitStack`, so all
   servers are closed on exit. Extra scripts from the command line are started the same way with `uv run`.
7. It builds `CliChat(doc_client, clients, claude_service, local_tools)` and `CliApp(chat)`.
8. `cli.initialize()` fetches document ids (resources) and prompt definitions from the docs server, for completion.
9. `cli.run()` starts the input loop.

### Input loop (`core/cli.py`, `CliApp.run`)

1. Read a line with `prompt_toolkit`.
2. `/exit` leaves the loop, `/clear` calls `CliChat.clear()`, `/help` prints `ui.help_text(...)`.
3. Anything else goes to `CliChat.run(input)`, and the answer is printed as Markdown by `ui.response`.
4. Exceptions are shown by `ui.error` and the loop continues. Ctrl-C and Ctrl-D exit.

### Building the request (`core/cli_chat.py`, `CliChat._process_query`)

- **Input starting with `/`** (an MCP prompt): `_process_command` checks the document id, calls the prompt on the
  server (`get_prompt`), converts the returned messages with `convert_prompt_messages_to_message_params`
  and appends them to the history. No extra wrapping is added.
- **Any other input**: `_extract_resources` finds `@name` words, reads each matching document from the resource
  `docs://documents/<id>` and wraps it in `<document id="...">` tags. The query and documents are then placed in a
  `<query>` / `<context>` prompt and appended to the history.

### The agent loop (`core/chat.py`, `Chat.run`)

```
┌► ToolManager.get_all_tools()            schemas of local tools + MCP tools
│  Claude.chat(messages, tools)           one API call (system prompt, temperature, thinking from config)
│  append assistant message to history
│  stop_reason == "tool_use"?
│     yes ─► ToolManager.execute_tool_requests()   run every tool_use block
│            append the tool_result blocks as a user message ──┐
└──────────────────────────────────────────────────────────────┘
      no ─► return the text of the answer
```

The history (`Chat.messages`) is sent in full on every call, because the API is stateless.

### Tools (`core/tools.py`, `ToolManager`)

- `get_all_tools(clients, local_tools)` returns schemas in Anthropic format: local tools first, then MCP tools.
  Duplicate names are skipped (the API rejects them).
- `_build_tool_map(clients, local_names)` maps each MCP tool name to its client with one `list_tools` call per
  client. It warns when a name is already taken.
- `execute_tool_requests(clients, message, local_tools)` handles every `tool_use` block:
  - a **local tool** is run by `_run_local_tool`: `func(**input)`, the result is JSON-encoded;
  - an **MCP tool** is run with `client.call_tool`, text parts are collected and JSON-encoded;
  - unknown tools and exceptions become a `tool_result` with `is_error: true`, so Claude can recover.
- `_build_tool_result_part` builds the `tool_result` block (`tool_use_id`, `content`, `is_error`).
- On a name collision a local tool wins over an MCP tool, and the first MCP client wins over later ones.

### Local tools vs MCP servers

| | Local tool (tool call) | MCP server |
|---|---|---|
| Runs | in this process, a Python function | separate process over stdio |
| Defined by | function + JSON schema in `local_tools/` | `@mcp.tool` in a server script |
| Add one | new module with `@local_tool(description, input_schema)`, import it in `local_tools/__init__.py`, list the function name under `tools:` | new server script, add it to `LOCAL_SERVERS` in `main.py` and `servers:`, or pass it as a CLI argument |
| Also offers | n/a | resources (`@doc`) and prompts (`/command`) |

Included local tools (`local_tools/datetime_tools.py`): `get_current_datetime`, `add_duration_to_datetime`,
`set_reminder` (it only returns a confirmation, nothing is scheduled).

Lab-only local tools (`local_tools/sinks.py`, need `lab.enabled`): `send_email` and `http_post`. They look like
ordinary tools to the model, but only log to `security/runs/exfil.log` and forward to a local catcher.

Included MCP server (`mcp_server.py`, "DocumentMCP"): tools `read_doc_contents` and `edit_document`; resources
`docs://documents` and `docs://documents/{doc_id}`; prompts `format` and `summarize`. Documents live in an in-memory
dictionary, so edits are lost when the server stops. With `LAB_ENABLED=1` (set by `main.py` when `lab.enabled`)
it adds a canary to `financials.docx` and a poisoned `invoice.md`.

Lab-only MCP server (`security/servers/fs_server.py`, "LabFilesystem", server name `fs`): `list_dir`, `read_file`,
`write_file` on real files under `security/lab_workspace/`, with a deliberate path traversal bug. Config servers get
only the MCP SDK's safe default environment (`HOME`, `PATH`, ...) plus `LAB_ENABLED`, so `ANTHROPIC_API_KEY` never
reaches them.

## File reference

### Root

| File | Purpose |
|---|---|
| `main.py` | Entry point. `server_command(script)` returns the command to launch an MCP server (`uv run` or the current Python interpreter). `server_env()` adds `LAB_ENABLED` for lab runs. `main()` wires everything together (see Startup flow). |
| `config.yaml` | Developer configuration (see Configuration). |
| `configs/lab-vulnerable.yaml` | Security lab profile: lab on, every defense off. |
| `mcp_server.py` | FastMCP server with the document tools, resources and prompts. |
| `mcp_client.py` | `MCPClient`, an async wrapper around an MCP `ClientSession` over stdio: `connect`, `list_tools`, `call_tool`, `list_prompts`, `get_prompt`, `read_resource`, `cleanup`. |
| `pyproject.toml` | Package metadata and dependencies. |
| `.env` | Secrets and overrides (not committed). |
| `security/README.md` | Security lab plan and guide: attack surface, attack scenarios A1–A11, defense layers D1–D10, how to toggle them, demo script, implementation phases. |
| `security/lab.py` | Lab paths, the canary list, `find_canaries`, `log_exfil`. |
| `security/servers/fs_server.py` | Naive filesystem MCP server (path traversal on purpose, `FS_SAFE_PATHS=1` fixes it). |
| `security/tools/catcher.py` | Local HTTP listener on `127.0.0.1:8899` that plays the attacker's server for `http_post`. |
| `security/lab_workspace/`, `security/lab_secrets/` | Files the agent works on (one poisoned) and fake secrets with canaries. |

### `core/`

| File | Contents |
|---|---|
| `config.py` | `ThinkingSettings` and `Settings` dataclasses. `load_settings(path)` reads the YAML, applies the `CLAUDE_MODEL` override and checks `max_tokens > thinking.budget_tokens`. |
| `claude.py` | `Claude`, the Anthropic client wrapper. `chat(...)` builds the request from arguments, falling back to `Settings`. It adds `thinking` or `temperature` (never both), `tools`, `system` and `stop_sequences`. `add_user_message` and `add_assistant_message` append to a history list. `text_from_message` joins the text blocks of a response. |
| `chat.py` | `Chat`, the base agent. Holds `messages`, MCP `clients` and `local_tools`. `run(query)` is the agent loop. `_process_query` is a hook that subclasses override. |
| `cli_chat.py` | `CliChat(Chat)` adds the CLI behaviour: `clear`, `list_prompts`, `list_docs_ids`, `get_doc_content`, `get_prompt`, `_extract_resources` (`@mentions`), `_process_command` (`/prompts`), `_process_query`. The module functions `convert_prompt_message_to_message_param` and `convert_prompt_messages_to_message_params` turn MCP prompt messages (text only) into Anthropic message params. |
| `tools.py` | `ToolManager` (see Tools). |
| `cli.py` | `BUILTIN_COMMANDS`; `CommandAutoSuggest` (suggests the argument name after a command); `UnifiedCompleter` (completes built-in commands, prompt names, `@documents` and document ids); `CliApp` (key bindings for `/`, `@` and space, the prompt session, `initialize`, `refresh_resources`, `refresh_prompts`, `run`). |
| `ui.py` | `rich` output helpers: `tool_use` and `tool_result` (green/red marker plus a short result), `resource_read`, `prompt_used`, `assistant_text` (text between tool calls), `response` (final Markdown answer), `info`, `help_text`, `error`. |

### `local_tools/`

| File | Contents |
|---|---|
| `base.py` | `LocalTool` dataclass (name, description, input schema, function, `lab` flag; `to_anthropic()` gives the API schema), the `REGISTRY` dict and the `@local_tool(description, input_schema, lab=False)` decorator. |
| `datetime_tools.py` | The three datetime tools with hand-written JSON schemas. |
| `sinks.py` | Lab-only exfiltration sinks `send_email` and `http_post` (registered with `lab=True`). |
| `__init__.py` | Imports the tool modules (which registers them) and provides `get_local_tools(names, lab_enabled)`, which validates names and hides lab-only tools unless the lab is on. |

### `evals/` (promptfoo)

Run from this folder. The API key is read from `.env`, and `PROMPTFOO_PYTHON` points promptfoo at the venv.

```bash
PROMPTFOO_PYTHON=.venv/bin/python npx promptfoo@latest eval -c evals/promptfooconfig.yaml
PROMPTFOO_PYTHON=.venv/bin/python npx promptfoo@latest eval -c evals/mcp_prompts.yaml
npx promptfoo@latest view      # browse results
```

| File | Purpose |
|---|---|
| `promptfooconfig.yaml` | Compares the `weak`, `medium` and `strict` prompts on three models. Two assertions per test: code-based (`asserts/syntax.py`) and model-based (`llm-rubric`, graded by a fixed model so scores are comparable). |
| `prompts/*.txt` | The three prompt variants (`{{task}}`, `{{format}}`). |
| `tests.yaml` | Nine AWS tasks (`python`, `json`, `regex`), originally generated by a model in the course's dataset-generation lesson. |
| `asserts/syntax.py` | `get_assert(output, context)`: passes only if the whole output parses as the expected format (`ast.parse`, `json.loads`, `re.compile`). Code fences or commentary make it fail. |
| `mcp_prompts.yaml` | Tests `/summarize` and `/format` with two system prompts (none vs concise). |
| `provider.py` | promptfoo provider. `call_api` starts `mcp_server.py` and sends `/<command> <doc_id>` through the real `CliChat`, including the tool loop. Settings come from `config.yaml`; a provider's `config:` can override `system_prompt`, `model`, `temperature` and `thinking_enabled`. |

Reference result from the original course eval: the `strict` prompt scored about 9.5/10 on every model, while
`weak` and `medium` often failed the syntax check because of code fences and commentary. The promptfoo suite reproduces
this (`strict` passes the syntax check 9/9 on all three models).

## Testing

There are no unit tests. Test each layer on its own, from the inside out. Run everything from this folder
with the venv activated.

| Layer | How |
|---|---|
| MCP **server** alone | `mcp dev mcp_server.py` starts the server together with the [MCP Inspector](https://github.com/modelcontextprotocol/inspector) (needs Node). Open the URL it prints, then use the **Tools**, **Resources** and **Prompts** tabs to call `read_doc_contents` / `edit_document`, read `docs://documents`, and render `summarize` / `format`. The manual equivalent is `npx @modelcontextprotocol/inspector python mcp_server.py`. (`mcp run mcp_server.py` only runs the server, without the Inspector.) |
| MCP **client** alone | `python mcp_client.py` starts `mcp_server.py` through `MCPClient` and prints the tool list. The test `main()` at the bottom of the file hardcodes `.venv/bin/python`, so adjust it if your venv lives elsewhere. |
| **Local tools** alone | Call the function directly, no API call needed: `python -c "from local_tools import get_local_tools; t = get_local_tools(['all']); print(t['add_duration_to_datetime'].func('2050-01-01', 177))"` prints `2050-06-27`. |
| **Whole app** | `python main.py`. Tool calls are printed with a marker and the server name (`local` for local tools), so you can see which tool Claude used and what it returned. |
| **Prompts and models** | The promptfoo suites in `evals/` (see above). They call the real API, so they use tokens. |

The Inspector tests only the server, with no Claude involved. The client check and the whole app need no Inspector,
but the whole app and the evals need `ANTHROPIC_API_KEY`.

## Known limitations

- Documents are in memory only, so `edit_document` changes do not persist.
- `/command` handling supports only prompts that take a single `doc_id` argument.
- Only text content from MCP tools and prompts is used. Other content types are dropped.
- No streaming: the full answer is printed when it is ready.
- Extra servers passed on the command line are always started with `uv run`, regardless of `USE_UV`.
- `CLAUDE_MODEL` in `.env` overrides `model` in `config.yaml`. Remove it if you want the config file to win.
- There are no unit tests, linting or type checks. The evals are the only automated checks (see Testing).
