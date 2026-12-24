"""Built-in tools. `default_tools()` returns the standard 5-tool MVP set."""

from dataclasses import replace

from harness.core.types import Tool
from harness.tools.bash import bash
from harness.tools.edit import edit
from harness.tools.glob import glob
from harness.tools.grep import grep
from harness.tools.read import read


def default_tools() -> list[Tool]:
    return [read, edit, bash, glob, grep]


_WORKSPACE_HANDLERS = frozenset(t.handler for t in default_tools())


def bind_workspace(tools: list[Tool], workspace: str | None) -> list[Tool]:
    """Copies of the built-in tools that resolve paths and run commands in `workspace`.

    Only handlers change, so the declarations the model sees (and the prompt cache)
    stay the same. A `workspace` argument supplied by the model is overwritten."""
    if not workspace:
        return tools
    return [
        replace(t, handler=_bound(t.handler, workspace)) if t.handler in _WORKSPACE_HANDLERS else t
        for t in tools
    ]


def _bound(handler, workspace: str):
    def run(cancel=None, **kwargs):
        kwargs["workspace"] = workspace
        return handler(cancel=cancel, **kwargs)

    return run


__all__ = ["bash", "bind_workspace", "default_tools", "edit", "glob", "grep", "read"]
