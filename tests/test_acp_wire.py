"""`harness-acp` as a client sees it: a real process speaking ACP over its pipes.

Uses the scripted offline providers (`HARNESS_PROVIDER=fake`), so no key or network."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

SRC = str(Path(__file__).resolve().parent.parent / "src")


class Server:
    def __init__(self, cwd: Path, provider: str) -> None:
        self.cwd = str(cwd)
        env = {**os.environ, "PYTHONPATH": SRC, "HARNESS_PROVIDER": provider}
        self.process = subprocess.Popen(
            [sys.executable, "-m", "harness.acp.server"], cwd=cwd, env=env, text=True,
            encoding="utf-8", stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        self.watchdog = threading.Timer(30, self.process.kill)  # a hang fails, not stalls
        self.watchdog.start()
        self.last_id = 0

    def send(self, method: str, params: dict, *, notify: bool = False) -> int:
        message = {"jsonrpc": "2.0", "method": method, "params": params}
        if not notify:
            self.last_id += 1
            message["id"] = self.last_id
        self.process.stdin.write(json.dumps(message) + "\n")
        self.process.stdin.flush()
        return self.last_id

    def receive(self, request_id: int) -> tuple[dict, list[dict]]:
        """The response to `request_id`, and the session updates that came before it."""
        updates = []
        while line := self.process.stdout.readline():
            message = json.loads(line)
            if message.get("id") == request_id and "method" not in message:
                return message, updates
            updates.append(message["params"]["update"])
        raise AssertionError("the server closed its output without answering")

    def request(self, method: str, params: dict) -> tuple[dict, list[dict]]:
        return self.receive(self.send(method, params))

    def new_session(self, model: str) -> dict:
        self.request("initialize", {"protocolVersion": 1})
        params = {"cwd": self.cwd, "mcpServers": [], "_meta": {"modelId": model}}
        return self.request("session/new", params)[0]

    def close(self) -> None:
        self.watchdog.cancel()
        if self.process.poll() is None:
            self.process.kill()
        self.process.communicate()


@pytest.fixture
def serve(tmp_path):
    servers = []

    def start(provider: str = "fake") -> Server:
        servers.append(Server(tmp_path, provider))
        return servers[-1]

    yield start
    for server in servers:
        server.close()


def _prompt(session_id: str) -> dict:
    return {"sessionId": session_id, "prompt": [{"type": "text", "text": "go"}]}


def test_a_turn_with_a_tool_call_streams_and_completes(serve):
    server = serve()
    session_id = server.new_session("fake")["result"]["sessionId"]

    response, updates = server.request("session/prompt", _prompt(session_id))

    assert response["result"]["stopReason"] == "end_turn"
    text = "".join(
        u["content"]["text"] for u in updates if u["sessionUpdate"] == "agent_message_chunk"
    )
    assert "pong" in text
    statuses = [u["status"] for u in updates if u["sessionUpdate"].startswith("tool_call")]
    assert statuses == ["in_progress", "completed"]


def test_an_unsupported_model_is_refused(serve):
    response = serve().new_session("not-a-model")

    assert "error" in response


def test_cancel_stops_a_running_turn(serve):
    server = serve("fake-cancel")  # this provider waits until it is cancelled
    session_id = server.new_session("fake")["result"]["sessionId"]

    request_id = server.send("session/prompt", _prompt(session_id))
    time.sleep(0.5)
    server.send("session/cancel", {"sessionId": session_id}, notify=True)
    response, _ = server.receive(request_id)

    assert response["result"]["stopReason"] == "cancelled"
