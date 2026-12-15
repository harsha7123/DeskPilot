"""Riding out network and API trouble, crash logging, interrupted tasks, single instance."""
import json
import os
import threading
import uuid

import httpx2 as httpx
import pytest

FAKE_KEY = "sk-ant-" + "api03-" + "abcdefghijklmnop"   # made up; split so secret scanners don't flag it

from conftest import FakeAPI, FakeGuard, FakeUI, sse, text, tool, turn
from deskpilot import agent as A, crashlog, history


class FlakyAPI(FakeAPI):
    """Fails the first requests in the given ways, then serves the scripted turns."""

    def __init__(self, turns, failures):
        super().__init__(turns)
        self.failures = list(failures)

    def handler(self, req):
        if json.loads(req.content).get("stream") and self.failures:
            self.requests.append(json.loads(req.content))
            f = self.failures.pop(0)
            if f == "offline":
                raise httpx.ConnectError("no route to host", request=req)
            if isinstance(f, int):
                return httpx.Response(f, json={"type": "error", "error": {
                    "type": "overloaded_error" if f == 529 else "api_error", "message": "busy"}})
            return httpx.Response(200, headers={"content-type": "text/event-stream"}, text=f)
        return super().handler(req)

    def client(self):
        import anthropic
        return anthropic.Anthropic(api_key="sk-offline", max_retries=0,
                                   http_client=httpx.Client(transport=httpx.MockTransport(self.handler)))


@pytest.fixture(autouse=True)
def quick_retries(monkeypatch):
    monkeypatch.setattr(A, "RETRY_WAITS", (0.01, 0.01, 0.01))


def flaky(screen, failures, turns=None, ui=None):
    api = FlakyAPI(turns or [turn([text("Done.")], stop="end_turn")], failures)
    ag = A.Agent(ui or FakeUI(), FakeGuard(), screen, tier="Fast")
    ag.speaker.enabled = False
    ag.client = api.client()
    return ag, api


@pytest.mark.parametrize("failures", [["offline"], [529], [503], [500, "offline", 429]])
def test_task_survives_network_and_api_trouble(screen, failures):
    ag, api = flaky(screen, failures)
    ag._loop("save the file")
    assert ag._last_reply == "Done."
    assert len([r for r in api.requests if r.get("stream")]) == len(failures) + 1
    assert any("will carry on by itself" in str(c) for c in ag.ui.calls)


def test_gives_up_after_the_retries(screen):
    import anthropic
    ag, _ = flaky(screen, ["offline"] * 10)
    with pytest.raises(anthropic.APIConnectionError):
        ag._loop("save the file")


def test_bad_requests_are_not_retried(screen):
    import anthropic
    ag, api = flaky(screen, [400])
    with pytest.raises(anthropic.APIStatusError):
        ag._loop("save the file")
    assert len(api.requests) == 1


def test_stop_during_a_retry_wait(screen, monkeypatch):
    monkeypatch.setattr(A, "RETRY_WAITS", (30,))
    ag, _ = flaky(screen, ["offline"])
    threading.Timer(0.3, ag.stop_flag.set).start()
    ag._loop("save the file")
    assert ("log", "system", "Stopped.") in ag.ui.calls


def test_actions_before_a_dropped_stream_are_not_lost(screen):
    """The stream breaks after one action ran: the retry tells Claude what already happened."""
    head = turn([tool("t1", "cursor_position", {}, computer=True)])
    broken = head.split("event: message_delta")[0] + sse(
        [{"type": "error", "error": {"type": "overloaded_error", "message": "Overloaded"}}])
    ag, api = flaky(screen, [broken])
    ag._loop("where is the mouse?")
    retry = [r for r in api.requests if r.get("stream")][1]
    last = retry["messages"][-1]["content"]
    note = [b["text"] for b in last if b["type"] == "text"][-1]
    assert "already ran: cursor_position" in note and "don't repeat" in note
    assert last[-1]["type"] == "image", "with a fresh look at the screen"
    assert ag._last_reply == "Done."


def test_crash_log_masks_secrets():
    try:
        raise RuntimeError("boom with " + FAKE_KEY + " and card 4111 1111 1111 1111")
    except RuntimeError as e:
        crashlog.exception("test", e)
    log = open(crashlog.FILE, encoding="utf-8").read()
    assert "RuntimeError: boom" in log and "Traceback" in log
    assert "abcdefghijklmnop" not in log and "4111 1111" not in log


def test_crash_log_stays_small(monkeypatch):
    monkeypatch.setattr(crashlog, "MAX_BYTES", 200)
    for i in range(20):
        crashlog.write("x" * 50)
    assert os.path.getsize(crashlog.FILE) < 400 and os.path.exists(crashlog.FILE + ".1")


def test_interrupted_task_is_offered_once():
    history.mark_running("Write the report")
    assert history.interrupted() == "Write the report"
    assert history.interrupted() is None
    history.mark_running("x"); history.clear_running()
    assert history.interrupted() is None, "a task that finished normally isn't offered"


def test_a_finished_task_clears_the_marker(make_agent):
    ag, _, _ = make_agent([turn([text("Done.")], stop="end_turn")])
    ag._task_label = "open the report"
    ag._run("open the report")
    assert history.interrupted() is None


def test_single_instance():
    name = f"Local\\DeskPilot.Test.{uuid.uuid4()}"
    assert crashlog.already_running(name) is False
    assert crashlog.already_running(name) is True
