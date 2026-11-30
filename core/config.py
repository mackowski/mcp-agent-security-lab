import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent.parent / "config.yaml"


@dataclass
class ThinkingSettings:
    enabled: bool = False
    budget_tokens: int = 1024


@dataclass
class LabSettings:
    """Security lab switches (see security/README.md). Off by default."""

    enabled: bool = False  # canary docs, exfiltration sinks, fs server


@dataclass
class Settings:
    """Developer-side configuration. End users cannot change it from the chat."""

    model: str = ""
    system_prompt: str | None = None
    temperature: float = 1.0
    max_tokens: int = 8000
    thinking: ThinkingSettings = field(default_factory=ThinkingSettings)
    servers: list[str] = field(default_factory=lambda: ["docs"])  # MCP servers
    tools: list[str] = field(default_factory=list)  # local tool calls
    lab: LabSettings = field(default_factory=LabSettings)


def load_settings(path: str | os.PathLike | None = None) -> Settings:
    """Load settings from YAML. Path: argument > CONFIG env var > config.yaml.

    CLAUDE_MODEL from the environment overrides `model` from the file.
    """
    config_path = Path(path or os.getenv("CONFIG") or DEFAULT_CONFIG_PATH)

    data: dict = {}
    if config_path.exists():
        data = yaml.safe_load(config_path.read_text()) or {}
    elif path or os.getenv("CONFIG"):
        raise FileNotFoundError(f"Config file not found: {config_path}")

    thinking = ThinkingSettings(**(data.get("thinking") or {}))
    settings = Settings(
        model=data.get("model") or "",
        system_prompt=data.get("system_prompt") or None,
        temperature=float(data.get("temperature", 1.0)),
        max_tokens=int(data.get("max_tokens", 8000)),
        thinking=thinking,
        servers=list(data.get("servers") or ["docs"]),
        tools=list(data.get("tools") or []),
        lab=LabSettings(**(data.get("lab") or {})),
    )

    settings.model = os.getenv("CLAUDE_MODEL") or settings.model

    if settings.thinking.enabled and settings.max_tokens <= settings.thinking.budget_tokens:
        raise ValueError("max_tokens must be greater than thinking.budget_tokens")

    return settings
