"""Mapping harness types → ACP `session_update` payloads and tool kinds.

Thin, dependency-isolating layer over the `agent-client-protocol` SDK schema types, so
the rest of the harness never imports `acp` directly and the pinned method/shape
knowledge lives in one place. (Verified against agent-client-protocol 1.x.)
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from typing import Any

from acp import schema

from harness.core.types import TextContent, ToolCall, ToolResult, error_result

# Map our tool `tags` onto ACP ToolKind. Default: "other".
_TAG_TO_KIND = {
    "read": "read",
    "edit": "edit",
    "search": "search",
    "execute": "execute",
    "think": "think",
    "fetch": "fetch",
}

# Our internal stop_reason -> ACP PromptResponse stop_reason.
# ACP allows: end_turn, max_tokens, max_turn_requests, refusal, cancelled.
_STOP_MAP = {
    "end_turn": "end_turn",
    "tool_use": "end_turn",  # internal-only; by the time we answer, the turn ended
    "max_tokens": "max_tokens",
    "stop_sequence": "end_turn",
    "pause_turn": "end_turn",  # server-tool pause; no server tools in MVP
    "refusal": "refusal",  # safety decline — surface it to the editor
    "cancelled": "cancelled",
    "error": "refusal",
}


def tool_kind(tags: tuple[str, ...]) -> str:
    for t in tags:
        if t in _TAG_TO_KIND:
            return _TAG_TO_KIND[t]
    return "other"


def map_stop_reason(internal: str) -> str:
    return _STOP_MAP.get(internal, "end_turn")


def message_chunk(text: str) -> Any:
    """An AgentMessageChunk update for streamed assistant text."""
    return schema.AgentMessageChunk(content=schema.TextContentBlock(text=text))


def thought_chunk(text: str) -> Any:
    return schema.AgentThoughtChunk(content=schema.TextContentBlock(text=text))


# ToolCallStatus / ToolKind / PermissionOptionKind are Literal string aliases in
# the SDK (not enums) — pass the string values directly.
def tool_call_start(call: ToolCall, kind: str) -> Any:
    """A ToolCallStart update (status=in_progress) when a tool begins."""
    return schema.ToolCallStart(
        tool_call_id=call.id,
        title=call.name,
        kind=kind,
        status="in_progress",
        raw_input=call.arguments,
    )


def tool_call_done(call: ToolCall, result: ToolResult) -> Any:
    """A ToolCallProgress update marking completion or failure."""
    status = "failed" if result.is_error else "completed"
    text = " ".join(
        getattr(b, "text", "") for b in result.content if getattr(b, "type", None) == "text"
    )
    return schema.ToolCallProgress(
        tool_call_id=call.id,
        status=status,
        content=(
            [schema.ContentToolCallContent(content=schema.TextContentBlock(text=text))]
            if text
            else None
        ),
    )


def _content_blocks(content: Any) -> list[dict[str, Any]]:
    """Saved content as a list of block dicts (the API also allows a bare string)."""
    if isinstance(content, str):
        return [{"type": "text", "text": content}]
    return [b for b in content or [] if isinstance(b, dict)]


def _saved_result(call_id: str, block: dict[str, Any] | None) -> ToolResult:
    if block is None:  # the process died before the tool finished
        return error_result(call_id, "interrupted")
    texts = [b["text"] for b in _content_blocks(block.get("content")) if b.get("type") == "text"]
    return ToolResult([TextContent(t) for t in texts], is_error=bool(block.get("is_error")))


def replay(
    messages: list[dict[str, Any]], tags_by_name: Mapping[str, tuple[str, ...]]
) -> Iterator[Any]:
    """The updates that show a saved conversation again, in order (`session/load`).

    Mirrors what a live turn sends, so thinking is left out."""
    results = {
        b.get("tool_use_id"): b
        for m in messages
        for b in _content_blocks(m.get("content"))
        if b.get("type") == "tool_result"
    }
    for message in messages:
        for block in _content_blocks(message.get("content")):
            if block.get("type") == "text" and block.get("text"):
                if message.get("role") == "user":
                    text = schema.TextContentBlock(text=block["text"])
                    yield schema.UserMessageChunk(content=text)
                else:
                    yield message_chunk(block["text"])
            elif block.get("type") == "tool_use":
                call = ToolCall(block["id"], block["name"], block.get("input") or {})
                yield tool_call_start(call, tool_kind(tags_by_name.get(call.name, ())))
                yield tool_call_done(call, _saved_result(call.id, results.get(call.id)))


def permission_options() -> list[Any]:
    """The standard allow/deny options offered for a gated tool call."""
    return [
        schema.PermissionOption(kind="allow_once", name="Allow once", option_id="allow_once"),
        schema.PermissionOption(
            kind="allow_always", name="Allow for session", option_id="allow_always"
        ),
        schema.PermissionOption(kind="reject_once", name="Deny", option_id="reject_once"),
    ]


def permission_tool_call(call: ToolCall, kind: str) -> Any:
    """The ToolCallUpdate passed to client.request_permission."""
    return schema.ToolCallUpdate(
        tool_call_id=call.id,
        title=call.name,
        kind=kind,
        raw_input=call.arguments,
    )


def is_allow_outcome(outcome: Any) -> bool:
    """True if a RequestPermissionResponse.outcome is an allow (vs deny)."""
    # "Deny" is also a *selected* option, so the outcome type alone says nothing:
    # only the two allow ids approve.
    return isinstance(outcome, schema.AllowedOutcome) and outcome.option_id in (
        "allow_once",
        "allow_always",
    )
