import json
from typing import Literal, List
from mcp.types import CallToolResult, Tool, TextContent
from mcp_client import MCPClient
from core import ui
from local_tools import LocalTool
from anthropic.types import Message, ToolResultBlockParam

LOCAL_LABEL = "local"


class ToolManager:
    """Gives Claude two kinds of tools through one interface.

    - local tools: Python functions run in this process (see local_tools/)
    - MCP tools: provided by MCP servers (see `servers:` in config.yaml)

    On a name collision a local tool wins over an MCP tool, and the first MCP
    client wins over later ones.
    """

    @classmethod
    async def get_all_tools(
        cls,
        clients: dict[str, MCPClient],
        local_tools: dict[str, LocalTool] | None = None,
    ) -> list[Tool]:
        """Gets all tool schemas (local first, then MCP) in Anthropic format."""
        local_tools = local_tools or {}
        tools = [t.to_anthropic() for t in local_tools.values()]
        seen: set[str] = set(local_tools)

        for client in clients.values():
            for t in await client.list_tools():
                if t.name in seen:  # duplicate names are rejected by the API
                    continue
                seen.add(t.name)
                tools.append(
                    {
                        "name": t.name,
                        "description": t.description,
                        "input_schema": t.inputSchema,
                    }
                )
        return tools

    @classmethod
    async def _build_tool_map(
        cls, clients: list[MCPClient], local_names: set[str]
    ) -> dict[str, MCPClient]:
        """Maps MCP tool name -> owning client with one list_tools call per client."""
        tool_map: dict[str, MCPClient] = {}
        for client in clients:
            for tool in await client.list_tools():
                if tool.name in local_names:
                    ui.info(
                        f"Warning: MCP tool '{tool.name}' from {client.server_name} "
                        "ignored, a local tool has the same name"
                    )
                    continue
                if tool.name in tool_map:
                    ui.info(
                        f"Warning: tool '{tool.name}' from {client.server_name} "
                        f"ignored, already provided by {tool_map[tool.name].server_name}"
                    )
                    continue
                tool_map[tool.name] = client
        return tool_map

    @classmethod
    def _build_tool_result_part(
        cls,
        tool_use_id: str,
        text: str,
        status: Literal["success"] | Literal["error"],
    ) -> ToolResultBlockParam:
        """Builds a tool result part dictionary."""
        return {
            "tool_use_id": tool_use_id,
            "type": "tool_result",
            "content": text,
            "is_error": status == "error",
        }

    @classmethod
    def _run_local_tool(
        cls, tool: LocalTool, tool_use_id: str, tool_input: dict
    ) -> ToolResultBlockParam:
        try:
            output = json.dumps(tool.func(**tool_input))
            ui.tool_use(tool.name, tool_input, LOCAL_LABEL, output, False)
            return cls._build_tool_result_part(tool_use_id, output, "success")
        except Exception as e:
            error_message = f"Error executing tool '{tool.name}': {e}"
            ui.tool_use(tool.name, tool_input, LOCAL_LABEL, error_message, True)
            return cls._build_tool_result_part(
                tool_use_id, json.dumps({"error": error_message}), "error"
            )

    @classmethod
    async def execute_tool_requests(
        cls,
        clients: dict[str, MCPClient],
        message: Message,
        local_tools: dict[str, LocalTool] | None = None,
    ) -> List[ToolResultBlockParam]:
        """Executes a list of tool requests against local tools and MCP clients."""
        local_tools = local_tools or {}
        tool_requests = [
            block for block in message.content if block.type == "tool_use"
        ]
        tool_result_blocks: list[ToolResultBlockParam] = []
        tool_map = await cls._build_tool_map(
            list(clients.values()), set(local_tools)
        )
        for tool_request in tool_requests:
            tool_use_id = tool_request.id
            tool_name = tool_request.name
            tool_input = tool_request.input

            if tool_name in local_tools:
                tool_result_blocks.append(
                    cls._run_local_tool(
                        local_tools[tool_name], tool_use_id, tool_input
                    )
                )
                continue

            client = tool_map.get(tool_name)

            if not client:
                ui.tool_use(
                    tool_name, tool_input, None, "Could not find that tool", True
                )
                tool_result_part = cls._build_tool_result_part(
                    tool_use_id, "Could not find that tool", "error"
                )
                tool_result_blocks.append(tool_result_part)
                continue

            try:
                tool_output: CallToolResult | None = await client.call_tool(
                    tool_name, tool_input
                )
                items = []
                if tool_output:
                    items = tool_output.content
                content_list = [
                    item.text for item in items if isinstance(item, TextContent)
                ]
                is_error = bool(tool_output and tool_output.isError)
                ui.tool_use(
                    tool_name,
                    tool_input,
                    client.server_name,
                    "\n".join(content_list),
                    is_error,
                )
                content_json = json.dumps(content_list)
                tool_result_part = cls._build_tool_result_part(
                    tool_use_id,
                    content_json,
                    "error" if is_error else "success",
                )
            except Exception as e:
                error_message = f"Error executing tool '{tool_name}': {e}"
                ui.tool_use(
                    tool_name, tool_input, client.server_name, error_message, True
                )
                tool_result_part = cls._build_tool_result_part(
                    tool_use_id,
                    json.dumps({"error": error_message}),
                    "error",
                )

            tool_result_blocks.append(tool_result_part)
        return tool_result_blocks
