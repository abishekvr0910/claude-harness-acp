"""Shared helpers for the built-in tools."""

from __future__ import annotations

from pathlib import Path

from harness.core.types import TextContent, ToolResult


def resolve_path(path: str, workspace: str | None) -> Path:
    """Resolve a tool's path argument against the session workspace, if there is one.
    Absolute paths pass through unchanged."""
    return Path(workspace) / path if workspace else Path(path)


def text_result(text: str, *, is_error: bool = False, terminate: bool = False) -> ToolResult:
    return ToolResult(content=[TextContent(text)], is_error=is_error, terminate=terminate)


def err(message: str) -> ToolResult:
    return text_result(message, is_error=True)
