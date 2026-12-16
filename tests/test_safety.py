"""Local safety gates, secret masking and encrypted key storage. Nothing is really clicked or typed."""
import json
import os

import pytest

FAKE_KEY = "sk-ant-" + "api03-" + "abcdefghijklmnop"   # made up; split so secret scanners don't flag it

from conftest import FakeGuard, FakeUI
from deskpilot import history, keys, safety
from deskpilot.agent import Agent
from test_modes import FakeA11y, RecordingScreen


class LabelA11y(FakeA11y):
    def __init__(self, label="Save", at=""):
        super().__init__()
        self.label, self.at = label, at

    def verify(self, i):
        return 100, 200, self.label

    def label_at(self, x, y):
        return self.at


def agent(allow=False, label="Save", at=""):
    scr, ui = RecordingScreen(), FakeUI(confirm=allow)
    ag = Agent(ui, FakeGuard(), scr)
    ag.speaker.enabled = False
    ag.a11y = LabelA11y(label, at)
    return ag, scr, ui


@pytest.mark.parametrize("label", ["Send", "Buy now", "Place your order", "Delete", "Pay", "Submit", "Post"])
def test_risky_buttons_ask_first(label):
    ag, scr, ui = agent(allow=False, label=label)
    with pytest.raises(RuntimeError, match="did not allow"):
        ag._element_action("click_element", {"id": 1})
    assert ("confirm", f'Click "{label}"') in ui.calls and scr.did == []


@pytest.mark.parametrize("label", ["Save", "Open", "Next", "Bold", "Search"])
def test_ordinary_buttons_dont_ask(label):
    ag, scr, ui = agent(label=label)
    ag._element_action("click_element", {"id": 1})
    assert "confirm" not in ui.names() and scr.did == ["click_real"]


def test_allowed_risky_click_goes_ahead():
    ag, scr, _ = agent(allow=True, label="Send")
    assert ag._element_action("click_element", {"id": 1}) == "OK" and scr.did == ["click_real"]


def test_confirm_action_covers_the_click_that_follows():
    ag, scr, ui = agent(allow=True, label="Send")
    assert ag._dispatch("confirm_action", {"description": "Send the email to Sam"}, None) == "approved"
    ag._element_action("click_element", {"id": 1})
    assert [c for c in ui.calls if c[0] == "confirm"] == [("confirm", "Send the email to Sam")], "asked once"


def test_pixel_click_on_a_risky_button_asks():
    ag, scr, ui = agent(allow=False, at="Send")
    with pytest.raises(RuntimeError, match="did not allow"):
        ag._computer("left_click", {"coordinate": [5, 5]})
    assert scr.did == []


def test_pixel_click_elsewhere_doesnt_ask():
    ag, scr, ui = agent(at="")
    ag._computer("left_click", {"coordinate": [5, 5]})
    assert "confirm" not in ui.names() and scr.did == ["click"]


def test_ctrl_enter_asks_first():
    ag, scr, _ = agent(allow=False)
    with pytest.raises(RuntimeError):
        ag._computer("key", {"text": "ctrl+Return"})
    ag._computer("key", {"text": "ctrl+s"})
    assert scr.did == ["key"]


@pytest.mark.parametrize("secret", ["4111 1111 1111 1111", FAKE_KEY])
def test_typing_secrets_asks_first(secret):
    ag, scr, ui = agent(allow=False)
    with pytest.raises(RuntimeError, match="Never type secrets"):
        ag._computer("type", {"text": f"my number is {secret}"})
    with pytest.raises(RuntimeError):
        ag._element_action("type_into", {"id": 1, "text": secret})
    assert scr.did == []


@pytest.mark.parametrize("ok", ["call me on 0123 456 789", "order 1234567890123", "hello"])
def test_ordinary_text_doesnt_ask(ok):
    assert safety.secret_kind(ok) is None


def test_history_masks_secrets():
    history.record({"text": "use key " + FAKE_KEY + " and card 4242 4242 4242 4242"})
    raw = open(history.FILE, encoding="utf-8").read()
    assert "abcdefghijklmnop" not in raw and "4242 4242" not in raw and "hidden" in raw


def test_key_is_stored_encrypted(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    monkeypatch.setattr(keys, "legacy_key", lambda: None)
    secret = FAKE_KEY + "-not-real"
    keys.save(secret)
    assert secret.encode() not in open(keys.FILE, "rb").read(), "not in plain text on disk"
    assert keys.current() == secret and "ANTHROPIC_API_KEY" not in os.environ, "kept out of the environment"
    keys._current = None
    assert keys.load() == secret
    keys.forget()
    assert not os.path.exists(keys.FILE) and keys.load() is None


def test_confirm_panel_cancels_when_time_runs_out(screen):
    import time
    from deskpilot.ui import UI
    u = UI(screen)
    try:
        out = []
        u._confirm("Send the email to Sam", 0.2, out.append)
        end = time.monotonic() + 2
        while not out and time.monotonic() < end:
            u.root.update(); time.sleep(0.02)
        assert out == [False], "no answer means no"
    finally:
        u.root.destroy()
