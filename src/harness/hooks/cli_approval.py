"""CLI approval hook — TTY prompt for gated tools.

Mirrors `AcpApprovalHook`'s allow-always shape, but for an in-process terminal:
prompt `y / n / a` per gated call; `a` (always) grants the tool for the rest of
the session. Safe-by-default — when there's no TTY (piped/non-interactive) a gated
tool is auto-DENIED unless `--yes` was passed.
"""

from __future__ import annotations

import unicodedata
from typing import Callable

from harness.core.types import Deny, ToolCall

AskFn = Callable[[str], str]


class CliApprovalHook:
    def __init__(
        self,
        gated: set[str],
        *,
        assume_yes: bool = False,
        interactive: bool = True,
        ask: AskFn = input,
    ) -> None:
        self._gated = set(gated)
        self._assume_yes = assume_yes
        self._interactive = interactive
        self._ask = ask
        self._session_allowed: set[str] = set()

    def before_tool(self, call: ToolCall) -> ToolCall | Deny:
        if call.name not in self._gated or call.name in self._session_allowed:
            return call
        if self._assume_yes:
            return call
        if not self._interactive:
            return Deny(f"'{call.name}' denied (non-interactive; pass --yes to allow)")

        summary = _summarize(call)
        try:
            answer = self._ask(f"Run {summary}\nAllow? [y/N/a] ").strip().lower()
        except EOFError:
            return Deny(f"'{call.name}' denied (no input)")

        if answer in ("a", "always"):
            self._session_allowed.add(call.name)
            return call
        if answer in ("y", "yes"):
            return call
        return Deny(f"'{call.name}' denied by user")


def _summarize(call: ToolCall) -> str:
    """Every argument, in full. What the user approves must be what runs, so nothing is
    cut off, and control characters are escaped so they cannot redraw the prompt."""
    lines = [_visible(call.name)]
    for key, value in call.arguments.items():
        text = value if isinstance(value, str) else repr(value)
        first, *rest = text.split("\n")
        lines.append(f"  {_visible(key)}: {_visible(first)}")
        lines.extend(f"    | {_visible(line)}" for line in rest)
    return "\n".join(lines)


def _visible(text: str) -> str:
    return "".join(c if c.isprintable() or c == "\t" else repr(c)[1:-1] for c in text)


def strip_controls(text: str) -> str:
    """Escape terminal control characters in model text, keeping newlines and tabs."""
    return "".join(
        repr(c)[1:-1] if unicodedata.category(c) == "Cc" and c not in "\n\t" else c
        for c in text.replace("\r\n", "\n")
    )


def from_tools(tools, *, assume_yes: bool = False, interactive: bool = True, ask: AskFn = input):
    gated = {t.name for t in tools if t.requires_approval}
    return CliApprovalHook(gated, assume_yes=assume_yes, interactive=interactive, ask=ask)
