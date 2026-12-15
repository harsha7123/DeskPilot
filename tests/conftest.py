"""Shared fixtures. Every test runs offline: a fake Anthropic API, no real clicks or typing."""
import json

import httpx2 as httpx
import pytest

from deskpilot import agent as A
from deskpilot import history


@pytest.fixture(autouse=True)
def _private_history(tmp_path, monkeypatch):
    """Never touch the user's real history file."""
    monkeypatch.setattr(history, "FILE", str(tmp_path / "history.jsonl"))
    from deskpilot import crashlog, keys
    monkeypatch.setattr(crashlog, "FILE", str(tmp_path / "deskpilot.log"))
    monkeypatch.setattr(keys, "FILE", str(tmp_path / "key.dat"))


class FakeUI:
    """Records every UI call instead of drawing."""

    def __init__(self, confirm=False):
        self.calls, self._confirm = [], confirm

    def __getattr__(self, name):
        return lambda *a, **k: self.calls.append((name,) + a)

    def confirm(self, text, seconds):
        self.calls.append(("confirm", text))
        return self._confirm

    def names(self):
        return [c[0] for c in self.calls]


class FakeGuard:
    acting_until = 0.0

    def arm(self): pass
    def disarm(self): pass


def sse(events):
    return "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events)


def turn(blocks, stop="tool_use"):
    """One streamed assistant turn made of text and tool_use blocks."""
    ev = [{"type": "message_start", "message": {
        "id": "msg_1", "type": "message", "role": "assistant", "model": A.MODEL, "content": [],
        "stop_reason": None, "stop_sequence": None,
        "usage": {"input_tokens": 1200, "output_tokens": 0, "cache_read_input_tokens": 900,
                  "cache_creation_input_tokens": 0}}}]
    for i, b in enumerate(blocks):
        if b["type"] == "text":
            ev += [{"type": "content_block_start", "index": i, "content_block": {"type": "text", "text": ""}},
                   {"type": "content_block_delta", "index": i, "delta": {"type": "text_delta", "text": b["text"]}}]
        else:
            start = {"type": "tool_use", "id": b["id"], "name": b["name"], "input": {}}
            if b.get("toolset_name"):
                start["toolset_name"] = b["toolset_name"]
            ev += [{"type": "content_block_start", "index": i, "content_block": start},
                   {"type": "content_block_delta", "index": i,
                    "delta": {"type": "input_json_delta", "partial_json": json.dumps(b["input"])}}]
        ev.append({"type": "content_block_stop", "index": i})
    ev += [{"type": "message_delta", "delta": {"stop_reason": stop, "stop_sequence": None},
            "usage": {"output_tokens": 50}}, {"type": "message_stop"}]
    return sse(ev)


def text(t):
    return {"type": "text", "text": t}


def tool(id_, name, input_=None, computer=False):
    b = {"type": "tool_use", "id": id_, "name": name, "input": input_ or {}}
    if computer:
        b["toolset_name"] = "computer"
    return b


class FakeAPI:
    """Serves scripted turns and records each request body."""

    def __init__(self, turns):
        self.turns, self.requests = turns, []

    def handler(self, req):
        body = json.loads(req.content)
        self.requests.append(body)
        if not body.get("stream"):          # the cache pre-warm (max_tokens=0)
            return httpx.Response(200, json={
                "id": "w", "type": "message", "role": "assistant", "model": A.MODEL, "content": [],
                "stop_reason": "max_tokens", "stop_sequence": None,
                "usage": {"input_tokens": 10, "output_tokens": 0, "cache_creation_input_tokens": 4000,
                          "cache_read_input_tokens": 0}})
        streamed = [r for r in self.requests if r.get("stream")]
        return httpx.Response(200, headers={"content-type": "text/event-stream"},
                              text=self.turns[min(len(streamed) - 1, len(self.turns) - 1)])

    def client(self):
        import anthropic
        return anthropic.Anthropic(api_key="sk-offline",
                                   http_client=httpx.Client(transport=httpx.MockTransport(self.handler)))


@pytest.fixture(scope="session")
def screen():
    from deskpilot.screen import Screen
    return Screen()


@pytest.fixture
def make_agent(screen):
    def make(turns, tier="Fast", ui=None):
        api = FakeAPI(turns)
        ui = ui or FakeUI()
        ag = A.Agent(ui, FakeGuard(), screen, tier=tier)
        ag.speaker.enabled = False          # tests stay silent
        ag.client = api.client()
        return ag, api, ui
    return make
