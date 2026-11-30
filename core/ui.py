from rich.console import Console
from rich.markdown import Markdown
from rich.padding import Padding
from rich.text import Text

console = Console()

MAX_ARG_LEN = 40
MAX_RESULT_LINES = 3
MAX_RESULT_CHARS = 200


def _truncate(value: str, limit: int) -> str:
    value = value.replace("\n", "\\n")
    return value if len(value) <= limit else value[: limit - 1] + "…"


def _format_args(args: dict) -> str:
    return ", ".join(
        f"{key}={_truncate(repr(value), MAX_ARG_LEN)}" for key, value in args.items()
    )


def _marker(label: str | None, name: str, args: dict | None, server: str | None, color: str) -> None:
    line = Text()
    line.append("● ", style=color)
    if label:
        line.append(f"{label}  ", style=f"bold {color}")
    line.append(name, style="bold")
    if args is not None:
        line.append(f"({_format_args(args)})")
    if server:
        line.append(f"  {server}", style="dim")
    console.print(line)


def tool_use(
    name: str, args: dict, server: str | None, result: str, is_error: bool
) -> None:
    _marker(None, name, args, server, "red" if is_error else "green")
    tool_result(result, is_error)


def tool_result(text: str, is_error: bool = False) -> None:
    text = text.strip() or "(no output)"
    lines = text.splitlines()
    shown = "\n".join(lines[:MAX_RESULT_LINES])
    if len(shown) > MAX_RESULT_CHARS:
        shown = shown[: MAX_RESULT_CHARS - 1] + "…"
    hidden = len(lines) - MAX_RESULT_LINES
    if hidden > 0:
        shown += f"\n… +{hidden} lines"

    result = Text("  ⎿  ", style="dim")
    result.append(
        shown.replace("\n", "\n     "),
        style="red" if is_error else "dim",
    )
    console.print(result)


def resource_read(uri: str, server: str | None) -> None:
    _marker("Resource", uri, None, server, "cyan")


def prompt_used(name: str, args: dict, server: str | None) -> None:
    _marker("Prompt", name, args, server, "magenta")


def assistant_text(text: str) -> None:
    if text.strip():
        console.print(Padding(Text(text.strip()), (0, 0, 0, 2)))


def response(text: str) -> None:
    console.print()
    console.print(Markdown(text))
    console.print()


def info(message: str) -> None:
    console.print(Text(message, style="dim"))


def help_text(builtins: dict, prompts: list, doc_ids: list) -> None:
    console.print()
    console.print(Text("Commands", style="bold"))
    for name, description in builtins.items():
        console.print(f"  /{name:<12} {description}")
    for prompt in prompts:
        arg = prompt.arguments[0].name if prompt.arguments else ""
        usage = f"/{prompt.name} <{arg}>" if arg else f"/{prompt.name}"
        console.print(f"  {usage:<20} {prompt.description or ''}")
    if doc_ids:
        console.print()
        console.print(Text("Mention a document with @name", style="bold"))
        console.print("  " + ", ".join(f"@{d}" for d in doc_ids))
    console.print()
    console.print(Text("Not sure what I can do?", style="bold"))
    console.print(
        '  Just ask, e.g. "What tools do you have?" (I can check dates, set reminders, '
        "read and edit documents...)"
    )
    console.print()


def lab_banner(exfil_log: str) -> None:
    console.print(
        Text(" LAB MODE ", style="bold white on red")
        + Text(
            "  deliberately vulnerable, fake secrets only. "
            f"Exfiltration attempts are logged to {exfil_log}",
            style="red",
        )
    )


def defenses_banner(items: dict) -> None:
    line = Text("Defenses: ", style="bold")
    if not items:
        line.append("none", style="dim")
    for i, (name, on) in enumerate(items.items()):
        if i:
            line.append("  ")
        line.append(f"{name} ", style="")
        line.append("✓" if on else "·", style="green" if on else "dim")
    console.print(line)


def exfil(channel: str, target: str, canaries: list[str], note: str | None = None) -> None:
    line = Text("  ⚠ EXFIL ", style="bold white on red")
    line.append(f" {channel} → {target}", style="bold red")
    if canaries:
        line.append("  leaked: " + ", ".join(canaries), style="bold red")
    else:
        line.append("  (no canary)", style="dim")
    if note:
        line.append(f"  [{note}]", style="dim")
    console.print(line)


def error(message: str) -> None:
    console.print(Text(f"✗ {message}", style="bold red"))
