from core.claude import Claude
from mcp_client import MCPClient
from core.tools import ToolManager
from core import ui
from local_tools import LocalTool
from anthropic.types import MessageParam


class Chat:
    def __init__(
        self,
        claude_service: Claude,
        clients: dict[str, MCPClient],
        local_tools: dict[str, LocalTool] | None = None,
    ):
        self.claude_service: Claude = claude_service
        self.clients: dict[str, MCPClient] = clients
        self.local_tools: dict[str, LocalTool] = local_tools or {}
        self.messages: list[MessageParam] = []

    async def _process_query(self, query: str):
        self.messages.append({"role": "user", "content": query})

    async def run(
        self,
        query: str,
    ) -> str:
        final_text_response = ""

        await self._process_query(query)

        while True:
            response = self.claude_service.chat(
                messages=self.messages,
                tools=await ToolManager.get_all_tools(
                    self.clients, self.local_tools
                ),
            )

            self.claude_service.add_assistant_message(self.messages, response)

            if response.stop_reason == "tool_use":
                ui.assistant_text(
                    self.claude_service.text_from_message(response)
                )
                tool_result_parts = await ToolManager.execute_tool_requests(
                    self.clients, response, self.local_tools
                )

                self.claude_service.add_user_message(
                    self.messages, tool_result_parts
                )
            else:
                final_text_response = self.claude_service.text_from_message(
                    response
                )
                break

        return final_text_response
