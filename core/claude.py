from anthropic import Anthropic
from anthropic.types import Message

from core.config import Settings


class Claude:
    def __init__(self, model: str, settings: Settings | None = None):
        self.client = Anthropic()
        self.model = model
        self.settings = settings or Settings(model=model)

    def add_user_message(self, messages: list, message):
        user_message = {
            "role": "user",
            "content": message.content
            if isinstance(message, Message)
            else message,
        }
        messages.append(user_message)

    def add_assistant_message(self, messages: list, message):
        assistant_message = {
            "role": "assistant",
            "content": message.content
            if isinstance(message, Message)
            else message,
        }
        messages.append(assistant_message)

    def text_from_message(self, message: Message):
        return "\n".join(
            [block.text for block in message.content if block.type == "text"]
        )

    def chat(
        self,
        messages,
        system=None,
        temperature=None,
        stop_sequences=None,
        tools=None,
        thinking=None,
        thinking_budget=None,
        max_tokens=None,
    ) -> Message:
        """Call the API. Unset arguments fall back to the developer config."""
        s = self.settings
        system = system if system is not None else s.system_prompt
        thinking = s.thinking.enabled if thinking is None else thinking
        thinking_budget = thinking_budget or s.thinking.budget_tokens

        params = {
            "model": self.model,
            "max_tokens": max_tokens or s.max_tokens,
            "messages": messages,
        }

        if stop_sequences:
            params["stop_sequences"] = stop_sequences

        if thinking:
            # The API only allows the default temperature with extended thinking.
            params["thinking"] = {
                "type": "enabled",
                "budget_tokens": thinking_budget,
            }
        else:
            params["temperature"] = (
                s.temperature if temperature is None else temperature
            )

        if tools:
            params["tools"] = tools

        if system:
            params["system"] = system

        message = self.client.messages.create(**params)
        return message
