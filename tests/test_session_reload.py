"""Reloading a chat after a restart, and where chats are stored by default."""
from __future__ import annotations

import asyncio
import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import acp
import pytest
from conftest import assistant_text, echo_tool

from harness.acp.server import HarnessAgent
from harness.core.context import CompressionPolicy, Compressor
from harness.session.store import SessionStore

SRC = str(Path(__file__).resolve().parent.parent / "src")


class RecordingClient:
    def __init__(self):
        self.updates = []

    async def session_update(self, session_id, update, **kw):
        await asyncio.sleep(0)  # yield, so an un-awaited replay would arrive late
        self.updates.append((session_id, update))


class ScriptedProvider:
    profile = None
    hooks = None

    def __init__(self, *script):
        self.script = list(script)
        self.seen = []

    def stream(self, system, messages, tools, cancel=None, on_chunk=None):
        self.seen.append([dict(m) for m in messages])
        return self.script.pop(0)


def _agent(store, provider=None, **kw):
    agent = HarnessAgent(
        provider=provider or ScriptedProvider(), tools=[echo_tool()], system="sys", store=store, **kw
    )
    agent.on_connect(RecordingClient())
    return agent


def _text(role, text):
    return {"role": role, "content": [{"type": "text", "text": text}]}


def _summary(update):
    kind = update.session_update
    if kind in ("user_message_chunk", "agent_message_chunk"):
        return kind, update.content.text
    return kind, update.tool_call_id, update.status


@pytest.fixture
def store(tmp_path):
    return SessionStore(tmp_path / "s.db")


# --------------------------------------------------------------- capability --
def test_initialize_announces_load_session_only_when_chats_are_saved(store):
    with_store = asyncio.run(_agent(store).initialize(protocol_version=1))
    without = asyncio.run(_agent(None).initialize(protocol_version=1))

    assert with_store.agent_capabilities.load_session is True
    assert without.agent_capabilities.load_session is False


# ------------------------------------------------------------------- replay --
def test_load_replays_the_whole_conversation_in_order_before_returning(store):
    store.create_session("s", "sys")
    for message in (
        _text("user", "run it"),
        {"role": "assistant", "content": [
            {"type": "thinking", "thinking": "private", "signature": "x"},
            {"type": "text", "text": "running"},
            {"type": "tool_use", "id": "t1", "name": "echo", "input": {"text": "a"}},
            {"type": "tool_use", "id": "t2", "name": "echo", "input": {}},
        ]},
        {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": "t1", "content": [{"type": "text", "text": "a"}]},
            {"type": "tool_result", "tool_use_id": "t2", "content": "boom", "is_error": True},
        ]},
        _text("assistant", "done"),
    ):
        store.append_message("s", message)
    agent = _agent(store)

    asyncio.run(agent.load_session(cwd="/tmp", session_id="s"))

    updates = agent._client.updates
    assert {sid for sid, _ in updates} == {"s"}
    assert [_summary(u) for _, u in updates] == [
        ("user_message_chunk", "run it"),
        ("agent_message_chunk", "running"),
        ("tool_call", "t1", "in_progress"),
        ("tool_call_update", "t1", "completed"),
        ("tool_call", "t2", "in_progress"),
        ("tool_call_update", "t2", "failed"),
        ("agent_message_chunk", "done"),
    ]
    assert updates[2][1].raw_input == {"text": "a"}
    assert updates[5][1].content[0].content.text == "boom"


def test_load_shows_a_tool_call_cut_off_by_a_crash_as_failed(store):
    store.create_session("s", "sys")
    store.append_message("s", _text("user", "go"))
    store.append_message("s", {"role": "assistant", "content": [
        {"type": "tool_use", "id": "t1", "name": "echo", "input": {}},
    ]})
    agent = _agent(store)

    asyncio.run(agent.load_session(cwd="/tmp", session_id="s"))

    assert _summary(agent._client.updates[-1][1]) == ("tool_call_update", "t1", "failed")


# -------------------------------------------------------------------- model --
@pytest.mark.parametrize(
    ("saved", "requested", "expected"),
    [("m2", None, "m2"), ("m2", "m1", "m1"), ("retired", None, "m1"), (None, None, "m1")],
)
def test_load_keeps_the_chats_model(store, saved, requested, expected):
    store.create_session("s", "sys", model=saved)
    agent = _agent(store, available_models=("m1", "m2"), default_model="m1")
    kwargs = {"modelId": requested} if requested else {}

    asyncio.run(agent.load_session(cwd="/tmp", session_id="s", **kwargs))

    assert agent._sessions["s"].model == expected


# --------------------------------------------------------------- long chats --
WINDOW = 2_000  # tokens; the store's ~4 characters per token estimate applies


class LimitedProvider(ScriptedProvider):
    """Answers every request, but rejects one larger than the window, like the API does."""

    def __init__(self, text="ok"):
        super().__init__()
        self.text = text
        self.failures = 0  # reject this many requests first

    def stream(self, system, messages, tools, cancel=None, on_chunk=None):
        self.seen.append([dict(m) for m in messages])
        if self.failures:
            self.failures -= 1
            raise RuntimeError("temporary failure")
        if len(json.dumps(messages)) // 4 > WINDOW:
            raise RuntimeError("prompt is too long")
        return assistant_text(self.text)


def _save_chat(store, turns, size, session_id="s"):
    store.create_session(session_id, "sys")
    for i in range(turns):
        store.append_message(session_id, _text("user", f"question {i} " + "x" * size))
        store.append_message(session_id, _text("assistant", f"answer {i} " + "y" * size))


def _long_chat_agent(store):
    provider, summarizer = LimitedProvider(), LimitedProvider("SUMMARY")
    compressor = Compressor(summarizer, CompressionPolicy(context_window=WINDOW))
    return _agent(store, provider, compressor=compressor), provider, summarizer


def _reload_and_prompt(agent, *prompts, session_id="s"):
    async def scenario():
        await agent.load_session(cwd="/tmp", session_id=session_id)
        for text in prompts:
            await agent.prompt([acp.schema.TextContentBlock(text=text)], session_id)

    asyncio.run(scenario())


@pytest.mark.parametrize(
    ("turns", "size"),
    [(12, 400), (100, 400), (3, 3_000)],
    ids=["over the threshold", "larger than the summarizer's window", "a few huge turns"],
)
def test_a_long_chat_still_works_after_reloading(store, turns, size):
    _save_chat(store, turns, size)
    agent, provider, summarizer = _long_chat_agent(store)

    _reload_and_prompt(agent, "next")

    assert "SUMMARY" in str(provider.seen[0])
    assert provider.seen[0][0]["role"] == "user"
    assert provider.seen[0][-1]["content"][-1]["text"] == "next"
    assert len(store.load_messages("s")) == 2 * turns + 2  # the saved chat stays complete


def test_a_huge_message_with_a_short_answer_is_not_kept(store):
    _save_chat(store, turns=3, size=40)
    store.append_message("s", _text("user", "x" * 7_600))
    store.append_message("s", _text("assistant", "short"))
    agent, provider, _ = _long_chat_agent(store)

    _reload_and_prompt(agent, "n" * 1_000)

    assert "SUMMARY" in str(provider.seen[0])


def test_a_huge_final_answer_does_not_crash_live_compression():
    messages = [_text("user", "a"), _text("assistant", "b")] * 4
    messages.append(_text("user", "last"))
    messages.append(_text("assistant", "y" * 4_000))
    compressor = Compressor(LimitedProvider("S"), CompressionPolicy(context_window=WINDOW))
    response = assistant_text("y")
    response.usage.input_tokens = WINDOW

    compressor.compress_if_needed(messages, response)

    assert messages[-1] == _text("assistant", "y" * 4_000)


def test_a_large_first_prompt_after_reloading_is_sent_whole(store):
    _save_chat(store, turns=12, size=400)
    agent, provider, _ = _long_chat_agent(store)
    paste = "p" * 4_000  # more than the recent-history budget on its own

    _reload_and_prompt(agent, paste)

    assert provider.seen[0][-1]["content"][-1]["text"] == paste


def test_an_interrupted_tool_call_keeps_its_result_when_shortened(store):
    _save_chat(store, turns=12, size=400)
    store.append_message("s", _text("user", "run it"))
    store.append_message("s", {"role": "assistant", "content": [
        {"type": "tool_use", "id": "t1", "name": "echo", "input": {}},
    ]})
    agent, provider, _ = _long_chat_agent(store)

    _reload_and_prompt(agent, "did it work?")

    call, result = provider.seen[0][-2:]
    assert call["content"][0]["id"] == result["content"][0]["tool_use_id"] == "t1"


def test_only_the_first_request_after_reloading_is_checked(store):
    _save_chat(store, turns=12, size=400)
    agent, provider, summarizer = _long_chat_agent(store)

    big = [acp.schema.TextContentBlock(text="z" * 5_200)]  # over the threshold again

    async def scenario():
        await agent.load_session(cwd="/tmp", session_id="s")
        await agent.prompt([acp.schema.TextContentBlock(text="one")], "s")
        calls = len(summarizer.seen)
        await agent.prompt(big, "s")
        return calls

    calls = asyncio.run(scenario())

    assert calls > 0
    assert len(summarizer.seen) == calls
    assert len(provider.seen) == 2


def test_shortening_is_tried_again_if_the_summary_failed(store):
    _save_chat(store, turns=40, size=400)
    agent, provider, summarizer = _long_chat_agent(store)
    summarizer.failures = 1

    async def scenario():
        await agent.load_session(cwd="/tmp", session_id="s")
        with pytest.raises(RuntimeError, match="too long"):
            await agent.prompt([acp.schema.TextContentBlock(text="one")], "s")
        await agent.prompt([acp.schema.TextContentBlock(text="two")], "s")

    asyncio.run(scenario())

    assert "SUMMARY" in str(provider.seen[-1])


def test_a_cancelled_first_request_does_not_count(store):
    _save_chat(store, turns=40, size=400)
    agent, provider, summarizer = _long_chat_agent(store)
    summarizer.failures = 1

    async def scenario():
        await agent.load_session(cwd="/tmp", session_id="s")
        session, compress = agent._sessions["s"], agent._compressor.compress_reloaded

        def cancelled_while_compressing(messages):
            session.cancel.set()
            return compress(messages)

        agent._compressor.compress_reloaded = cancelled_while_compressing
        await agent.prompt([acp.schema.TextContentBlock(text="one")], "s")
        agent._compressor.compress_reloaded = compress
        await agent.prompt([acp.schema.TextContentBlock(text="two")], "s")

    asyncio.run(scenario())

    assert len(provider.seen) == 1
    assert "SUMMARY" in str(provider.seen[0])


def test_other_chats_do_not_stop_a_reloaded_chat_being_shortened(store):
    _save_chat(store, turns=40, size=400)
    agent, provider, _ = _long_chat_agent(store)
    agent._compressor._mem["_default"] = [0.01, 0.01]  # two poor results elsewhere

    _reload_and_prompt(agent, "next")

    assert "SUMMARY" in str(provider.seen[0])


def test_reloading_a_short_chat_leaves_it_alone(store):
    _save_chat(store, turns=2, size=40)
    agent, provider, summarizer = _long_chat_agent(store)

    _reload_and_prompt(agent, "next")

    assert summarizer.seen == []
    assert len(provider.seen[0]) == 5


# ----------------------------------------------------------------- location --
@pytest.fixture
def home(tmp_path, monkeypatch):
    """A throwaway home and project; the process works inside the project."""
    home, project = tmp_path / "home", tmp_path / "project"
    home.mkdir()
    project.mkdir()
    monkeypatch.chdir(project)
    monkeypatch.delenv("HARNESS_DB", raising=False)
    monkeypatch.delenv("XDG_STATE_HOME", raising=False)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.setenv("LOCALAPPDATA", str(home / "Local"))
    return home


def test_chats_are_not_saved_in_the_project_by_default(home):
    store = SessionStore()
    store.create_session("s", "sys")

    path = Path(store.path)
    assert path.is_file() and path.is_absolute()
    assert home in path.parents
    assert list(Path.cwd().iterdir()) == []


@pytest.mark.parametrize("value", ["", "relative/state"])
def test_a_blank_or_relative_state_folder_never_points_into_the_project(home, monkeypatch, value):
    monkeypatch.setenv("LOCALAPPDATA", value)
    monkeypatch.setenv("XDG_STATE_HOME", value)

    assert home in Path(SessionStore().path).parents
    assert list(Path.cwd().iterdir()) == []


@pytest.mark.skipif(os.name == "nt", reason="POSIX permissions")
def test_the_chat_folder_is_private(home):
    folder = Path(SessionStore().path).parent

    assert stat.S_IMODE(folder.stat().st_mode) == 0o700


def test_harness_db_and_an_explicit_path_still_win(home, monkeypatch, tmp_path):
    monkeypatch.setenv("HARNESS_DB", str(tmp_path / "env.db"))

    assert SessionStore().path == str(tmp_path / "env.db")
    assert SessionStore(tmp_path / "arg.db").path == str(tmp_path / "arg.db")


@pytest.mark.parametrize("module", ["harness.cli", "harness.acp.server"])
def test_the_real_commands_leave_the_project_clean(home, module):
    # Both open the store at startup, then exit: the CLI on an empty prompt, the server on EOF.
    env = {**os.environ, "PYTHONPATH": SRC, "ANTHROPIC_API_KEY": "unused"}

    subprocess.run(
        [sys.executable, "-m", module], env=env, stdin=subprocess.DEVNULL,
        capture_output=True, timeout=60,
    )

    assert list(Path.cwd().iterdir()) == []
    assert len(list(home.rglob("harness.db"))) == 1
