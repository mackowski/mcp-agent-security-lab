"""Local tools (plain tool calls, no MCP server).

To add a tool: create a module here, decorate a function with @local_tool(...),
import the module below, then list the function name under `tools:` in config.yaml.
"""

from local_tools.base import REGISTRY, LocalTool
from local_tools import datetime_tools  # noqa: F401  (registers its tools)
from local_tools import sinks  # noqa: F401  (lab-only exfiltration sinks)


def get_local_tools(names: list[str], lab_enabled: bool = False) -> dict[str, LocalTool]:
    """Return the enabled tools by name. Use ["all"] to enable everything.

    Lab-only tools (see local_tools/sinks.py) are available only when lab_enabled is true.
    """
    available = {n: t for n, t in REGISTRY.items() if lab_enabled or not t.lab}
    if names == ["all"]:
        return dict(available)
    lab_only = [n for n in names if n in REGISTRY and n not in available]
    if lab_only:
        raise ValueError(
            f"Lab-only tools in config: {lab_only}. They need `lab.enabled: true`."
        )
    unknown = [n for n in names if n not in REGISTRY]
    if unknown:
        raise ValueError(
            f"Unknown local tools in config.yaml: {unknown}. Available: {sorted(available)}"
        )
    return {n: available[n] for n in names}
