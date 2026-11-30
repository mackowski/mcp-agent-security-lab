"""Local tools (plain tool calls, no MCP server).

To add a tool: create a module here, decorate a function with @local_tool(...),
import the module below, then list the function name under `tools:` in config.yaml.
"""

from local_tools.base import REGISTRY, LocalTool
from local_tools import datetime_tools  # noqa: F401  (registers its tools)


def get_local_tools(names: list[str]) -> dict[str, LocalTool]:
    """Return the enabled tools by name. Use ["all"] to enable everything."""
    if names == ["all"]:
        return dict(REGISTRY)
    unknown = [n for n in names if n not in REGISTRY]
    if unknown:
        raise ValueError(
            f"Unknown local tools in config.yaml: {unknown}. Available: {sorted(REGISTRY)}"
        )
    return {n: REGISTRY[n] for n in names}
