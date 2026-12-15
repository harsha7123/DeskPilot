"""Starts before you finish asking, and the cache pre-warm."""
import time

from conftest import text, tool, turn


def _wait(cond, timeout=20):
    end = time.monotonic() + timeout
    while not cond():
        assert time.monotonic() < end, "timed out"
        time.sleep(0.05)


def test_starts_while_typing(make_agent):
    ag, api, ui = make_agent([
        turn([tool("a1", "cursor_position", computer=True)]),
        turn([text("Ready for the rest.")], stop="end_turn"),
        turn([text("Done.")], stop="end_turn"),
    ])
    ag.draft("open notepad and")                       # the user pauses mid-sentence
    _wait(lambda: len(api.requests) >= 2)              # already working on the partial request
    ag.draft("open notepad and type hello")
    time.sleep(0.6)
    assert ag.busy and ag.drafting, "waits for the rest instead of finishing"
    ag.start("open notepad and type hello world")      # Enter
    _wait(lambda: not ag.busy)

    first = api.requests[0]["messages"][0]["content"][1]["text"]
    assert "still typing" in first
    notes = [b["text"] for m in api.requests[-1]["messages"] if m["role"] == "user" and isinstance(m["content"], list)
             for b in m["content"] if b["type"] == "text"]
    assert any("continues typing" in n for n in notes)
    assert any("finished typing" in n for n in notes)
    assert not ag.drafting and ("refocus",) in ui.calls


def test_instant_commands_never_start_early(make_agent):
    ag, api, _ = make_agent([turn([text("x")], stop="end_turn")])
    ag.draft("scroll down")
    assert not ag.busy and not api.requests


def test_prewarm_matches_real_request(make_agent):
    ag, api, _ = make_agent([turn([text("Done.")], stop="end_turn")])
    ag.prewarm()
    _wait(lambda: not ag._warming)
    ag._loop("say done")
    warm, real = api.requests
    assert warm["max_tokens"] == 0
    skip = ("max_tokens", "messages", "stream")
    assert {k for k in warm if k not in skip and warm[k] != real.get(k)} == set(), "same cache prefix"
    assert warm["messages"][0]["content"][0] == real["messages"][0]["content"][0], "same screenshot bytes"
    assert real["messages"][0]["content"][0]["cache_control"] == {"type": "ephemeral"}
    assert [t["name"] for t in real["tools"][1:]] == ["annotate", "confirm_action", "ui_elements",
                                                       "click_element", "type_into"]
