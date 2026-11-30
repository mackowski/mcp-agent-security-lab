from dataclasses import dataclass
from typing import Any, Callable

# name -> LocalTool, filled by the @local_tool decorator when a module is imported
REGISTRY: dict[str, "LocalTool"] = {}


@dataclass
class LocalTool:
    """A plain tool call: a Python function plus the JSON schema Claude sees.

    Unlike an MCP tool it runs inside this process, with no server involved.
    """

    name: str
    description: str
    input_schema: dict
    func: Callable[..., Any]

    def to_anthropic(self) -> dict:
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema,
        }


def local_tool(description: str, input_schema: dict):
    """Register a function as a local tool. The function name is the tool name."""

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        if func.__name__ in REGISTRY:
            raise ValueError(f"Duplicate local tool: {func.__name__}")
        REGISTRY[func.__name__] = LocalTool(
            name=func.__name__,
            description=description,
            input_schema=input_schema,
            func=func,
        )
        return func

    return decorator
