"""Auto model routing: the right model per request, per-model request fields, and moving up."""
import time

import pytest

from conftest import text, tool, turn
from deskpilot import history, router

LIGHT = ["open notepad", "close this window", "switch to chrome", "go to youtube.com", "mute the volume",
         "search for weather in Paris", "minimize everything"]
STANDARD = ["fill in the contact form on this page with my details",
            "open chrome then go to gmail and archive the newsletters",
            "add a meeting with Sam on Friday at 3 to my calendar"]
HEAVY = ["analyze the sales spreadsheet and tell me the trend",
         "write an email to my landlord about the broken heater",
         "compare these three laptops and pick one",
         "summarize this article",
         "make a budget for March in Excel",
         " ".join(["word"] * 35)]


@pytest.mark.parametrize("said", LIGHT)
def test_light(said):
    assert router.route(said).level == "light"


@pytest.mark.parametrize("said", STANDARD)
def test_standard(said):
    assert router.route(said).level == "standard"


@pytest.mark.parametrize("said", HEAVY)
def test_heavy(said):
    assert router.route(said).level == "heavy"


def test_routing_is_instant():
    t = time.perf_counter()
    for _ in range(1000):
        router.route("open chrome then go to gmail and archive the newsletters")
    assert (time.perf_counter() - t) / 1000 < 0.001


def _first_request(make_agent, said):
    ag, api, ui = make_agent([turn([text("Done.")], stop="end_turn")], tier="Auto")
    ag._route_task(said)
    ag._loop(said)
    return ag, api.requests[0], ui


def test_light_request_uses_haiku(make_agent):
    ag, r, ui = _first_request(make_agent, "open notepad")
    assert r["model"] == "claude-haiku-5-5"
    assert r["output_config"] == {"effort": "low"}
    assert "fallbacks" not in r, "Haiku 5.5 has no server-side fallback"
    assert r["thinking"] == {"type": "adaptive"}
    assert r["tools"][0] == {"type": "computer_toolset_20260801"}
    assert any("Auto: Haiku 5.5" in str(c) for c in ui.calls), "the chosen model is shown"


def test_standard_request_uses_sonnet(make_agent):
    _, r, _ = _first_request(make_agent, "fill in the contact form on this page with my details")
    assert r["model"] == "claude-sonnet-5-5" and r["fallbacks"] == "default"
    assert r["output_config"] == {"effort": "medium"}
    assert r["thinking"] == {"type": "adaptive", "display": "updates"}


def test_heavy_request_uses_opus(make_agent):
    _, r, _ = _first_request(make_agent, "analyze the sales spreadsheet and tell me the trend")
    assert r["model"] == "claude-opus-5-5" and "speed" not in r


@pytest.mark.parametrize("tier,effort,speed", [("Fast", "low", None), ("Fastest", "low", "fast"),
                                               ("Careful", "high", None)])
def test_pinned_tiers_use_opus(make_agent, tier, effort, speed):
    ag, api, _ = make_agent([turn([text("Done.")], stop="end_turn")], tier=tier)
    ag._route_task("open notepad")                  # ignored when a model is pinned
    ag._loop("open notepad")
    r = api.requests[0]
    assert r["model"] == "claude-opus-5-5" and r["output_config"]["effort"] == effort and r.get("speed") == speed


def test_haiku_refusal_retries_on_sonnet(make_agent):
    ag, api, _ = make_agent([turn([text("…")], stop="refusal"), turn([text("Done.")], stop="end_turn")],
                            tier="Auto")
    ag._route_task("open notepad")
    ag._loop("open notepad")
    a, b = api.requests
    assert [a["model"], b["model"]] == ["claude-haiku-5-5", "claude-sonnet-5-5"]
    assert a["messages"] == b["messages"], "same turn, retried one model up"
    assert ag._last_reply == "Done."


def test_failing_actions_move_up(make_agent):
    ag, _, ui = make_agent([], tier="Auto")
    ag._route_task("open notepad")
    err = [{"type": "tool_result", "tool_use_id": "x", "content": "Error: no such element", "is_error": True}]
    ag._maybe_escalate(err)
    assert ag.level == "light"
    ag._maybe_escalate(err)
    assert ag.level == "standard"
    assert any("Switching to Sonnet 5.5" in str(c) for c in ui.calls)


def test_user_interruptions_dont_count_as_failures(make_agent):
    ag, _, _ = make_agent([], tier="Auto")
    ag._route_task("open notepad")
    paused = [{"type": "tool_result", "tool_use_id": "x", "is_error": True,
               "content": "Not executed: the user took control of the computer (you were paused)."}]
    for _ in range(3):
        ag._maybe_escalate(paused)
    assert ag.level == "light"


def test_long_tasks_move_up(make_agent):
    ag, _, _ = make_agent([], tier="Auto")
    ag._route_task("open notepad")
    for _ in range(router.TURN_BUDGET["light"]):
        ag._maybe_escalate([])
    assert ag.level == "standard"


def test_never_moves_past_opus_or_down(make_agent):
    ag, _, _ = make_agent([], tier="Auto")
    ag._route_task("summarize this article")
    err = [{"type": "tool_result", "tool_use_id": "x", "content": "Error", "is_error": True}]
    for _ in range(5):
        ag._maybe_escalate(err)
    assert ag.level == "heavy"
    ag._upgrade_for("open notepad")
    assert ag.level == "heavy"


def test_finished_typing_upgrades_the_model(make_agent):
    ag, _, ui = make_agent([], tier="Auto")
    ag._route_task("open notepad and")
    assert ag.level == "light"
    ag._upgrade_for("open notepad and write a letter to my landlord about the heater")
    assert ag.level == "heavy"


def test_prewarm_warms_the_routed_model(make_agent):
    ag, api, _ = make_agent([turn([text("Done.")], stop="end_turn")], tier="Auto")
    ag.prewarm("open")                               # one word: not enough to route yet
    assert not ag._warming and not api.requests
    ag.prewarm("open notepad")                       # an instant command: no model needed, no warm-up
    assert not ag._warming and not api.requests
    ag.prewarm("switch to chrome")
    while ag._warming:
        time.sleep(0.02)
    assert api.requests[0]["model"] == "claude-haiku-5-5" and api.requests[0]["max_tokens"] == 0
    ag.prewarm("switch to chrome now")               # same model, still fresh: no second warm-up
    time.sleep(0.1)
    assert len(api.requests) == 1
    ag._route_task("switch to chrome")
    ag._loop("switch to chrome")
    warm, real = api.requests
    assert warm["messages"][0]["content"][0] == real["messages"][0]["content"][0], "cache hit on the same model"


def test_history_records_the_models(make_agent):
    ag, _, _ = make_agent([turn([text("Done.")], stop="end_turn")], tier="Auto")
    ag._launch = lambda *a, **k: None
    ag._task_label = "open notepad"
    ag._route_task("open notepad")
    ag._run("open notepad")
    e = history.recent(1)[0]
    assert e["model"] == "Haiku 5.5" and e["models_used"] == ["Haiku 5.5"]
